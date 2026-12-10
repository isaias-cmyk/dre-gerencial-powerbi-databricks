"""Testes offline dos contratos Pydantic."""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from dre_ai.schemas import Cenario, Filtros, LinhaDRE


def _linha(**ajustes):
    base = dict(
        cod_filial="01", filial="Filial 01", competencia=date(2022, 3, 1), ano=2022,
        ordem_dre=13, descricao_dre="= RESULTADO LÍQUIDO DO EXERCÍCIO", subtotal=1,
        realizado=Decimal("10.00"), orcado=Decimal("12.00"), previsto=Decimal("11.00"),
    )
    base.update(ajustes)
    return LinhaDRE.model_validate(base)


def test_null_de_realizado_permanece_none():
    linha = _linha(competencia=date(2023, 8, 1), ano=2023, realizado=None)
    assert linha.realizado is None
    assert linha.valor(Cenario.REALIZADO) is None


def test_realizado_apos_maio_2023_e_rejeitado():
    with pytest.raises(ValidationError, match="realizado preenchido fora"):
        _linha(competencia=date(2023, 6, 1), ano=2023)


def test_ebitda_com_valor_vindo_da_view_e_rejeitado():
    with pytest.raises(ValidationError, match="EBITDA/EBIT"):
        _linha(ordem_dre=8, descricao_dre="= EBITDA")


def test_ebitda_calculado_pelo_padrao_cvm_e_aceito():
    linha = _linha(ordem_dre=8, descricao_dre="= EBITDA", calculada=True)
    assert linha.calculada_cvm and linha.realizado == Decimal("10.00")


def test_ebit_sem_valor_na_view():
    linha = _linha(ordem_dre=11, descricao_dre="= EBIT",
                   realizado=None, orcado=None, previsto=None)
    assert linha.calculada_cvm and not linha.calculada


@pytest.mark.parametrize("ordem", [0, 14])
def test_ordem_fora_das_13_posicoes(ordem):
    with pytest.raises(ValidationError):
        _linha(ordem_dre=ordem)


def test_campo_extra_e_rejeitado():
    with pytest.raises(ValidationError):
        _linha(tipolancamento=-1)


def test_filtros_normalizam_para_inicio_do_mes():
    f = Filtros(inicio=date(2022, 1, 15), fim=date(2022, 3, 31))
    assert (f.inicio, f.fim) == (date(2022, 1, 1), date(2022, 3, 1))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"inicio": date(2020, 12, 1)},
        {"fim": date(2024, 1, 1)},
        {"inicio": date(2023, 2, 1), "fim": date(2023, 1, 1)},
        {"filiais": ()},
        {"filiais": ("01'; DROP TABLE x",)},
        {"campo_desconhecido": 1},
    ],
)
def test_filtros_invalidos(kwargs):
    with pytest.raises(ValidationError):
        Filtros(**kwargs)


def test_filiais_deduplicadas_e_ordenadas():
    assert Filtros(filiais=("02", "01", "02")).filiais == ("01", "02")
