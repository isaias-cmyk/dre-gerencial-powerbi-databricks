"""Contratos Pydantic do DRE AI.

Regras do AGENTS.md representadas aqui:
- valores das views já ajustados (nenhum sinal é reaplicado);
- NULL de realizado permanece None (ausência), nunca zero;
- realizado só existe entre jan/2021 e mai/2023;
- EBITDA (8) e EBIT (11) não têm valor na view e ficam pendentes.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Cenario(StrEnum):
    REALIZADO = "realizado"
    ORCADO = "orcado"
    PREVISTO = "previsto"


# Primeiro e último mês com dados, por cenário (AGENTS.md, seção 3).
PERIODOS: dict[Cenario, tuple[date, date]] = {
    Cenario.REALIZADO: (date(2021, 1, 1), date(2023, 5, 1)),
    Cenario.ORCADO: (date(2021, 1, 1), date(2023, 12, 1)),
    Cenario.PREVISTO: (date(2021, 1, 1), date(2023, 12, 1)),
}
PERIODO_TOTAL = (date(2021, 1, 1), date(2023, 12, 1))

LINHA_RESULTADO_LIQUIDO = 13
LINHAS_PENDENTES_HOMOLOGACAO = frozenset({8, 11})  # EBITDA, EBIT

_COD_FILIAL = re.compile(r"^[A-Za-z0-9_-]{1,20}$")


def inicio_do_mes(valor: date) -> date:
    return valor.replace(day=1)


class Filtros(BaseModel):
    """Recorte pedido pelo usuário. Validado antes de qualquer consulta."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    inicio: date = PERIODO_TOTAL[0]
    fim: date = PERIODO_TOTAL[1]
    filiais: tuple[str, ...] | None = Field(
        default=None, description="Códigos de filial; None = todas"
    )

    @field_validator("inicio", "fim")
    @classmethod
    def _mes(cls, valor: date) -> date:
        valor = inicio_do_mes(valor)
        if not PERIODO_TOTAL[0] <= valor <= PERIODO_TOTAL[1]:
            raise ValueError(
                f"competência {valor:%m/%Y} fora do período disponível "
                f"({PERIODO_TOTAL[0]:%m/%Y} a {PERIODO_TOTAL[1]:%m/%Y})"
            )
        return valor

    @field_validator("filiais")
    @classmethod
    def _filiais(cls, valor: tuple[str, ...] | None) -> tuple[str, ...] | None:
        if valor is None:
            return None
        if not valor:
            raise ValueError("lista de filiais vazia; use None para todas")
        for cod in valor:
            if not _COD_FILIAL.match(cod):
                raise ValueError(f"código de filial inválido: {cod!r}")
        return tuple(sorted(set(valor)))

    @model_validator(mode="after")
    def _ordem(self) -> "Filtros":
        if self.inicio > self.fim:
            raise ValueError("início posterior ao fim")
        return self


def _validar_periodos(competencia: date, valores: dict[Cenario, Decimal | None]) -> None:
    if competencia.day != 1:
        raise ValueError("competência deve ser o primeiro dia do mês")
    for cenario, (ini, fim) in PERIODOS.items():
        if valores[cenario] is not None and not ini <= competencia <= fim:
            raise ValueError(
                f"{cenario.value} preenchido fora do período do cenário "
                f"({competencia:%m/%Y})"
            )


class LinhaConta(BaseModel):
    """Uma conta analítica por filial e competência (vw_financeiro_comparativo)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cod_filial: str
    competencia: date
    conta_codigo: str
    conta: str
    grupo: str
    ordem_dre: int = Field(ge=1, le=13)
    descricao_dre: str
    realizado: Decimal | None
    orcado: Decimal | None
    previsto: Decimal | None

    def valor(self, cenario: Cenario) -> Decimal | None:
        return getattr(self, cenario.value)

    @model_validator(mode="after")
    def _regras(self) -> "LinhaConta":
        _validar_periodos(self.competencia, {c: self.valor(c) for c in Cenario})
        if self.ordem_dre in LINHAS_PENDENTES_HOMOLOGACAO:
            raise ValueError("conta analítica não pode apontar para EBITDA/EBIT")
        return self


class LinhaDRE(BaseModel):
    """Uma posição da DRE para uma filial e competência, como vem da view."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cod_filial: str
    filial: str
    competencia: date
    ano: int
    ordem_dre: int = Field(ge=1, le=13)
    descricao_dre: str
    subtotal: bool
    realizado: Decimal | None
    orcado: Decimal | None
    previsto: Decimal | None

    @property
    def pendente_homologacao(self) -> bool:
        return self.ordem_dre in LINHAS_PENDENTES_HOMOLOGACAO

    def valor(self, cenario: Cenario) -> Decimal | None:
        return getattr(self, cenario.value)

    @model_validator(mode="after")
    def _regras(self) -> "LinhaDRE":
        _validar_periodos(self.competencia, {c: self.valor(c) for c in Cenario})
        if self.ano != self.competencia.year:
            raise ValueError("ano diverge da competência")
        if self.pendente_homologacao and any(
            self.valor(c) is not None for c in Cenario
        ):
            raise ValueError(
                f"linha {self.ordem_dre} (EBITDA/EBIT) não deveria ter valor na view"
            )
        return self
