"""Testes offline: extração por regras, resolvedor e guardas."""

from datetime import date
from decimal import Decimal as D

import pytest

from dre_ai.extracao import extrair_filiais, extrair_periodo, extrair_posicao
from dre_ai.guardas import extrair_numeros, numeros_sem_origem
from dre_ai.intencao import Intencao, IntencaoInvalida, Resolvedor
from dre_ai.schemas import Cenario

from falsos import FILIAIS


@pytest.mark.parametrize(
    "pergunta, esperado",
    [
        ("Como ficou o lucro de 2023?", (date(2023, 1, 1), date(2023, 12, 1))),
        ("receita em março de 2022", (date(2022, 3, 1), date(2022, 3, 1))),
        ("custos em mar/2022", (date(2022, 3, 1), date(2022, 3, 1))),
        ("margem em 03/2022", (date(2022, 3, 1), date(2022, 3, 1))),
        ("despesas no 2º trimestre de 2022", (date(2022, 4, 1), date(2022, 6, 1))),
        ("despesas no segundo trimestre de 2022", (date(2022, 4, 1), date(2022, 6, 1))),
        ("resultado no T3 2021", (date(2021, 7, 1), date(2021, 9, 1))),
        ("primeiro semestre de 2023", (date(2023, 1, 1), date(2023, 6, 1))),
        ("de 2021 a 2022", (date(2021, 1, 1), date(2022, 12, 1))),
        ("de março a junho de 2022", (date(2022, 3, 1), date(2022, 6, 1))),
        ("entre jan/2022 e mai/2023", (date(2022, 1, 1), date(2023, 5, 1))),
        ("tendência desde 2022", (date(2022, 1, 1), date(2023, 12, 1))),
        ("a partir de março de 2023", (date(2023, 3, 1), date(2023, 12, 1))),
        ("acumulado até maio de 2022", (date(2021, 1, 1), date(2022, 5, 1))),
        ("qual a maior margem?", None),
        ("qual o maior desvio na margem de 2022", (date(2022, 1, 1), date(2022, 12, 1))),
    ],
)
def test_extrair_periodo(pergunta, esperado):
    assert extrair_periodo(pergunta) == esperado


@pytest.fixture
def resolvedor():
    return Resolvedor(FILIAIS)


@pytest.mark.parametrize(
    "pergunta, esperado",
    [
        ("lucro de São Paulo", ("01",)),
        ("receita do Rio e de Floripa", ("02", "03")),
        ("compare SP com RJ", ("01", "02")),
        ("quais são as contas com maior desvio?", None),
        ("resultado consolidado", None),
    ],
)
def test_extrair_filiais(resolvedor, pergunta, esperado):
    assert extrair_filiais(pergunta, resolvedor.apelidos) == esperado


@pytest.mark.parametrize(
    "pergunta, ordem",
    [
        ("como está o lucro?", 13),
        ("receita líquida de 2022", 3),
        ("faturamento", 1),
        ("margem de contribuição", 5),
        ("custos", 4),
        ("despesas operacionais", 6),
        ("despesas financeiras", 7),
        ("qual a capital da França?", None),
    ],
)
def test_extrair_posicao(pergunta, ordem):
    assert extrair_posicao(pergunta) == ordem


def test_texto_prevalece_sobre_modelo(resolvedor):
    # Caso real observado: o modelo pôs o ano em `limite` e omitiu o período.
    intencao = Intencao(ferramenta="comparar_cenarios", base="orcado", ordem_dre=13, limite=2023)
    chamada = resolvedor.resolver(intencao, "Como ficou o lucro de 2023 contra o orçamento?")
    f = chamada.argumentos["filtros"]
    assert (f.inicio, f.fim, f.filiais) == (date(2023, 1, 1), date(2023, 12, 1), None)
    assert chamada.argumentos["base"] is Cenario.ORCADO
    assert chamada.foco_ordem == 13


def test_modelo_lista_todas_filiais_mas_texto_nao_cita(resolvedor):
    intencao = Intencao(ferramenta="dre_periodo", filiais=["01", "02", "03"])
    chamada = resolvedor.resolver(intencao, "DRE de 2022")
    assert chamada.argumentos["filtros"].filiais is None


def test_posicao_por_palavra_chave_quando_modelo_omite(resolvedor):
    chamada = resolvedor.resolver(Intencao(ferramenta="ranking_filiais"), "pior filial em margem em 2022")
    assert chamada.argumentos["ordem_dre"] == 5
    assert not chamada.notas


def test_posicao_padrao_com_nota(resolvedor):
    chamada = resolvedor.resolver(Intencao(ferramenta="evolucao_mensal"), "mostre a tendência")
    assert chamada.argumentos["ordem_dre"] == 13
    assert any("Resultado Líquido" in n for n in chamada.notas)


def test_periodo_fora_da_base(resolvedor):
    with pytest.raises(IntencaoInvalida, match="fora do período"):
        resolvedor.resolver(Intencao(ferramenta="dre_periodo"), "DRE de 2019")


def test_limite_normalizado(resolvedor):
    chamada = resolvedor.resolver(
        Intencao(ferramenta="maiores_desvios_conta", limite=2023), "contas com maior desvio em 2023"
    )
    assert chamada.argumentos["limite"] == 20


def test_sem_pergunta_usa_campos_do_modelo(resolvedor):
    chamada = resolvedor.resolver(Intencao(ferramenta="dre_periodo", inicio="2022-03", filiais=["Rio de Janeiro"]))
    f = chamada.argumentos["filtros"]
    assert (f.inicio, f.fim, f.filiais) == (date(2022, 3, 1), date(2022, 3, 1), ("02",))


@pytest.mark.parametrize("pergunta, ordem", [
    ("Qual o EBITDA?", 8), ("e o LAJIDA de 2022?", 8),
    ("ebit de 2022", 11), ("Como ficou o LAJIR?", 11),
    ("margem e EBITDA", 5),  # primeira linha citada
])
def test_ebitda_ebit_por_palavra_chave(pergunta, ordem):
    assert extrair_posicao(pergunta) == ordem


def test_extrair_numeros_formato_brasileiro():
    assert extrair_numeros("R$ 1.234.567,89 e -4,03% em 05/2023, -R$ 7,5") == [
        (D("1234567.89"), 2, False), (D("4.03"), 2, True), (D("5"), 0, False), (D("2023"), 0, False), (D("7.5"), 1, True)
    ]


RESUMO = {"periodo_comparavel": "01/2023 a 05/2023", "linhas": [
    {"realizado": "R$ 819.957,24", "orcado": "R$ 813.676,11", "desvio": "R$ 6.281,13", "desvio_pct": "0,77%"}
]}


@pytest.mark.parametrize(
    "texto",
    [
        "Realizado de R$ 819.957,24 contra R$ 813.676,11, desvio de R$ 6.281,13 (0,77%).",
        "O lucro foi de cerca de R$ 820 mil, 0,8% acima do orçado, entre 01/2023 e 05/2023.",
        "Desvio favorável de R$ 6,3 mil.",
    ],
)
def test_guarda_aceita_numeros_com_origem(texto):
    assert numeros_sem_origem(texto, RESUMO) == []


@pytest.mark.parametrize(
    "texto, inventado",
    [
        ("O lucro foi de R$ 5.038.227,39.", "5038227.39"),
        ("Desvio de -R$ 211.364,63.", "-211364.63"),
        ("Crescimento de 15,2% no período.", "15.2"),
    ],
)
def test_guarda_rejeita_numero_inventado(texto, inventado):
    assert inventado in numeros_sem_origem(texto, RESUMO)


@pytest.mark.parametrize(
    "pergunta, base",
    [("acima do previsto", "previsto"), ("versus orçamento", "orcado"), ("bateu a meta?", "orcado"),
     ("ranking das filiais", None)],
)
def test_extrair_base(pergunta, base):
    from dre_ai.extracao import extrair_base
    assert extrair_base(pergunta) == base


def test_caso_20_base_do_texto(resolvedor):
    intencao = Intencao(ferramenta="ranking_filiais", base="orcado", ordem_dre=5)
    chamada = resolvedor.resolver(intencao, "Qual filial ficou mais acima do previsto na margem em 2021?")
    assert chamada.argumentos["base"] is Cenario.PREVISTO


def test_caso_24_pede_contas(resolvedor):
    intencao = Intencao(ferramenta="comparar_cenarios", ordem_dre=6)
    chamada = resolvedor.resolver(intencao, "Que despesas operacionais estouraram o orçamento em 2021?")
    assert chamada.ferramenta == "maiores_desvios_conta"
    assert chamada.argumentos["ordem_dre"] == 6


def test_sinal_invertido_e_rejeitado():
    resumo = {"linhas": [{"desvio": "R$ 232.542,17", "desvio_pct": "1,14%", "avaliacao": "Favorável"}]}
    texto = "Desvio de R$ 232.542,17 (-1,14%), Favorável."  # caso 4 da avaliação
    assert numeros_sem_origem(texto, resumo) == ["-1.14"]


def test_avaliacao_inventada_e_rejeitada():
    from dre_ai.guardas import avaliacoes_sem_origem
    resumo = {"linhas": [{"realizado": "-R$ 16.833,09", "orcado": "-R$ 16.670,98"}]}
    assert avaliacoes_sem_origem("Foi Favorável em relação ao orçado.", resumo) == ["Favorável"]
    assert avaliacoes_sem_origem("Desfavorável.", {"a": "Desfavorável"}) == []
    assert avaliacoes_sem_origem("Desfavorável.", {"a": "Favorável"}) == ["Desfavorável"]
