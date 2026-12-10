"""Contratos Pydantic de saída das ferramentas.

Todo resultado carrega `rastreabilidade`: a view consultada, o SQL fixo
executado e os parâmetros, para a resposta mostrar de onde vieram os números.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from .regras import Classificacao, StatusComparabilidade
from .schemas import Cenario, Filtros

CenarioBase = Literal[Cenario.ORCADO, Cenario.PREVISTO]


class _Base(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Rastreabilidade(_Base):
    fontes: tuple[str, ...]
    sql: str
    parametros: dict[str, Any]


class Filial(_Base):
    cod_filial: str
    filial: str


class PosicaoDRE(_Base):
    ordem_dre: int
    descricao_dre: str
    subtotal: bool
    calculada_cvm: bool = False


class PeriodoCenario(_Base):
    cenario: Cenario
    inicio: date
    fim: date


class ResultadoCobertura(_Base):
    periodos: tuple[PeriodoCenario, ...]
    filiais: tuple[Filial, ...]
    posicoes: tuple[PosicaoDRE, ...]
    rastreabilidade: Rastreabilidade


class PeriodoComparavel(_Base):
    """Pares filial-competência usados nas comparações (regra do PBIP)."""

    status: StatusComparabilidade
    inicio: date | None
    fim: date | None
    filiais: tuple[str, ...]
    pares: int


# --- DRE do período -----------------------------------------------------------


class LinhaResumo(_Base):
    ordem_dre: int
    descricao_dre: str
    subtotal: bool
    realizado: Decimal | None
    orcado: Decimal | None
    previsto: Decimal | None
    calculada_cvm: bool = False


class ResultadoDRE(_Base):
    filtros: Filtros
    linhas: tuple[LinhaResumo, ...]
    cobertura: tuple[PeriodoCenario, ...]
    aviso: str | None
    rastreabilidade: Rastreabilidade


# --- Comparação entre cenários ------------------------------------------------


class LinhaComparada(_Base):
    ordem_dre: int
    descricao_dre: str
    subtotal: bool
    realizado: Decimal | None
    base: Decimal | None
    desvio_rs: Decimal | None
    desvio_pct: Decimal | None
    impacto_rs: Decimal | None
    classificacao: Classificacao | None
    cumprimento_pct: Decimal | None
    status: StatusComparabilidade


class ResultadoComparacao(_Base):
    filtros: Filtros
    base: CenarioBase
    periodo: PeriodoComparavel
    linhas: tuple[LinhaComparada, ...]
    rastreabilidade: Rastreabilidade


# --- Evolução mensal ----------------------------------------------------------


class PontoMensal(_Base):
    competencia: date
    realizado: Decimal | None
    orcado: Decimal | None
    previsto: Decimal | None


class ResultadoEvolucao(_Base):
    filtros: Filtros
    posicao: PosicaoDRE
    pontos: tuple[PontoMensal, ...]
    rastreabilidade: Rastreabilidade


# --- Ranking de filiais -------------------------------------------------------


class FilialComparada(_Base):
    cod_filial: str
    filial: str
    realizado: Decimal | None
    base: Decimal | None
    desvio_rs: Decimal | None
    desvio_pct: Decimal | None
    classificacao: Classificacao | None


class ResultadoRanking(_Base):
    filtros: Filtros
    posicao: PosicaoDRE
    base: CenarioBase
    periodo: PeriodoComparavel
    filiais: tuple[FilialComparada, ...]
    rastreabilidade: Rastreabilidade


# --- Desvios por conta --------------------------------------------------------


class ContaComparada(_Base):
    conta_codigo: str
    conta: str
    grupo: str
    ordem_dre: int
    descricao_dre: str
    realizado: Decimal | None
    base: Decimal | None
    desvio_rs: Decimal | None
    desvio_pct: Decimal | None
    classificacao: Classificacao | None


class ResultadoDesviosConta(_Base):
    filtros: Filtros
    base: CenarioBase
    ordem_dre: int | None
    # Linha pedida (para subtotais como EBITDA, as contas vêm das linhas componentes).
    descricao_dre: str | None = None
    sentido: Literal["desfavoraveis", "favoraveis", "todas"]
    periodo: PeriodoComparavel
    contas: tuple[ContaComparada, ...]
    total_contas_comparadas: int
    rastreabilidade: Rastreabilidade
