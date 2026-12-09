"""Intenção extraída pelo modelo de linguagem e sua conversão em chamada segura.

O modelo preenche `Intencao` (JSON Schema imposto pelo Ollama). A conversão
valida tudo de novo com os contratos do domínio (`Filtros`, posições, filiais)
antes de qualquer consulta ao Databricks.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .schemas import PERIODO_TOTAL, Cenario, Filtros

Ferramenta = Literal[
    "cobertura_dados",
    "dre_periodo",
    "comparar_cenarios",
    "evolucao_mensal",
    "ranking_filiais",
    "maiores_desvios_conta",
    "fora_do_escopo",
]

FERRAMENTAS_COM_POSICAO = {"evolucao_mensal", "ranking_filiais"}
POSICAO_PADRAO = 13  # Resultado Líquido


class Intencao(BaseModel):
    """Saída estruturada do modelo. Campos simples para um modelo de 8B."""

    model_config = ConfigDict(extra="forbid")

    ferramenta: Ferramenta
    inicio: str | None = Field(default=None, description="AAAA ou AAAA-MM")
    fim: str | None = Field(default=None, description="AAAA ou AAAA-MM")
    filiais: list[str] | None = Field(default=None, description="nomes ou códigos")
    base: Literal["orcado", "previsto"] | None = None
    ordem_dre: int | None = Field(default=None, description="posição 1 a 13")
    sentido: Literal["desfavoraveis", "favoraveis"] | None = None
    limite: int | None = None


class Chamada(BaseModel):
    """Chamada validada, pronta para o catálogo."""

    model_config = ConfigDict(frozen=True)

    ferramenta: Ferramenta
    argumentos: dict[str, Any]
    notas: tuple[str, ...] = ()
    foco_ordem: int | None = None  # linha citada, para resumir só o relevante


class IntencaoInvalida(ValueError):
    """A pergunta foi entendida, mas os parâmetros não são válidos."""


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento.lower()).strip()


_PEDE_CONTAS = re.compile(r"\b(quais|que)\s+(as\s+|os\s+)?(\d+\s+)?(contas|despesas|custos|gastos|itens)\b")
_MES = re.compile(r"^\s*(\d{4})(?:-(\d{1,2}))?\s*$")


def _competencia(valor: str | None, *, fim: bool) -> date | None:
    if valor is None or not valor.strip():
        return None
    m = _MES.match(valor)
    if not m:
        raise IntencaoInvalida(f"período não reconhecido: {valor!r} (use AAAA ou AAAA-MM)")
    ano = int(m.group(1))
    mes = int(m.group(2)) if m.group(2) else (12 if fim else 1)
    if not 1 <= mes <= 12:
        raise IntencaoInvalida(f"mês inválido: {valor!r}")
    return date(ano, mes, 1)


class Resolvedor:
    """Converte `Intencao` em `Chamada` com base nas filiais conhecidas."""

    def __init__(self, filiais: dict[str, str]) -> None:
        # filiais: código -> nome (de dim_filial)
        self.filiais = filiais
        self._apelidos: dict[str, str] = {}
        for cod, nome in filiais.items():
            self._apelidos[normalizar(cod)] = cod
            self._apelidos[normalizar(nome)] = cod
        # Apelidos explícitos; a primeira palavra do nome não é usada porque
        # termos como "são" aparecem em qualquer pergunta ("quais são...").
        for apelido, nome in {
            "sp": "sao paulo", "rj": "rio de janeiro", "rio": "rio de janeiro",
            "floripa": "florianopolis", "fln": "florianopolis",
        }.items():
            cod = self._apelidos.get(nome)
            if cod:
                self._apelidos[apelido] = cod

    def _filiais(self, nomes: list[str] | None) -> tuple[str, ...] | None:
        if not nomes:
            return None
        codigos = []
        for nome in nomes:
            chave = normalizar(nome)
            if chave in {"todas", "consolidado", "todas as filiais"}:
                return None
            cod = self._apelidos.get(chave)
            if cod is None:
                conhecidas = ", ".join(self.filiais.values())
                raise IntencaoInvalida(f"filial {nome!r} não encontrada (filiais: {conhecidas})")
            codigos.append(cod)
        return tuple(codigos)

    @property
    def apelidos(self) -> dict[str, str]:
        return dict(self._apelidos)

    def resolver(self, intencao: Intencao, pergunta: str = "") -> Chamada:
        """Valida a intenção. Período, filial e linha citados no texto da
        pergunta (extração por regras) prevalecem sobre o que o modelo preencheu."""
        from .extracao import extrair_base, extrair_filiais, extrair_periodo, extrair_posicao

        if intencao.ferramenta == "fora_do_escopo":
            return Chamada(ferramenta="fora_do_escopo", argumentos={})
        if intencao.ferramenta == "cobertura_dados":
            return Chamada(ferramenta="cobertura_dados", argumentos={})

        notas: list[str] = []
        periodo_texto = extrair_periodo(pergunta) if pergunta else None
        if periodo_texto:
            inicio, fim = periodo_texto
        else:
            inicio = _competencia(intencao.inicio, fim=False)
            fim = _competencia(intencao.fim, fim=True)
            if fim is None and inicio is not None:
                # "2022" vale o ano inteiro; "2022-03" vale só o mês.
                so_ano = len(intencao.inicio.strip()) == 4  # type: ignore[union-attr]
                fim = date(inicio.year, 12, 1) if so_ano else inicio
            if inicio is None and fim is None:
                notas.append("Período não informado: usado todo o histórico disponível.")
        inicio = inicio or PERIODO_TOTAL[0]
        fim = fim or PERIODO_TOTAL[1]

        # Com a pergunta disponível, vale só a filial citada no texto (o modelo
        # tende a listar todas). Sem filial citada: consolidado.
        if pergunta:
            filiais = extrair_filiais(pergunta, self._apelidos)
        else:
            filiais = self._filiais(intencao.filiais)
        try:
            filtros = Filtros(inicio=inicio, fim=fim, filiais=filiais)
        except ValidationError as erro:
            mensagem = erro.errors()[0]["msg"].removeprefix("Value error, ")
            raise IntencaoInvalida(mensagem) from erro

        if pergunta:
            ajustes: dict[str, Any] = {}
            if intencao.ordem_dre is None:
                ajustes["ordem_dre"] = extrair_posicao(pergunta)
            # "quais/que contas|despesas|custos..." pede o detalhe por conta,
            # não o total da linha (erro observado na avaliação, caso 24).
            if intencao.ferramenta in {"comparar_cenarios", "dre_periodo"} and _PEDE_CONTAS.search(
                normalizar(pergunta)
            ):
                ajustes["ferramenta"] = "maiores_desvios_conta"
            # Cenário citado no texto prevalece (caso 20: "acima do previsto").
            base_texto = extrair_base(pergunta)
            if base_texto:
                ajustes["base"] = base_texto
            intencao = intencao.model_copy(update=ajustes)

        args: dict[str, Any] = {"filtros": filtros}
        if intencao.ferramenta in {"comparar_cenarios", "ranking_filiais", "maiores_desvios_conta"}:
            args["base"] = Cenario(intencao.base or "orcado")
        if intencao.ferramenta in FERRAMENTAS_COM_POSICAO:
            ordem = intencao.ordem_dre or POSICAO_PADRAO
            if intencao.ordem_dre is None:
                notas.append("Linha da DRE não informada: usado o Resultado Líquido.")
            args["ordem_dre"] = ordem
        if intencao.ferramenta == "maiores_desvios_conta":
            if intencao.ordem_dre is not None:
                args["ordem_dre"] = intencao.ordem_dre
            args["sentido"] = intencao.sentido or "desfavoraveis"
            args["limite"] = min(max(intencao.limite or 5, 1), 20)
        if intencao.ordem_dre is not None and not 1 <= intencao.ordem_dre <= 13:
            raise IntencaoInvalida("a DRE tem posições de 1 a 13")
        foco = intencao.ordem_dre if intencao.ferramenta in {"comparar_cenarios", "dre_periodo"} else None
        return Chamada(ferramenta=intencao.ferramenta, argumentos=args,
                       notas=tuple(notas), foco_ordem=foco)
