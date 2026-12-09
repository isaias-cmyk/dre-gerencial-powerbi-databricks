"""Agente DRE AI: LangChain + Ollama (Qwen3 8B local).

Fluxo de cada pergunta:
1. guarda de tema (EBITDA/EBIT) — recusa sem chamar o modelo;
2. modelo interpreta a pergunta em `Intencao` (saída estruturada, JSON Schema);
3. `Resolvedor` valida e converte em chamada do catálogo (Pydantic);
4. catálogo executa SQL fixo no Databricks e aplica as regras financeiras;
5. modelo redige a resposta a partir do resumo formatado;
6. guarda numérica: se o texto trouxer número sem origem nos dados, ele é
   descartado e vale a resposta determinística.
"""

from __future__ import annotations

import json
import time
from typing import Any, Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, ValidationError

from .ferramentas import CatalogoDRE, FilialInexistente, PosicaoInvalida
from .extracao import extrair_posicao
from .formatacao import resumir
from .interpretacao_regras import InterpretadorRegras
from .narrativa import narrar
from .guardas import MENSAGEM_EBITDA, avaliacoes_sem_origem, numeros_sem_origem, tema_bloqueado
from .intencao import Chamada, Intencao, IntencaoInvalida, Resolvedor

MODELO_PADRAO = "qwen3:8b"

MENSAGEM_FORA_DO_ESCOPO = (
    "Só respondo perguntas sobre a DRE gerencial da XPBucks: linhas da DRE, "
    "Realizado, Orçado e Previsto, desvios, filiais, contas e evolução mensal "
    "entre 01/2021 e 12/2023."
)

_SISTEMA_INTERPRETAR = """Você converte perguntas sobre a DRE gerencial da XPBucks em JSON.
Dados: Realizado 2021-01 a 2023-05; Orçado e Previsto 2021-01 a 2023-12.
Filiais: {filiais}.
Linhas da DRE (ordem_dre): {posicoes}.

Ferramentas:
- comparar_cenarios: realizado x orçado (base=orcado) ou x previsto (base=previsto), desvios, se bateu a meta, favorável/desfavorável.
- dre_periodo: valores das linhas da DRE num período, sem comparação.
- evolucao_mensal: tendência mês a mês de UMA linha (ordem_dre).
- ranking_filiais: qual filial foi melhor ou pior em UMA linha (ordem_dre).
- maiores_desvios_conta: contas que mais explicam o desvio (sentido=desfavoraveis ou favoraveis; ordem_dre opcional).
- cobertura_dados: quais períodos, filiais ou linhas existem.
- fora_do_escopo: qualquer outro assunto.

Regras: inicio/fim no formato AAAA ou AAAA-MM; omita o que a pergunta não disser.
"lucro" ou "resultado" = ordem_dre 13; "receita líquida" = 3; "margem" = 5; "despesas" = 6; "custos" = 4.
Responda só com o JSON."""

_SISTEMA_NARRAR = """Você é analista de controladoria. Escreva em português do Brasil uma resposta curta
(no máximo 120 palavras) à pergunta, usando SOMENTE os dados em JSON fornecidos.
- Copie os valores exatamente como estão (R$ e %); não calcule, não some, não arredonde novos números.
- Informe o período comparável quando houver.
- Use a avaliação (Favorável/Desfavorável/Em linha) que veio nos dados.
- Se um valor estiver "sem valor", diga que não há dado; não use zero.
- Não use tabelas nem títulos."""


class Resposta(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    pergunta: str
    texto: str
    origem_texto: Literal["modelo", "regras", "recusa", "esclarecimento"]
    ferramenta: str | None = None
    chamada: Chamada | None = None
    intencao: Intencao | None = None
    resultado: Any = None
    resumo: dict[str, Any] | None = None
    notas: tuple[str, ...] = ()
    numeros_rejeitados: tuple[str, ...] = ()
    avaliacoes_rejeitadas: tuple[str, ...] = ()
    tempos: dict[str, float] = {}


def criar_modelo(modelo: str = MODELO_PADRAO, **kwargs: Any) -> BaseChatModel:
    from langchain_ollama import ChatOllama

    return ChatOllama(model=modelo, temperature=0, reasoning=False, num_ctx=4096, **kwargs)


class AgenteDRE:
    def __init__(
        self,
        catalogo: CatalogoDRE,
        modelo: BaseChatModel | None = None,
        *,
        redacao: Literal["regras", "modelo"] = "regras",
        interpretacao: Literal["modelo", "regras"] = "modelo",
    ) -> None:
        """`redacao="regras"` (padrão): texto montado por regras, valores exatos.
        `redacao="modelo"`: o modelo redige; guardas de número, sinal e avaliação
        descartam o texto e voltam às regras se algo não tiver origem nos dados."""
        if interpretacao == "regras" and redacao == "modelo":
            raise ValueError("redação pelo modelo exige interpretação pelo modelo")
        self.catalogo = catalogo
        self.interpretacao = interpretacao
        self.modelo = modelo or (criar_modelo() if interpretacao == "modelo" else None)
        self.redacao = redacao
        cobertura = catalogo.cobertura_dados()
        self.resolvedor = Resolvedor({f.cod_filial: f.filial for f in cobertura.filiais})
        self._sistema = _SISTEMA_INTERPRETAR.format(
            filiais="; ".join(f"{f.cod_filial}={f.filial}" for f in cobertura.filiais),
            posicoes="; ".join(
                f"{p.ordem_dre}={p.descricao_dre.strip().lstrip('=(-) ')}"
                + (" (indisponível)" if p.pendente_homologacao else "")
                for p in cobertura.posicoes
            ),
        )
        self._interpretador: Any = InterpretadorRegras() if interpretacao == "regras" else None

    # ------------------------------------------------------------------------
    def interpretar(self, pergunta: str) -> Intencao:
        if self._interpretador is None:
            self._interpretador = self.modelo.with_structured_output(
                Intencao, method="json_schema"
            )
        return self._interpretador.invoke(
            [SystemMessage(self._sistema), HumanMessage(pergunta)]
        )

    def executar(self, chamada: Chamada) -> Any:
        ferramenta = getattr(self.catalogo, chamada.ferramenta)
        return ferramenta(**chamada.argumentos)

    def redigir(self, pergunta: str, resumo: dict[str, Any]) -> str:
        mensagem = (
            f"Pergunta: {pergunta}\n\nDados:\n"
            f"{json.dumps(resumo, ensure_ascii=False)}"
        )
        resposta = self.modelo.invoke([SystemMessage(_SISTEMA_NARRAR), HumanMessage(mensagem)])
        return str(resposta.content).strip()

    # ------------------------------------------------------------------------
    def responder(self, pergunta: str) -> Resposta:
        tempos: dict[str, float] = {}
        if tema_bloqueado(pergunta):
            return Resposta(pergunta=pergunta, texto=MENSAGEM_EBITDA, origem_texto="recusa")

        t = time.perf_counter()
        try:
            intencao = self.interpretar(pergunta)
        except (ValidationError, ValueError) as erro:
            return Resposta(
                pergunta=pergunta, origem_texto="esclarecimento",
                texto=f"Não consegui interpretar a pergunta ({erro.__class__.__name__}). "
                      "Pode reformular indicando a linha da DRE, o período e a filial?",
            )
        tempos["interpretar"] = time.perf_counter() - t

        if intencao.ferramenta == "fora_do_escopo":
            # Pergunta sobre a DRE recusada pelo modelo (ex.: ano fora da base):
            # explica o motivo em vez de dizer que o assunto não é DRE.
            if extrair_posicao(pergunta) is not None:
                try:
                    self.resolvedor.resolver(Intencao(ferramenta="dre_periodo"), pergunta)
                except IntencaoInvalida as erro:
                    return Resposta(pergunta=pergunta, texto=f"{erro}.", origem_texto="esclarecimento",
                                    intencao=intencao, tempos=tempos)
            return Resposta(pergunta=pergunta, texto=MENSAGEM_FORA_DO_ESCOPO,
                            origem_texto="recusa", intencao=intencao, tempos=tempos)
        try:
            chamada = self.resolvedor.resolver(intencao, pergunta)
            t = time.perf_counter()
            resultado = self.executar(chamada)
            tempos["consultar"] = time.perf_counter() - t
        except (IntencaoInvalida, FilialInexistente, PosicaoInvalida) as erro:
            texto = MENSAGEM_EBITDA if "homologação" in str(erro) else f"{erro}."
            return Resposta(pergunta=pergunta, texto=texto, origem_texto="esclarecimento",
                            intencao=intencao, ferramenta=intencao.ferramenta, tempos=tempos)

        resumo = resumir(resultado, chamada.foco_ordem)
        base = dict(
            pergunta=pergunta, ferramenta=chamada.ferramenta, intencao=intencao, chamada=chamada,
            resultado=resultado, resumo=resumo, notas=chamada.notas, tempos=tempos,
        )
        texto_regras = narrar(resultado, chamada.foco_ordem, self.resolvedor.filiais)
        if self.redacao == "regras":
            return Resposta(texto=texto_regras, origem_texto="regras", **base)

        t = time.perf_counter()
        texto = self.redigir(pergunta, resumo)
        tempos["redigir"] = time.perf_counter() - t
        numeros = numeros_sem_origem(texto, resumo, pergunta)
        avaliacoes = avaliacoes_sem_origem(texto, resumo)
        if numeros or avaliacoes:
            return Resposta(texto=texto_regras, origem_texto="regras",
                            numeros_rejeitados=tuple(numeros),
                            avaliacoes_rejeitadas=tuple(avaliacoes), **base)
        return Resposta(texto=texto, origem_texto="modelo", **base)
