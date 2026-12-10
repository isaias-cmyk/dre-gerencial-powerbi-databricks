"""Interface Streamlit em modo demonstração (snapshot + interpretador por regras)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture
def at(monkeypatch):
    # Sem Ollama e sem Databricks: o teste não depende da máquina.
    monkeypatch.setenv("DRE_AI_OLLAMA_URL", "http://127.0.0.1:9")
    teste = AppTest.from_file(APP, default_timeout=60)
    teste.run()
    return teste


def test_abre_em_modo_demo_sem_erros(at):
    assert not at.exception
    assert at.sidebar.radio[0].value == "Demonstração (snapshot local)"
    assert [t.label for t in at.tabs] == ["💬 Pergunte à DRE", "DRE comparativa", "Evolução e filiais",
                                          "Desvios por conta"]


def test_aba_dre_mostra_lucro_comparavel_2023(at):
    tabela = at.tabs[1].dataframe[0].value
    lucro = tabela[tabela["Linha da DRE"] == "Resultado líquido do exercício"].iloc[0]
    assert (lucro["Realizado"], lucro["Orçado"]) == ("R$ 819.957,24", "R$ 813.676,11")
    assert lucro["Avaliação"] == "Favorável"


def test_pergunta_sugerida_no_chat(at):
    at.button(key="sug-0").click().run()
    assert not at.exception
    texto = " ".join(m.value for m in at.tabs[0].markdown)
    assert r"R\$ 819.957,24" in texto


def test_ebitda_respondido_no_chat(at):
    at.chat_input[0].set_value("Como ficou o EBITDA de 2023 contra o orçamento?").run()
    assert not at.exception
    texto = " ".join(m.value for m in at.tabs[0].markdown)
    assert "EBITDA: Realizado" in texto and "homologação" not in texto
