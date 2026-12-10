"""Testes de integração das seis ferramentas contra SQL independente.

Espelha a homologação H3 da Fase 5: grupos de filiais × recortes × posições
3, 5, 8 (EBITDA), 11 (EBIT) e 13, comparando o resultado das ferramentas com agregações feitas
diretamente no Databricks.
"""

from datetime import date
from decimal import Decimal

import pytest

from dre_ai.db import LeitorDatabricks
from dre_ai.ferramentas import CatalogoDRE, FilialInexistente, PosicaoInvalida
from dre_ai.regras import Classificacao, StatusComparabilidade
from dre_ai.schemas import PERIODOS, Cenario, Filtros

pytestmark = pytest.mark.integracao

TOL = Decimal("0.01")
FIM_REALIZADO = PERIODOS[Cenario.REALIZADO][1]

GRUPOS = [("01",), ("02",), ("03",), ("01", "02"), ("01", "02", "03")]
RECORTES = [
    (date(2021, 1, 1), date(2021, 12, 1)),
    (date(2022, 1, 1), date(2022, 12, 1)),
    (date(2023, 1, 1), date(2023, 12, 1)),
    (date(2021, 1, 1), date(2023, 12, 1)),
    (date(2022, 1, 1), date(2022, 3, 1)),
    (date(2023, 3, 1), date(2023, 8, 1)),
    (date(2023, 6, 1), date(2023, 12, 1)),  # sem realizado
]
POSICOES = (3, 5, 8, 11, 13)


@pytest.fixture(scope="module")
def leitor():
    with LeitorDatabricks() as l:
        yield l


@pytest.fixture(scope="module")
def catalogo(leitor):
    return CatalogoDRE(leitor)


@pytest.fixture(scope="module")
def esperado(leitor):
    """SQL independente: somas por caso e posição até o corte do realizado."""
    casos = []
    for gi, grupo in enumerate(GRUPOS):
        for ri, (ini, fim) in enumerate(RECORTES):
            for filial in grupo:
                casos.append(f"({gi}, {ri}, '{filial}', DATE'{ini}', DATE'{fim}')")
    sql = f"""
    WITH casos AS (
      SELECT * FROM VALUES {', '.join(casos)} AS casos(g, r, filial, ini, fim)
    ),
    -- EBITDA (8) e EBIT (11) pelo padrão CVM, somando as linhas componentes.
    componentes AS (
      SELECT * FROM VALUES (3, 3), (5, 5), (13, 13), (8, 5), (8, 6), (8, 10),
                           (11, 5), (11, 6), (11, 9), (11, 10) AS componentes(alvo, ordem)
    )
    SELECT c.g, c.r, k.alvo AS ordem_dre,
           SUM(v.realizado) AS realizado, SUM(v.orcado) AS orcado,
           SUM(v.previsto) AS previsto
    FROM casos c
    JOIN workspace.gold.vw_dre_comparativo v
      ON v.cod_filial = c.filial
     AND v.competencia BETWEEN c.ini AND LEAST(c.fim, DATE'{FIM_REALIZADO}')
    JOIN componentes k ON k.ordem = v.ordem_dre
    GROUP BY c.g, c.r, k.alvo
    """
    return {(r["g"], r["r"], r["ordem_dre"]): r for r in leitor.consultar(sql)}


CASOS = [(g, r) for g in range(len(GRUPOS)) for r in range(len(RECORTES))]


@pytest.mark.parametrize("g, r", CASOS)
def test_comparar_cenarios_x_sql_independente(catalogo, esperado, g, r):
    ini, fim = RECORTES[r]
    filtros = Filtros(inicio=ini, fim=fim, filiais=GRUPOS[g])
    bases = (Cenario.ORCADO, Cenario.PREVISTO) if g == 4 else (Cenario.ORCADO,)
    for base in bases:
        resultado = catalogo.comparar_cenarios(filtros, base)
        por_ordem = {l.ordem_dre: l for l in resultado.linhas}
        for ordem in POSICOES:
            linha = por_ordem[ordem]
            ref = esperado.get((g, r, ordem))
            if ini > FIM_REALIZADO:
                assert ref is None
                assert resultado.periodo.status is StatusComparabilidade.SEM_REALIZADO
                assert linha.realizado is None and linha.desvio_rs is None
                assert linha.classificacao is None
                continue
            assert linha.status is StatusComparabilidade.COMPARAVEL
            assert abs(linha.realizado - ref["realizado"]) <= TOL
            assert abs(linha.base - ref[base.value]) <= TOL
            desvio = ref["realizado"] - ref[base.value]
            assert abs(linha.desvio_rs - desvio) <= TOL
            if abs(desvio) > TOL:
                esperado_cls = (Classificacao.FAVORAVEL if desvio > 0
                                else Classificacao.DESFAVORAVEL)
                assert linha.classificacao is esperado_cls


def test_controle_c01_comparavel_2023(catalogo):
    """Homologação Fase 5, C01: RL comparável 2023 = 819.957,24 / 813.676,11."""
    res = catalogo.comparar_cenarios(Filtros(inicio=date(2023, 1, 1), fim=date(2023, 12, 1)))
    rl = next(l for l in res.linhas if l.ordem_dre == 13)
    assert (res.periodo.inicio, res.periodo.fim) == (date(2023, 1, 1), date(2023, 5, 1))
    assert res.periodo.pares == 15
    assert abs(rl.realizado - Decimal("819957.24")) <= TOL
    assert abs(rl.base - Decimal("813676.11")) <= TOL
    assert rl.classificacao is Classificacao.FAVORAVEL


def test_ebitda_ebit_padrao_cvm_na_comparacao(catalogo):
    res = catalogo.comparar_cenarios(Filtros(inicio=date(2022, 1, 1), fim=date(2022, 12, 1)))
    p = {l.ordem_dre: l for l in res.linhas}
    for ordem in (8, 11):
        assert p[ordem].status is StatusComparabilidade.COMPARAVEL
        assert p[ordem].classificacao is not None
    # E2: Resultado líquido = EBIT + Resultado financeiro + IR/CSLL.
    for campo in ("realizado", "base"):
        soma = getattr(p[11], campo) + getattr(p[7], campo) + getattr(p[12], campo)
        assert abs(soma - getattr(p[13], campo)) <= TOL


def test_desvios_conta_do_ebitda_somam_o_desvio_do_indicador(catalogo):
    filtros = Filtros(inicio=date(2022, 1, 1), fim=date(2022, 12, 1))
    linha = next(l for l in catalogo.comparar_cenarios(filtros).linhas if l.ordem_dre == 8)
    res = catalogo.maiores_desvios_conta(filtros, ordem_dre=8, sentido="todas", limite=50)
    assert res.descricao_dre.strip() == "= EBITDA"
    assert {c.ordem_dre for c in res.contas} <= {1, 2, 4, 6, 10}
    if res.total_contas_comparadas <= 50:
        assert abs(sum(c.desvio_rs for c in res.contas) - linha.desvio_rs) <= TOL


def test_cumprimento_somente_receitas(catalogo):
    res = catalogo.comparar_cenarios(Filtros(inicio=date(2022, 1, 1), fim=date(2022, 12, 1)))
    for linha in res.linhas:
        if linha.ordem_dre in (1, 3):
            assert linha.cumprimento_pct == linha.realizado / linha.base
        else:
            assert linha.cumprimento_pct is None


def test_dre_periodo_bate_controles_e_avisa(catalogo):
    res = catalogo.dre_periodo(Filtros())
    rl = next(l for l in res.linhas if l.ordem_dre == 13)
    assert rl.realizado == Decimal("5038227.39")
    assert rl.orcado == Decimal("6622493.82")
    assert rl.previsto == Decimal("6157931.19")
    assert len(res.linhas) == 13
    assert res.aviso and "05/2023" in res.aviso


def test_dre_periodo_sem_realizado(catalogo):
    res = catalogo.dre_periodo(Filtros(inicio=date(2023, 6, 1), fim=date(2023, 12, 1)))
    assert all(l.realizado is None for l in res.linhas)
    assert res.aviso.startswith("Não há realizado")


def test_evolucao_mensal(catalogo):
    res = catalogo.evolucao_mensal(Filtros(), 13)
    assert len(res.pontos) == 36
    assert all(p.realizado is None for p in res.pontos if p.competencia > FIM_REALIZADO)
    total = sum(p.realizado for p in res.pontos if p.realizado is not None)
    assert total == Decimal("5038227.39")


@pytest.mark.parametrize("ordem", [0, 14])
def test_posicao_invalida(catalogo, ordem):
    with pytest.raises((PosicaoInvalida, ValueError)):
        catalogo.evolucao_mensal(Filtros(), ordem)


@pytest.mark.parametrize("ordem", [8, 11])
def test_evolucao_ebitda_ebit(catalogo, ordem):
    res = catalogo.evolucao_mensal(Filtros(), ordem)
    assert len(res.pontos) == 36
    com_realizado = [p.competencia for p in res.pontos if p.realizado is not None]
    assert (min(com_realizado), max(com_realizado)) == PERIODOS[Cenario.REALIZADO]
    assert all(p.orcado is not None and p.previsto is not None for p in res.pontos)


def test_filial_inexistente(catalogo):
    with pytest.raises(FilialInexistente):
        catalogo.dre_periodo(Filtros(filiais=("99",)))


def test_ranking_soma_igual_ao_consolidado(catalogo):
    filtros = Filtros(inicio=date(2022, 1, 1), fim=date(2023, 12, 1))
    ranking = catalogo.ranking_filiais(filtros, 3)
    consolidado = next(
        l for l in catalogo.comparar_cenarios(filtros).linhas if l.ordem_dre == 3
    )
    assert len(ranking.filiais) == 3
    assert sum(f.realizado for f in ranking.filiais) == consolidado.realizado
    assert sum(f.base for f in ranking.filiais) == consolidado.base
    desvios = [f.desvio_rs for f in ranking.filiais]
    assert desvios == sorted(desvios)


@pytest.mark.parametrize("ordem", [None, 6])
def test_desvios_conta_fecham_com_dre(catalogo, ordem):
    filtros = Filtros(inicio=date(2022, 1, 1), fim=date(2022, 12, 1))
    res = catalogo.maiores_desvios_conta(filtros, ordem_dre=ordem, sentido="todas", limite=50)
    comparacao = {l.ordem_dre: l for l in catalogo.comparar_cenarios(filtros).linhas}
    assert res.total_contas_comparadas == len(res.contas) <= 50
    desvios = [c.desvio_rs for c in res.contas]
    assert desvios == sorted(desvios)
    analiticas = [o for o, l in comparacao.items() if not l.subtotal and l.realizado is not None]
    posicoes = [ordem] if ordem is not None else analiticas
    assert all(c.ordem_dre in posicoes for c in res.contas)
    for cenario_soma, campo in (("realizado", "realizado"), ("base", "base")):
        soma_contas = sum(getattr(c, campo) for c in res.contas)
        soma_dre = sum(getattr(comparacao[o], cenario_soma) for o in posicoes)
        assert abs(soma_contas - soma_dre) <= TOL


def test_desvios_conta_favoraveis(catalogo):
    filtros = Filtros(inicio=date(2022, 1, 1), fim=date(2022, 12, 1))
    res = catalogo.maiores_desvios_conta(filtros, sentido="favoraveis", limite=5)
    desvios = [c.desvio_rs for c in res.contas]
    assert desvios == sorted(desvios, reverse=True)
    assert len(res.contas) == 5


def test_cobertura_dados(catalogo):
    res = catalogo.cobertura_dados()
    assert {(p.cenario, p.inicio, p.fim) for p in res.periodos} == {
        (c, ini, fim) for c, (ini, fim) in PERIODOS.items()
    }
    assert [f.cod_filial for f in res.filiais] == ["01", "02", "03"]
    assert len(res.posicoes) == 13
    assert {p.ordem_dre for p in res.posicoes if p.calculada_cvm} == {8, 11}


def test_rastreabilidade_expoe_sql_e_parametros(catalogo):
    res = catalogo.comparar_cenarios(Filtros(filiais=("02",)))
    assert "vw_dre_comparativo" in res.rastreabilidade.sql
    assert res.rastreabilidade.parametros["filial_0"] == "02"
