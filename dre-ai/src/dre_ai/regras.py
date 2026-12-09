"""Regras financeiras replicadas das medidas DAX homologadas (Fase 5).

Fontes no PBIP (`_Medidas.tmdl`):
- `DRE | Realizado Comparável` / `Orçado Comparável` / `Previsto Comparável`
  (período comparável por corte comum de cobertura do realizado);
- `DRE | Desvio Realizado x Orçado (R$ e %)` (M40, M41);
- `DRE | Impacto Favorável x Orçado (R$)` (M44) e `Classificação` (M46);
- `DRE | Cumprimento Orçamentário (%)` (M48).

Os valores das views já estão no sinal da DRE (gastos negativos), portanto
desvio positivo = favorável ao resultado em todas as posições elegíveis.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date
from decimal import Decimal
from enum import StrEnum

from .schemas import LINHAS_PENDENTES_HOMOLOGACAO, PERIODOS, Cenario

TOLERANCIA = Decimal("0.01")
LINHAS_COM_IMPACTO = frozenset({1, 2, 3, 4, 5, 6, 7, 9, 10, 12, 13})
LINHAS_COM_CUMPRIMENTO = frozenset({1, 3})


class Classificacao(StrEnum):
    FAVORAVEL = "Favorável"
    EM_LINHA = "Em linha"
    DESFAVORAVEL = "Desfavorável"


class StatusComparabilidade(StrEnum):
    COMPARAVEL = "comparável"
    SEM_REALIZADO = "sem realizado no recorte"
    LACUNA = "lacuna de dados no período comparável"
    PENDENTE_HOMOLOGACAO = "indicador pendente de homologação (EBITDA/EBIT)"


def somar(valores: Iterable[Decimal | None]) -> Decimal | None:
    """Soma valores presentes; se nenhum estiver presente, retorna None (não zero)."""
    presentes = [v for v in valores if v is not None]
    return sum(presentes, Decimal("0")) if presentes else None


def somar_completo(valores: Iterable[Decimal | None]) -> Decimal | None:
    """Soma apenas se todos os valores estiverem presentes; senão None."""
    lista = list(valores)
    if not lista or any(v is None for v in lista):
        return None
    return sum(lista, Decimal("0"))


def desvio(realizado: Decimal | None, base: Decimal | None) -> Decimal | None:
    if realizado is None or base is None:
        return None
    return realizado - base


def desvio_percentual(realizado: Decimal | None, base: Decimal | None) -> Decimal | None:
    """(R − B) / |B|; None se faltar operando ou base = 0 (M41)."""
    if realizado is None or base is None or base == 0:
        return None
    return (realizado - base) / abs(base)


def impacto(ordem_dre: int, desvio_rs: Decimal | None) -> Decimal | None:
    """Impacto no resultado (M44): o próprio desvio nas posições elegíveis."""
    if desvio_rs is None or ordem_dre not in LINHAS_COM_IMPACTO:
        return None
    return desvio_rs


def classificar(valor: Decimal | None) -> Classificacao | None:
    """Favorável / Em linha (|v| ≤ R$ 0,01) / Desfavorável (M46)."""
    if valor is None:
        return None
    if abs(valor) <= TOLERANCIA:
        return Classificacao.EM_LINHA
    return Classificacao.FAVORAVEL if valor > 0 else Classificacao.DESFAVORAVEL


def cumprimento(
    ordem_dre: int, realizado: Decimal | None, orcado: Decimal | None
) -> Decimal | None:
    """Realizado / Orçado nas posições 1 e 3, com Orçado > 0 e Realizado ≥ 0 (M48)."""
    if (
        ordem_dre not in LINHAS_COM_CUMPRIMENTO
        or realizado is None
        or orcado is None
        or orcado <= 0
        or realizado < 0
    ):
        return None
    return realizado / orcado


def corte_comparavel(filiais: Sequence[str], meses: Iterable[date]) -> date | None:
    """Último mês do recorte com realizado coberto para todas as filiais.

    A cobertura (`_ConfigCobertura` no PBIP) é igual para as três filiais:
    realizado de jan/2021 a mai/2023. Corte = mínimo, entre filiais, do último
    mês coberto dentro do recorte; None se alguma filial não tiver cobertura.
    """
    ini, fim = PERIODOS[Cenario.REALIZADO]
    cobertos = [m for m in meses if ini <= m <= fim]
    if not filiais or not cobertos:
        return None
    return max(cobertos)


def status_linha(ordem_dre: int) -> StatusComparabilidade | None:
    if ordem_dre in LINHAS_PENDENTES_HOMOLOGACAO:
        return StatusComparabilidade.PENDENTE_HOMOLOGACAO
    return None
