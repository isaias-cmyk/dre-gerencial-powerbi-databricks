"""DRE AI — interface Streamlit.

Uso:  streamlit run app.py

Modo demonstração (padrão): dados do snapshot local, sem Databricks. A
pergunta em linguagem natural usa o Qwen3 8B no Ollama quando ele está
disponível; sem Ollama, um interpretador por palavras-chave (limitado).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import date
from decimal import Decimal
from typing import Any

import streamlit as st

# Permite rodar sem `pip install -e .` (ex.: Streamlit Community Cloud).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from dre_ai import apresentacao as ap  # noqa: E402
from dre_ai.agente import MODELO_PADRAO, AgenteDRE, Resposta  # noqa: E402
from dre_ai.ferramentas import CatalogoDRE  # noqa: E402
from dre_ai.formatacao import NOME_CENARIO, brl, mes  # noqa: E402
from dre_ai.schemas import LINHAS_PENDENTES_HOMOLOGACAO, PERIODOS, Cenario, Filtros  # noqa: E402
from dre_ai.snapshot import LeitorSnapshot, SnapshotInvalido  # noqa: E402

OLLAMA_URL = os.environ.get("DRE_AI_OLLAMA_URL", "http://localhost:11434")
FONTE_DEMO = "Demonstração (snapshot local)"
FONTE_DATABRICKS = "Databricks (ao vivo)"
INTERP_MODELO = f"{MODELO_PADRAO} via Ollama"
INTERP_REGRAS = "Palavras-chave (sem LLM)"
SUGESTOES = [
    "Como ficou o lucro de 2023 contra o orçamento?",
    "Qual filial teve o pior desvio na receita líquida em 2022?",
    "Que despesas operacionais estouraram o orçamento em 2021?",
    "Como evoluiu o lucro mês a mês em 2022?",
    "Mostre a DRE do Rio de Janeiro no segundo trimestre de 2021",
    "Qual o EBITDA de 2022?",
]

st.set_page_config(page_title="DRE AI · XPBucks", page_icon="📊", layout="wide")

st.markdown(
    f"""
    <style>
      .block-container {{ padding-top: 1.6rem; }}
      .dre-titulo {{ border-left: 6px solid {ap.DOURADO}; padding: .2rem 0 .2rem .9rem; margin-bottom: .6rem; }}
      .dre-titulo h1 {{ color: {ap.VERDE}; font-size: 1.9rem; margin: 0; }}
      .dre-titulo p {{ color: #4A4F57; margin: .15rem 0 0 0; }}
      .dre-selo {{ display:inline-block; font-size:.75rem; padding:.1rem .5rem; border-radius:999px;
                  border:1px solid {ap.DOURADO}; color:{ap.VERDE}; background:{ap.NEUTRO_CLARO}; margin-right:.3rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# --- recursos -----------------------------------------------------------------


def ollama_disponivel() -> bool:
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=1.5) as r:
            nomes = {m["name"] for m in json.load(r).get("models", [])}
        return MODELO_PADRAO in nomes
    except Exception:  # noqa: BLE001 - qualquer falha = indisponível
        return False


def databricks_configurado() -> bool:
    try:
        from dre_ai.config import obter_configuracao

        obter_configuracao()
        return True
    except Exception:  # noqa: BLE001
        return False


# `versao` = id da classe: quando o Streamlit recarrega os módulos de `dre_ai`
# (código editado com o app aberto), o cache não devolve objetos das classes antigas.
@st.cache_resource(show_spinner="Carregando dados…")
def obter_catalogo(fonte: str, versao: int) -> CatalogoDRE:
    if fonte == FONTE_DATABRICKS:
        from dre_ai.db import LeitorDatabricks

        return CatalogoDRE(LeitorDatabricks())
    return CatalogoDRE(LeitorSnapshot())


@st.cache_resource(show_spinner=False)
def obter_agente(fonte: str, interpretacao: str, redacao: str, versao: int) -> AgenteDRE:
    return AgenteDRE(
        obter_catalogo(fonte, versao),
        interpretacao="modelo" if interpretacao == INTERP_MODELO else "regras",
        redacao=redacao,  # type: ignore[arg-type]
    )


# --- barra lateral ------------------------------------------------------------

with st.sidebar:
    st.markdown(f"### Configuração")
    fontes = [FONTE_DEMO] + ([FONTE_DATABRICKS] if databricks_configurado() else [])
    fonte = st.radio("Fonte de dados", fontes, help="Sem .env do Databricks, só a demonstração fica disponível.")
    com_ollama = ollama_disponivel()
    interpretacoes = ([INTERP_MODELO] if com_ollama else []) + [INTERP_REGRAS]
    interpretacao = st.radio(
        "Interpretação da pergunta", interpretacoes,
        help="O LLM só escolhe a consulta. Período, filial, linha e cenário citados são lidos por regras e prevalecem.",
    )
    if not com_ollama:
        st.caption(f"Ollama com `{MODELO_PADRAO}` não encontrado: perguntas livres ficam limitadas às palavras-chave.")
    redacao = "regras"
    if interpretacao == INTERP_MODELO:
        redacao = "modelo" if st.toggle(
            "Redação pelo LLM (experimental)",
            help="O texto do modelo passa por guardas de número, sinal e avaliação; se falhar, volta ao texto por regras.",
        ) else "regras"

    try:
        VERSAO = id(CatalogoDRE) ^ id(AgenteDRE) ^ id(Filtros)
        catalogo = obter_catalogo(fonte, VERSAO)
    except SnapshotInvalido as erro:
        st.error(f"Snapshot inválido: {erro}. Gere de novo com `python scripts/gerar_snapshot.py`.")
        st.stop()
    except Exception as erro:  # noqa: BLE001
        st.error(f"Não foi possível conectar ao Databricks: {erro}")
        st.stop()

    leitor = catalogo.leitor
    if isinstance(leitor, LeitorSnapshot):
        controle = leitor.manifesto["controle_linha_13"]
        st.caption(f"Snapshot gerado em {date.fromisoformat(leitor.manifesto['gerado_em'][:10]):%d/%m/%Y}. "
                   f"Controle da linha 13 (Realizado): {brl(Decimal(controle['realizado']))}.")
    st.divider()
    st.caption("Realizado: 01/2021 a 05/2023 · Orçado e Previsto: 01/2021 a 12/2023. "
               "EBITDA e EBIT não são calculados (pendentes de homologação contábil). "
               "Dados fictícios (base didática).")

cobertura = catalogo.cobertura_dados()
FILIAIS = {f.cod_filial: f.filial for f in cobertura.filiais}
POSICOES = {p.ordem_dre: ap._titulo_linha(p.descricao_dre) for p in cobertura.posicoes
            if p.ordem_dre not in LINHAS_PENDENTES_HOMOLOGACAO}
MESES = [date(a, m, 1) for a in range(PERIODOS[Cenario.ORCADO][0].year, PERIODOS[Cenario.ORCADO][1].year + 1)
         for m in range(1, 13)]

st.markdown(
    f"""<div class="dre-titulo"><h1>DRE AI · XPBucks</h1>
    <p>Perguntas sobre a DRE gerencial respondidas com consultas fixas e regras financeiras validadas.</p></div>
    <span class="dre-selo">{fonte}</span><span class="dre-selo">{interpretacao}</span>
    <span class="dre-selo">Texto: {"LLM com guardas" if redacao == "modelo" else "regras"}</span>""",
    unsafe_allow_html=True,
)


# --- componentes --------------------------------------------------------------


def mostrar_resultado(resultado: Any, chave: str) -> None:
    grafico = ap.grafico(resultado)
    if grafico is not None:
        st.altair_chart(grafico, width="stretch")
    df = ap.tabela(resultado)
    # Até 15 linhas cabem inteiras (a DRE tem 13); acima disso, rolagem.
    altura = 35 * (len(df) + 1) + 3 if len(df) <= 15 else "auto"
    st.dataframe(ap.colorir_avaliacao(df), hide_index=True, width="stretch", height=altura, key=f"tab-{chave}")
    periodo = getattr(resultado, "periodo", None)
    if periodo is not None and periodo.inicio is not None:
        st.caption(f"Período comparável: {mes(periodo.inicio)} a {mes(periodo.fim)} "
                   f"({periodo.pares} pares filial-mês com realizado).")


def mostrar_rastro(resultado: Any) -> None:
    rastro = resultado.rastreabilidade
    st.caption("Fontes: " + ", ".join(f"`{f}`" for f in rastro.fontes))
    st.code(rastro.sql.strip(), language="sql")
    st.caption("Parâmetros: " + ", ".join(f"{k} = {v}" for k, v in rastro.parametros.items()))


def mostrar_resposta(r: Resposta, chave: str) -> None:
    st.markdown(ap.escapar_markdown(r.texto))
    if r.origem_texto in ("recusa", "esclarecimento"):
        return
    for nota in r.notas:
        st.caption(f"ℹ️ {nota}")
    if r.numeros_rejeitados or r.avaliacoes_rejeitadas:
        st.caption("O texto do LLM foi descartado pelas guardas "
                   f"({', '.join(r.numeros_rejeitados + r.avaliacoes_rejeitadas)}); exibido o texto por regras.")
    with st.expander("Dados, consulta e interpretação"):
        mostrar_resultado(r.resultado, chave)
        argumentos = {k: (v.model_dump(mode="json") if hasattr(v, "model_dump") else str(v))
                      for k, v in r.chamada.argumentos.items()}
        st.markdown(f"**Ferramenta:** `{r.ferramenta}` · **Texto:** {r.origem_texto} · "
                    + " · ".join(f"{k}: {v:.1f}s" for k, v in r.tempos.items()))
        st.json(argumentos, expanded=False)
        mostrar_rastro(r.resultado)


def seletor_filtros(chave: str, com_linha: bool = False, com_base: bool = True) -> dict[str, Any]:
    c1, c2, c3, c4 = st.columns([3, 2, 1.3, 2])
    inicio, fim = c1.select_slider("Período", options=MESES, value=(date(2023, 1, 1), date(2023, 12, 1)),
                                   format_func=mes, key=f"{chave}-periodo")
    filiais = c2.multiselect("Filiais", list(FILIAIS), format_func=FILIAIS.get, key=f"{chave}-filiais",
                             placeholder="Todas (consolidado)")
    saida: dict[str, Any] = {"filtros": Filtros(inicio=inicio, fim=fim, filiais=tuple(filiais) or None)}
    if com_base:
        saida["base"] = c3.radio("Comparar com", [Cenario.ORCADO, Cenario.PREVISTO], format_func=NOME_CENARIO.get,
                                 key=f"{chave}-base")
    if com_linha:
        saida["ordem_dre"] = c4.selectbox("Linha da DRE", list(POSICOES), index=list(POSICOES).index(13),
                                          format_func=POSICOES.get, key=f"{chave}-linha")
    return saida


# --- abas ---------------------------------------------------------------------

aba_chat, aba_dre, aba_evolucao, aba_contas = st.tabs(
    ["💬 Pergunte à DRE", "DRE comparativa", "Evolução e filiais", "Desvios por conta"])

with aba_chat:
    agente = obter_agente(fonte, interpretacao, redacao, VERSAO)
    historico: list[Resposta] = st.session_state.setdefault("historico", [])

    st.caption("Sugestões:")
    colunas = st.columns(3)
    pendente = None
    for i, sugestao in enumerate(SUGESTOES):
        if colunas[i % 3].button(sugestao, key=f"sug-{i}", width="stretch"):
            pendente = sugestao

    for i, r in enumerate(historico):
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(ap.escapar_markdown(r.pergunta))
        with st.chat_message("assistant", avatar=":material/query_stats:"):
            mostrar_resposta(r, f"h{i}")

    pergunta = st.chat_input("Pergunte sobre a DRE (ex.: lucro de 2022 contra o previsto em São Paulo)") or pendente
    if pergunta:
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(ap.escapar_markdown(pergunta))
        with st.chat_message("assistant", avatar=":material/query_stats:"):
            with st.spinner("Interpretando e consultando…"):
                resposta = agente.responder(pergunta)
            mostrar_resposta(resposta, f"h{len(historico)}")
        historico.append(resposta)

with aba_dre:
    f = seletor_filtros("dre")
    resultado = catalogo.comparar_cenarios(**f)
    mostrar_resultado(resultado, "dre")
    st.caption("Subtotais (Receita líquida, Margem, Resultado líquido) vêm da view, não são somados aqui. "
               "Avaliação pelo sinal da DRE: desvio positivo é favorável. Cumprimento só nas linhas de receita.")
    with st.expander("Consulta SQL"):
        mostrar_rastro(resultado)

with aba_evolucao:
    f = seletor_filtros("evo", com_linha=True)
    evolucao = catalogo.evolucao_mensal(f["filtros"], f["ordem_dre"])
    st.altair_chart(ap.grafico_evolucao(evolucao), width="stretch")
    ranking = catalogo.ranking_filiais(f["filtros"], f["ordem_dre"], f["base"])
    mostrar_resultado(ranking, "ranking")
    with st.expander("Valores mensais"):
        st.dataframe(ap.tabela_evolucao(evolucao), hide_index=True, width="stretch")

with aba_contas:
    f = seletor_filtros("contas")
    c1, c2, c3 = st.columns([2, 2, 1])
    linha = c1.selectbox("Linha da DRE", [None, *[p for p in POSICOES if p not in (3, 5, 13)]],
                         format_func=lambda p: "Todas as linhas" if p is None else POSICOES[p], key="contas-linha")
    sentido = c2.radio("Mostrar", ["desfavoraveis", "favoraveis", "todas"], horizontal=True, key="contas-sentido",
                       format_func={"desfavoraveis": "Desfavoráveis", "favoraveis": "Favoráveis",
                                    "todas": "Todas"}.get)
    limite = c3.number_input("Quantas", 1, 20, 10, key="contas-limite")
    contas = catalogo.maiores_desvios_conta(f["filtros"], f["base"], linha, sentido, int(limite))
    st.caption(f"{len(contas.contas)} de {contas.total_contas_comparadas} contas comparadas.")
    mostrar_resultado(contas, "contas")
