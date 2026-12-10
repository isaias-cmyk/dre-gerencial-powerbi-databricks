"""Testes offline das regras financeiras (espelho das medidas DAX)."""

from datetime import date
from decimal import Decimal as D

import pytest

from dre_ai.schemas import LinhaDRE
from dre_ai.regras import (
    Classificacao,
    calcular_linhas_cvm,
    classificar,
    corte_comparavel,
    cumprimento,
    desvio,
    desvio_percentual,
    impacto,
    somar,
    somar_completo,
)


def test_somar_preserva_ausencia():
    assert somar([None, None]) is None
    assert somar([]) is None
    assert somar([D("1.10"), None, D("2.00")]) == D("3.10")


def test_somar_completo_exige_todos():
    assert somar_completo([D("1"), None]) is None
    assert somar_completo([]) is None
    assert somar_completo([D("1"), D("-3")]) == D("-2")


def test_desvio_e_percentual():
    assert desvio(D("110"), D("100")) == D("10")
    assert desvio(None, D("100")) is None
    assert desvio_percentual(D("-120"), D("-100")) == D("-0.2")  # gasto maior: desfavorável
    assert desvio_percentual(D("5"), D("0")) is None
    assert desvio_percentual(D("5"), None) is None


@pytest.mark.parametrize(
    "valor, esperado",
    [
        (D("0.01"), Classificacao.EM_LINHA),
        (D("-0.01"), Classificacao.EM_LINHA),
        (D("0.02"), Classificacao.FAVORAVEL),
        (D("-0.02"), Classificacao.DESFAVORAVEL),
        (None, None),
    ],
)
def test_classificacao(valor, esperado):
    assert classificar(valor) == esperado


def test_gasto_abaixo_do_orcado_e_favoravel():
    # Custos no sinal da DRE: realizado -90, orçado -100 → desvio +10 → favorável
    assert classificar(impacto(4, desvio(D("-90"), D("-100")))) is Classificacao.FAVORAVEL


@pytest.mark.parametrize("ordem", [8, 11])
def test_ebitda_ebit_tem_impacto_de_resultado(ordem):
    # Indicadores de resultado: realizado acima da base é favorável.
    assert impacto(ordem, D("10")) == D("10")


def _linha_dre(ordem, realizado, orcado=D("0"), previsto=D("0")):
    return LinhaDRE(cod_filial="01", filial="F", competencia=date(2022, 1, 1), ano=2022,
                    ordem_dre=ordem, descricao_dre=str(ordem), subtotal=ordem in (5, 8, 11),
                    realizado=realizado, orcado=orcado, previsto=previsto)


def test_calcular_linhas_cvm():
    valores = {5: D("400"), 6: D("-200"), 9: D("-5"), 10: D("-5")}
    linhas = [_linha_dre(o, v) for o, v in valores.items()]
    linhas += [_linha_dre(o, None, None, None) for o in (8, 11)]
    calc = {l.ordem_dre: l for l in calcular_linhas_cvm(linhas)}
    assert calc[8].realizado == D("195") and calc[8].calculada
    assert calc[11].realizado == D("190") and calc[11].calculada
    assert calc[5] is linhas[0]  # demais linhas inalteradas


def test_cvm_ausente_quando_margem_ausente():
    # NULL de realizado na margem não vira zero no EBITDA.
    linhas = [_linha_dre(5, None), _linha_dre(6, D("-200")), _linha_dre(9, D("-5")),
              _linha_dre(10, D("-5")), _linha_dre(8, None, None, None), _linha_dre(11, None, None, None)]
    calc = {l.ordem_dre: l for l in calcular_linhas_cvm(linhas)}
    assert calc[8].realizado is None and calc[11].realizado is None
    assert calc[8].orcado == D("0")  # margem orçada presente (zero): calcula


def test_cumprimento_so_receitas_com_orcado_positivo():
    assert cumprimento(1, D("90"), D("100")) == D("0.9")
    assert cumprimento(3, D("90"), D("100")) == D("0.9")
    assert cumprimento(13, D("90"), D("100")) is None
    assert cumprimento(1, D("90"), D("0")) is None
    assert cumprimento(1, D("-1"), D("100")) is None


def test_corte_comparavel():
    meses_2023 = [date(2023, m, 1) for m in range(1, 13)]
    assert corte_comparavel(("01",), meses_2023) == date(2023, 5, 1)
    assert corte_comparavel(("01",), meses_2023[6:]) is None
    assert corte_comparavel((), meses_2023) is None
    assert corte_comparavel(("01", "02"), [date(2022, 3, 1)]) == date(2022, 3, 1)
