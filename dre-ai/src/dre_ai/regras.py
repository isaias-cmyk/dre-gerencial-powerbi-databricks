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

from .schemas import LINHAS_CVM, PERIODOS, Cenario, LinhaDRE

TOLERANCIA = Decimal("0.01")
LINHAS_COM_IMPACTO = frozenset(range(1, 14))
LINHAS_COM_CUMPRIMENTO = frozenset({1, 3})


class Classificacao(StrEnum):
    FAVORAVEL = "Favorável"
    EM_LINHA = "Em linha"
    DESFAVORAVEL = "Desfavorável"


class StatusComparabilidade(StrEnum):
    COMPARAVEL = "comparável"
    SEM_REALIZADO = "sem realizado no recorte"
    LACUNA = "lacuna de dados no período comparável"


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


def calcular_linhas_cvm(linhas: Sequence[LinhaDRE]) -> list[LinhaDRE]:
    """Preenche EBITDA (8) e EBIT (11) pelo padrão CVM, por filial e competência.

    Mesma regra das medidas DAX homologadas: o indicador fica ausente se a
    Margem de contribuição do cenário for ausente; com a margem presente, os
    demais componentes ausentes contam como zero (no Databricks não há esse
    caso: conferido em 09/12/2026). As demais linhas não mudam.
    """
    por_par: dict[tuple[str, date], dict[int, LinhaDRE]] = {}
    for l in linhas:
        por_par.setdefault((l.cod_filial, l.competencia), {})[l.ordem_dre] = l
    calculadas: dict[tuple[str, date, int], LinhaDRE] = {}
    for (filial, competencia), posicoes in por_par.items():
        for ordem, componentes in LINHAS_CVM.items():  # 8 antes de 11
            if ordem not in posicoes:
                continue
            valores = {}
            for c in Cenario:
                partes = [
                    (calculadas.get((filial, competencia, o)) or posicoes.get(o))
                    for o in componentes
                ]
                base = partes[0].valor(c) if partes[0] is not None else None
                valores[c.value] = None if base is None else base + sum(
                    (p.valor(c) or Decimal("0")) for p in partes[1:] if p is not None
                )
            calculadas[(filial, competencia, ordem)] = posicoes[ordem].model_copy(
                update={**valores, "calculada": True}
            )
    return [calculadas.get((l.cod_filial, l.competencia, l.ordem_dre), l) for l in linhas]
