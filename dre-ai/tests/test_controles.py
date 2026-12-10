"""Testes de integração: controles financeiros contra o Databricks.

Executar com:  pytest -m integracao
Exige SQL Warehouse ligado e login válido no perfil do .env.
"""

from collections import defaultdict
from datetime import date
from decimal import Decimal

import pytest

from dre_ai.db import LeitorDatabricks
from dre_ai.repositorio import carregar_linhas_dre
from dre_ai.regras import calcular_linhas_cvm
from dre_ai.schemas import PERIODOS, Cenario, Filtros

pytestmark = pytest.mark.integracao

TOLERANCIA = Decimal("0.01")

# AGENTS.md, seção 4: linha 13, período integral de cada cenário.
CONTROLE_LINHA_13 = {
    Cenario.REALIZADO: Decimal("5038227.39"),
    Cenario.ORCADO: Decimal("6622493.82"),
    Cenario.PREVISTO: Decimal("6157931.19"),
}
# docs/homologacao-fase5.md, C01 (Realizado consolidado, período inteiro).
CONTROLE_C01_REALIZADO = {3: Decimal("146417811.17"), 5: Decimal("52828995.11")}

# docs/plano-ebitda-ebit.md: EBITDA e EBIT homologados pelo padrão CVM (09/11/2026),
# consolidado do período inteiro de cada cenário.
CONTROLE_CVM = {
    (8, Cenario.REALIZADO): Decimal("6475368.38"), (11, Cenario.REALIZADO): Decimal("6188060.91"),
    (8, Cenario.ORCADO): Decimal("8460586.44"), (11, Cenario.ORCADO): Decimal("8100193.13"),
    (8, Cenario.PREVISTO): Decimal("7995184.87"), (11, Cenario.PREVISTO): Decimal("7635015.48"),
}

# Composição dos subtotais (somente posições analíticas; não soma as 13 linhas).
COMPOSICAO_SUBTOTAIS = {
    3: (1, 2),
    5: (3, 4),
    13: (5, 6, 7, 9, 10, 12),
}


@pytest.fixture(scope="module")
def linhas():
    with LeitorDatabricks() as leitor:
        yield carregar_linhas_dre(leitor, Filtros())[0]


def _soma(linhas, ordem, cenario):
    valores = [l.valor(cenario) for l in linhas if l.ordem_dre == ordem]
    presentes = [v for v in valores if v is not None]
    return sum(presentes, Decimal("0")) if presentes else None


def test_estrutura_da_view(linhas):
    filiais = {l.cod_filial for l in linhas}
    competencias = {l.competencia for l in linhas}
    assert len(filiais) == 3
    assert len(competencias) == 36
    assert len(linhas) == 13 * 3 * 36
    chaves = {(l.cod_filial, l.competencia, l.ordem_dre) for l in linhas}
    assert len(chaves) == len(linhas), "chave filial-competência-posição duplicada"


@pytest.mark.parametrize("cenario", list(Cenario))
def test_controle_linha_13(linhas, cenario):
    total = _soma(linhas, 13, cenario)
    assert total is not None
    assert abs(total - CONTROLE_LINHA_13[cenario]) <= TOLERANCIA


@pytest.mark.parametrize("ordem", sorted(CONTROLE_C01_REALIZADO))
def test_controles_c01_fase5(linhas, ordem):
    total = _soma(linhas, ordem, Cenario.REALIZADO)
    assert abs(total - CONTROLE_C01_REALIZADO[ordem]) <= TOLERANCIA


@pytest.mark.parametrize("cenario", list(Cenario))
def test_cobertura_por_cenario(linhas, cenario):
    meses = {l.competencia for l in linhas
             if l.valor(cenario) is not None and not l.calculada_cvm}
    assert (min(meses), max(meses)) == PERIODOS[cenario]


def test_realizado_ausente_apos_maio_2023_e_null(linhas):
    apos = [l for l in linhas if l.competencia > date(2023, 5, 1)]
    assert apos and all(l.realizado is None for l in apos)


def test_ebitda_ebit_sem_valor_na_view(linhas):
    na_view = [l for l in linhas if l.calculada_cvm]
    assert na_view and all(
        l.realizado is None and l.orcado is None and l.previsto is None
        for l in na_view
    )


@pytest.mark.parametrize("ordem, cenario", sorted(CONTROLE_CVM, key=str))
def test_controle_ebitda_ebit_cvm(linhas, ordem, cenario):
    total = _soma(calcular_linhas_cvm(linhas), ordem, cenario)
    assert abs(total - CONTROLE_CVM[(ordem, cenario)]) <= TOLERANCIA


@pytest.mark.parametrize("cenario", list(Cenario))
def test_identidade_resultado_liquido_cvm(linhas, cenario):
    """E2: Resultado líquido = EBIT + Resultado financeiro + IR/CSLL, por filial e mês."""
    grade = defaultdict(dict)
    for l in calcular_linhas_cvm(linhas):
        grade[(l.cod_filial, l.competencia)][l.ordem_dre] = l.valor(cenario)
    for chave, p in grade.items():
        if p[13] is None:
            assert p[11] is None, chave
            continue
        assert abs(p[11] + p[7] + p[12] - p[13]) <= TOLERANCIA, chave


@pytest.mark.parametrize("cenario", list(Cenario))
def test_subtotais_coerentes_por_filial_e_mes(linhas, cenario):
    grade = defaultdict(dict)
    for l in linhas:
        grade[(l.cod_filial, l.competencia)][l.ordem_dre] = l.valor(cenario)
    divergencias = []
    for chave, posicoes in grade.items():
        for subtotal, partes in COMPOSICAO_SUBTOTAIS.items():
            esperado = posicoes[subtotal]
            valores = [posicoes[p] for p in partes]
            if esperado is None:
                assert all(v is None for v in valores), (chave, subtotal)
                continue
            calculado = sum((v or Decimal("0")) for v in valores)
            if abs(calculado - esperado) > TOLERANCIA:
                divergencias.append((chave, subtotal, esperado, calculado))
    assert not divergencias, divergencias[:5]


def test_filtro_de_filial(linhas):
    filial = sorted({l.cod_filial for l in linhas})[0]
    with LeitorDatabricks() as leitor:
        recorte, _ = carregar_linhas_dre(
            leitor, Filtros(inicio=date(2022, 1, 1), fim=date(2022, 12, 1),
                            filiais=(filial,)),
        )
    assert len(recorte) == 13 * 12
    assert {l.cod_filial for l in recorte} == {filial}


def test_descricoes_em_utf8(linhas):
    descricao = next(l.descricao_dre for l in linhas if l.ordem_dre == 13)
    assert "LÍQUIDO" in descricao
