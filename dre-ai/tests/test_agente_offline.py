"""Testes offline do agente com leitor e modelo falsos."""

from datetime import date
from decimal import Decimal

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from dre_ai.agente import MENSAGEM_FORA_DO_ESCOPO, AgenteDRE
from dre_ai.ferramentas import CatalogoDRE
from dre_ai.intencao import Intencao

from falsos import LeitorFalso

# Lucro sintético 2023 (jan–mai): realizado (176 + 144 + 144) × 5 = 2.320; orçado 160 × 3 × 5 = 2.400


class InterpretadorFixo:
    def __init__(self, intencao: Intencao) -> None:
        self.intencao = intencao
        self.chamadas = 0

    def invoke(self, _mensagens):
        self.chamadas += 1
        return self.intencao


def _agente(intencao: Intencao | None = None, narracao: str = "", redacao: str = "regras"):
    modelo = GenericFakeChatModel(messages=iter([AIMessage(narracao)]))
    agente = AgenteDRE(CatalogoDRE(LeitorFalso()), modelo, redacao=redacao)
    agente._interpretador = InterpretadorFixo(intencao or Intencao(ferramenta="fora_do_escopo"))
    return agente


def test_ebitda_padrao_cvm_respondido():
    # EBITDA sintético = margem 400 + despesas -200 + outras -5 = 195 por mês e filial (× fator).
    # 2023 comparável (jan–mai): realizado 195 × (1,1 + 0,9 + 0,9) × 5 = 2.827,50; orçado 195 × 3 × 5.
    agente = _agente(Intencao(ferramenta="comparar_cenarios", ordem_dre=8))
    r = agente.responder("Como ficou o EBITDA de 2023 contra o orçamento?")
    assert r.origem_texto == "regras"
    assert agente._interpretador.chamadas == 1
    assert "EBITDA: Realizado R$ 2.827,50 contra Orçado R$ 2.925,00" in r.texto
    assert "desfavorável" in r.texto


def test_fora_do_escopo():
    r = _agente().responder("Qual a capital da França?")
    assert r.origem_texto == "recusa" and r.texto == MENSAGEM_FORA_DO_ESCOPO


def test_fora_do_escopo_com_periodo_invalido_vira_esclarecimento():
    r = _agente().responder("Qual o lucro de 2019?")
    assert r.origem_texto == "esclarecimento"
    assert "fora do período" in r.texto


def test_redacao_por_regras_padrao():
    r = _agente(Intencao(ferramenta="comparar_cenarios", ordem_dre=13)).responder("lucro de 2023 contra o orçamento")
    assert r.origem_texto == "regras"
    assert r.texto == (
        "Realizado x Orçado (consolidado das filiais, 01/2023 a 12/2023). "
        "Resultado líquido do exercício: Realizado R$ 2.320,00 contra Orçado R$ 2.400,00, "
        "desvio de -R$ 80,00 (-3,33%), desfavorável. "
        "Comparação feita no período comparável 01/2023 a 05/2023, pois o realizado vai até 05/2023."
    )
    linha = r.resultado.linhas[-1]
    assert (linha.realizado, linha.base) == (Decimal("2320"), Decimal("2400"))
    assert r.resultado.periodo.fim == date(2023, 5, 1)


def test_redacao_pelo_modelo_aceita_quando_fiel():
    texto = ("Entre 01/2023 e 05/2023 o lucro foi R$ 2.320,00 contra R$ 2.400,00 orçados, "
             "desvio de -R$ 80,00 (-3,33%), Desfavorável.")
    r = _agente(Intencao(ferramenta="comparar_cenarios", ordem_dre=13), texto, "modelo").responder(
        "lucro de 2023 contra o orçamento")
    assert r.origem_texto == "modelo", (r.numeros_rejeitados, r.avaliacoes_rejeitadas)
    assert r.texto == texto
    assert len(r.resumo["linhas"]) == 1  # foco na linha pedida


@pytest.mark.parametrize(
    "texto, campo, rejeitado",
    [
        ("O lucro foi de R$ 9.999,99.", "numeros_rejeitados", "9999.99"),
        ("Desvio de R$ 80,00 (3,33%) a menor.", "numeros_rejeitados", None),  # sem sinal: aceito
        ("Desvio de -R$ 80,00 (-3,33%), Favorável.", "avaliacoes_rejeitadas", "Favorável"),
        ("Desvio de R$ -80,00 e -2.320,00 de lucro.", "numeros_rejeitados", "-2320.00"),
    ],
)
def test_redacao_pelo_modelo_rejeitada_volta_para_regras(texto, campo, rejeitado):
    r = _agente(Intencao(ferramenta="comparar_cenarios", ordem_dre=13), texto, "modelo").responder("lucro de 2023")
    if rejeitado is None:
        assert r.origem_texto == "modelo"
        return
    assert r.origem_texto == "regras"
    assert rejeitado in getattr(r, campo)
    assert "R$ 2.320,00" in r.texto


def test_evolucao_do_ebit():
    # EBIT = EBITDA 195 + depreciação -5 = 190 por mês e filial (× fator).
    r = _agente(Intencao(ferramenta="evolucao_mensal", ordem_dre=11)).responder("EBIT mês a mês em 2022")
    assert r.origem_texto == "regras"
    jan = r.resultado.pontos[0]
    assert (jan.realizado, jan.orcado) == (Decimal("551.0"), Decimal("570"))


def test_periodo_sem_realizado():
    r = _agente(Intencao(ferramenta="comparar_cenarios", ordem_dre=13)).responder("lucro no segundo semestre de 2023")
    assert r.resultado.linhas[-1].realizado is None
    assert "Não há realizado no recorte" in r.texto


@pytest.mark.parametrize(
    "ferramenta, trecho",
    [
        ("dre_periodo", "Resultado líquido do exercício: Realizado R$ 5.568,00, Orçado R$ 5.760,00, Previsto R$ 6.048,00."),
        ("evolucao_mensal", "12 meses com realizado"),
        ("ranking_filiais", "Pior desempenho: Rio de Janeiro"),
        ("cobertura_dados", "Realizado de 01/2021 a 05/2023"),
    ],
)
def test_narrativas_por_regras(ferramenta, trecho):
    r = _agente(Intencao(ferramenta=ferramenta)).responder("resultado em 2022")
    assert r.origem_texto == "regras"
    assert trecho in r.texto, r.texto


def test_esclarecimento_sem_texto_tecnico():
    r = _agente(Intencao(ferramenta="dre_periodo")).responder("Qual o lucro de 2019?")
    assert r.origem_texto == "esclarecimento"
    assert r.texto == "competência 01/2019 fora do período disponível (01/2021 a 12/2023)."


def test_interpretacao_por_regras_sem_modelo():
    agente = AgenteDRE(CatalogoDRE(LeitorFalso()), interpretacao="regras")
    assert agente.modelo is None
    r = agente.responder("Como ficou o lucro de 2023 contra o orçamento?")
    assert (r.ferramenta, r.origem_texto) == ("comparar_cenarios", "regras")
    assert "R$ 2.320,00" in r.texto
    assert agente.responder("Escreva um poema sobre contabilidade").origem_texto == "recusa"


def test_redacao_modelo_exige_interpretacao_modelo():
    with pytest.raises(ValueError):
        AgenteDRE(CatalogoDRE(LeitorFalso()), interpretacao="regras", redacao="modelo")
