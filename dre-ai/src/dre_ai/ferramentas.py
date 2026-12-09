"""Catálogo fechado de ferramentas do DRE AI.

Cada ferramenta recebe filtros validados (Pydantic), executa SQL fixo do
`repositorio` e aplica as regras de `regras`. O agente de IA só escolhe a
ferramenta e os parâmetros; nunca calcula valores.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from typing import Literal

from . import repositorio
from .db import LeitorDatabricks
from .regras import (
    Classificacao,
    StatusComparabilidade,
    classificar,
    corte_comparavel,
    cumprimento,
    desvio,
    desvio_percentual,
    impacto,
    somar,
    somar_completo,
)
from .resultados import (
    CenarioBase,
    ContaComparada,
    Filial,
    FilialComparada,
    LinhaComparada,
    LinhaResumo,
    PeriodoCenario,
    PeriodoComparavel,
    PontoMensal,
    PosicaoDRE,
    Rastreabilidade,
    ResultadoComparacao,
    ResultadoCobertura,
    ResultadoDesviosConta,
    ResultadoDRE,
    ResultadoEvolucao,
    ResultadoRanking,
)
from .schemas import (
    LINHAS_PENDENTES_HOMOLOGACAO,
    PERIODOS,
    Cenario,
    Filtros,
    LinhaDRE,
)


class PosicaoInvalida(ValueError):
    """Posição da DRE inexistente ou pendente de homologação."""


class FilialInexistente(ValueError):
    """Código de filial pedido sem dados no recorte."""


def _posicoes(linhas: Sequence[LinhaDRE]) -> dict[int, PosicaoDRE]:
    vistas: dict[int, PosicaoDRE] = {}
    for l in linhas:
        vistas.setdefault(
            l.ordem_dre,
            PosicaoDRE(
                ordem_dre=l.ordem_dre,
                descricao_dre=l.descricao_dre,
                subtotal=l.subtotal,
                pendente_homologacao=l.pendente_homologacao,
            ),
        )
    return dict(sorted(vistas.items()))


def _cobertura_observada(linhas: Sequence[LinhaDRE]) -> tuple[PeriodoCenario, ...]:
    periodos = []
    for cenario in Cenario:
        meses = [l.competencia for l in linhas if l.valor(cenario) is not None]
        if meses:
            periodos.append(PeriodoCenario(cenario=cenario, inicio=min(meses), fim=max(meses)))
    return tuple(periodos)


def _periodo_comparavel(linhas: Sequence[LinhaDRE]) -> PeriodoComparavel:
    filiais = tuple(sorted({l.cod_filial for l in linhas}))
    meses = sorted({l.competencia for l in linhas})
    corte = corte_comparavel(filiais, meses)
    if corte is None:
        return PeriodoComparavel(
            status=StatusComparabilidade.SEM_REALIZADO,
            inicio=None, fim=None, filiais=filiais, pares=0,
        )
    pares = [m for m in meses if m <= corte]
    return PeriodoComparavel(
        status=StatusComparabilidade.COMPARAVEL,
        inicio=pares[0], fim=corte, filiais=filiais, pares=len(pares) * len(filiais),
    )


def _comparar_valores(
    linhas_posicao: Sequence[LinhaDRE],
    periodo: PeriodoComparavel,
    base: CenarioBase,
) -> tuple[StatusComparabilidade, object, object]:
    """Somas comparáveis de realizado e base para uma posição (ou None)."""
    if periodo.status is not StatusComparabilidade.COMPARAVEL:
        return periodo.status, None, None
    no_periodo = [l for l in linhas_posicao if l.competencia <= periodo.fim]  # type: ignore[operator]
    if len(no_periodo) != periodo.pares:
        return StatusComparabilidade.LACUNA, None, None
    realizado = somar_completo(l.realizado for l in no_periodo)
    valor_base = somar_completo(l.valor(base) for l in no_periodo)
    if realizado is None or valor_base is None:
        return StatusComparabilidade.LACUNA, None, None
    return StatusComparabilidade.COMPARAVEL, realizado, valor_base


class CatalogoDRE:
    """Ferramentas expostas ao agente. Todas são somente leitura."""

    def __init__(self, leitor: LeitorDatabricks) -> None:
        self.leitor = leitor

    # 1 ------------------------------------------------------------------------
    def cobertura_dados(self) -> ResultadoCobertura:
        """Períodos disponíveis por cenário, filiais e as 13 posições da DRE."""
        linhas, rastro = repositorio.carregar_linhas_dre(self.leitor, Filtros())
        filiais_raw, sql_filiais = repositorio.carregar_filiais(self.leitor)
        return ResultadoCobertura(
            periodos=_cobertura_observada(linhas),
            filiais=tuple(Filial.model_validate(f) for f in filiais_raw),
            posicoes=tuple(_posicoes(linhas).values()),
            rastreabilidade=Rastreabilidade(
                fontes=rastro.fontes + (self.leitor.configuracao.objeto("dim_filial"),),
                sql=f"{rastro.sql}\n;\n{sql_filiais}",
                parametros=rastro.parametros,
            ),
        )

    # 2 ------------------------------------------------------------------------
    def dre_periodo(self, filtros: Filtros) -> ResultadoDRE:
        """Totais de cada posição no recorte, por cenário, sem somar posições."""
        linhas, rastro = self._linhas(filtros)
        por_posicao: dict[int, list[LinhaDRE]] = defaultdict(list)
        for l in linhas:
            por_posicao[l.ordem_dre].append(l)
        resumo = tuple(
            LinhaResumo(
                ordem_dre=p.ordem_dre,
                descricao_dre=p.descricao_dre,
                subtotal=p.subtotal,
                realizado=somar(l.realizado for l in por_posicao[o]),
                orcado=somar(l.orcado for l in por_posicao[o]),
                previsto=somar(l.previsto for l in por_posicao[o]),
                pendente_homologacao=p.pendente_homologacao,
            )
            for o, p in _posicoes(linhas).items()
        )
        cobertura = _cobertura_observada(linhas)
        fim_realizado = next(
            (c.fim for c in cobertura if c.cenario is Cenario.REALIZADO), None
        )
        aviso = None
        if fim_realizado is None:
            aviso = "Não há realizado no recorte; apenas Orçado e Previsto."
        elif fim_realizado < filtros.fim:
            aviso = (
                f"Realizado disponível só até {fim_realizado:%m/%Y}; Orçado e "
                f"Previsto vão até {filtros.fim:%m/%Y}. Para comparar cenários, "
                "use comparar_cenarios (período equivalente)."
            )
        return ResultadoDRE(
            filtros=filtros, linhas=resumo, cobertura=cobertura,
            aviso=aviso, rastreabilidade=rastro,
        )

    # 3 ------------------------------------------------------------------------
    def comparar_cenarios(
        self, filtros: Filtros, base: CenarioBase = Cenario.ORCADO
    ) -> ResultadoComparacao:
        """Realizado × Orçado/Previsto no período comparável, por posição."""
        linhas, rastro = self._linhas(filtros)
        periodo = _periodo_comparavel(linhas)
        por_posicao: dict[int, list[LinhaDRE]] = defaultdict(list)
        for l in linhas:
            por_posicao[l.ordem_dre].append(l)
        comparadas = []
        for ordem, pos in _posicoes(linhas).items():
            if ordem in LINHAS_PENDENTES_HOMOLOGACAO:
                status, r, b = StatusComparabilidade.PENDENTE_HOMOLOGACAO, None, None
            else:
                status, r, b = _comparar_valores(por_posicao[ordem], periodo, base)
            d = desvio(r, b)  # type: ignore[arg-type]
            imp = impacto(ordem, d)
            comparadas.append(
                LinhaComparada(
                    ordem_dre=ordem,
                    descricao_dre=pos.descricao_dre,
                    subtotal=pos.subtotal,
                    realizado=r,
                    base=b,
                    desvio_rs=d,
                    desvio_pct=desvio_percentual(r, b),  # type: ignore[arg-type]
                    impacto_rs=imp,
                    classificacao=classificar(imp),
                    cumprimento_pct=(
                        cumprimento(ordem, r, b)  # type: ignore[arg-type]
                        if base is Cenario.ORCADO else None
                    ),
                    status=status,
                )
            )
        return ResultadoComparacao(
            filtros=filtros, base=base, periodo=periodo,
            linhas=tuple(comparadas), rastreabilidade=rastro,
        )

    # 4 ------------------------------------------------------------------------
    def evolucao_mensal(self, filtros: Filtros, ordem_dre: int) -> ResultadoEvolucao:
        """Série mensal de uma posição; mês sem valor em alguma filial fica None."""
        linhas, rastro = self._linhas(filtros)
        posicao = self._posicao_valida(linhas, ordem_dre)
        por_mes: dict[date, list[LinhaDRE]] = defaultdict(list)
        for l in linhas:
            if l.ordem_dre == ordem_dre:
                por_mes[l.competencia].append(l)
        pontos = tuple(
            PontoMensal(
                competencia=mes,
                realizado=somar_completo(l.realizado for l in grupo),
                orcado=somar_completo(l.orcado for l in grupo),
                previsto=somar_completo(l.previsto for l in grupo),
            )
            for mes, grupo in sorted(por_mes.items())
        )
        return ResultadoEvolucao(
            filtros=filtros, posicao=posicao, pontos=pontos, rastreabilidade=rastro
        )

    # 5 ------------------------------------------------------------------------
    def ranking_filiais(
        self, filtros: Filtros, ordem_dre: int, base: CenarioBase = Cenario.ORCADO
    ) -> ResultadoRanking:
        """Desvio por filial numa posição, no mesmo período comparável para todas.

        Ordenação: mais desfavorável primeiro; sem desvio ao final.
        """
        linhas, rastro = self._linhas(filtros)
        posicao = self._posicao_valida(linhas, ordem_dre)
        periodo = _periodo_comparavel(linhas)
        por_filial: dict[str, list[LinhaDRE]] = defaultdict(list)
        for l in linhas:
            if l.ordem_dre == ordem_dre:
                por_filial[l.cod_filial].append(l)
        meses_por_filial = periodo.pares // max(len(periodo.filiais), 1)
        itens = []
        for cod, grupo in sorted(por_filial.items()):
            periodo_filial = periodo.model_copy(
                update={"filiais": (cod,), "pares": meses_por_filial}
            )
            _, r, b = _comparar_valores(grupo, periodo_filial, base)
            d = desvio(r, b)  # type: ignore[arg-type]
            itens.append(
                FilialComparada(
                    cod_filial=cod, filial=grupo[0].filial, realizado=r, base=b,
                    desvio_rs=d, desvio_pct=desvio_percentual(r, b),  # type: ignore[arg-type]
                    classificacao=classificar(impacto(ordem_dre, d)),
                )
            )
        itens.sort(key=lambda f: (f.desvio_rs is None, f.desvio_rs or 0))
        return ResultadoRanking(
            filtros=filtros, posicao=posicao, base=base, periodo=periodo,
            filiais=tuple(itens), rastreabilidade=rastro,
        )

    # 6 ------------------------------------------------------------------------
    def maiores_desvios_conta(
        self,
        filtros: Filtros,
        base: CenarioBase = Cenario.ORCADO,
        ordem_dre: int | None = None,
        sentido: Literal["desfavoraveis", "favoraveis", "todas"] = "desfavoraveis",
        limite: int = 10,
    ) -> ResultadoDesviosConta:
        """Contas com maior desvio no período comparável (sinal da DRE)."""
        if not 1 <= limite <= 50:
            raise ValueError("limite deve estar entre 1 e 50")
        linhas_dre, _ = self._linhas(filtros)
        if ordem_dre is not None:
            self._posicao_valida(linhas_dre, ordem_dre)
        periodo = _periodo_comparavel(linhas_dre)
        contas, rastro = repositorio.carregar_contas(self.leitor, filtros)
        agregadas: list[ContaComparada] = []
        if periodo.status is StatusComparabilidade.COMPARAVEL:
            grupos: dict[str, list] = defaultdict(list)
            for c in contas:
                if c.competencia <= periodo.fim and (  # type: ignore[operator]
                    ordem_dre is None or c.ordem_dre == ordem_dre
                ):
                    grupos[c.conta_codigo].append(c)
            for codigo, grupo in grupos.items():
                r = somar_completo(c.realizado for c in grupo)
                b = somar_completo(c.valor(base) for c in grupo)
                d = desvio(r, b)
                primeira = grupo[0]
                agregadas.append(
                    ContaComparada(
                        conta_codigo=codigo, conta=primeira.conta, grupo=primeira.grupo,
                        ordem_dre=primeira.ordem_dre, descricao_dre=primeira.descricao_dre,
                        realizado=r, base=b, desvio_rs=d,
                        desvio_pct=desvio_percentual(r, b), classificacao=classificar(d),
                    )
                )
        com_desvio = [c for c in agregadas if c.desvio_rs is not None]
        com_desvio.sort(
            key=lambda c: (c.desvio_rs, c.conta_codigo),
            reverse=(sentido == "favoraveis"),
        )
        # "desfavoraveis"/"favoraveis" listam só contas daquela classificação;
        # "todas" lista todas, do mais desfavorável ao mais favorável.
        selecionadas = {
            "desfavoraveis": [c for c in com_desvio if c.classificacao is Classificacao.DESFAVORAVEL],
            "favoraveis": [c for c in com_desvio if c.classificacao is Classificacao.FAVORAVEL],
            "todas": com_desvio,
        }[sentido]
        return ResultadoDesviosConta(
            filtros=filtros, base=base, ordem_dre=ordem_dre, sentido=sentido,
            periodo=periodo, contas=tuple(selecionadas[:limite]),
            total_contas_comparadas=len(com_desvio), rastreabilidade=rastro,
        )

    # -------------------------------------------------------------------------
    def _linhas(self, filtros: Filtros) -> tuple[list[LinhaDRE], Rastreabilidade]:
        linhas, rastro = repositorio.carregar_linhas_dre(self.leitor, filtros)
        if filtros.filiais is not None:
            ausentes = set(filtros.filiais) - {l.cod_filial for l in linhas}
            if ausentes:
                raise FilialInexistente(
                    f"filial sem dados no recorte: {', '.join(sorted(ausentes))}"
                )
        return linhas, rastro

    @staticmethod
    def _posicao_valida(linhas: Sequence[LinhaDRE], ordem_dre: int) -> PosicaoDRE:
        posicoes = _posicoes(linhas)
        if ordem_dre not in posicoes:
            raise PosicaoInvalida(f"posição {ordem_dre} inexistente na DRE")
        if ordem_dre in LINHAS_PENDENTES_HOMOLOGACAO:
            raise PosicaoInvalida(
                f"posição {ordem_dre} ({posicoes[ordem_dre].descricao_dre}) está "
                "pendente de homologação e não é calculada pelo assistente"
            )
        return posicoes[ordem_dre]


__all__ = ["CatalogoDRE", "FilialInexistente", "PosicaoInvalida", "PERIODOS"]
