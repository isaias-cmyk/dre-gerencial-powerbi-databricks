"""Conversão dos resultados em tabelas e gráficos para a interface.

Funções puras (sem Streamlit) para poderem ser testadas. Valores monetários
são exibidos já formatados em pt-BR; os gráficos usam float só para desenho.
"""

from __future__ import annotations

from typing import Any

import altair as alt
import pandas as pd

from .formatacao import NOME_CENARIO, _titulo_linha, brl, mes, pct
from .resultados import (
    ResultadoCobertura,
    ResultadoComparacao,
    ResultadoDesviosConta,
    ResultadoDRE,
    ResultadoEvolucao,
    ResultadoRanking,
)

# Identidade visual (AGENTS.md): verde-escuro, dourado discreto e neutros.
VERDE = "#1B4D3E"
DOURADO = "#B8964F"
CINZA = "#8A8F98"
NEUTRO_CLARO = "#F5F3EE"
FAVORAVEL = "#2E7D5B"
DESFAVORAVEL = "#A63D40"
EM_LINHA = "#8A8F98"
CORES_CENARIO = {"Realizado": VERDE, "Orçado": DOURADO, "Previsto": CINZA}
CORES_AVALIACAO = {"Favorável": FAVORAVEL, "Desfavorável": DESFAVORAVEL, "Em linha": EM_LINHA}


def escapar_markdown(texto: str) -> str:
    """Streamlit interpreta `$...$` como LaTeX; "R$ 1,00 e R$ 2,00" quebraria."""
    return texto.replace("$", r"\$")


def _aval(item: Any) -> str:
    if getattr(item, "classificacao", None):
        return item.classificacao.value
    status = getattr(item, "status", None)
    return status.value if status is not None and status.value != "comparável" else "—"


# --- tabelas ------------------------------------------------------------------


def tabela_comparacao(r: ResultadoComparacao) -> pd.DataFrame:
    base = NOME_CENARIO[r.base]
    return pd.DataFrame([
        {
            "Linha da DRE": _titulo_linha(l.descricao_dre),
            "Realizado": brl(l.realizado),
            base: brl(l.base),
            "Desvio (R$)": brl(l.desvio_rs),
            "Desvio (%)": pct(l.desvio_pct),
            "Avaliação": _aval(l),
            "Cumprimento": pct(l.cumprimento_pct) if l.cumprimento_pct is not None else "",
        }
        for l in r.linhas
    ])


def tabela_dre(r: ResultadoDRE) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Linha da DRE": _titulo_linha(l.descricao_dre),
            "Realizado": brl(l.realizado),
            "Orçado": brl(l.orcado),
            "Previsto": brl(l.previsto),
            "Observação": "pendente de homologação" if l.pendente_homologacao else "",
        }
        for l in r.linhas
    ])


def tabela_evolucao(r: ResultadoEvolucao) -> pd.DataFrame:
    return pd.DataFrame([
        {"Competência": mes(p.competencia), "Realizado": brl(p.realizado),
         "Orçado": brl(p.orcado), "Previsto": brl(p.previsto)}
        for p in r.pontos
    ])


def tabela_ranking(r: ResultadoRanking) -> pd.DataFrame:
    base = NOME_CENARIO[r.base]
    return pd.DataFrame([
        {"Filial": f.filial, "Realizado": brl(f.realizado), base: brl(f.base),
         "Desvio (R$)": brl(f.desvio_rs), "Desvio (%)": pct(f.desvio_pct), "Avaliação": _aval(f)}
        for f in r.filiais
    ])


def tabela_contas(r: ResultadoDesviosConta) -> pd.DataFrame:
    base = NOME_CENARIO[r.base]
    return pd.DataFrame([
        {"Conta": c.conta, "Grupo": c.grupo, "Linha da DRE": _titulo_linha(c.descricao_dre),
         "Realizado": brl(c.realizado), base: brl(c.base), "Desvio (R$)": brl(c.desvio_rs),
         "Desvio (%)": pct(c.desvio_pct), "Avaliação": _aval(c)}
        for c in r.contas
    ])


def tabela_cobertura(r: ResultadoCobertura) -> pd.DataFrame:
    return pd.DataFrame([
        {"Cenário": NOME_CENARIO[p.cenario], "Início": mes(p.inicio), "Fim": mes(p.fim)}
        for p in r.periodos
    ])


# Despacho pelo nome da classe: respostas guardadas no histórico da sessão
# continuam exibíveis depois que o Streamlit recarrega os módulos.
_TABELAS = {
    "ResultadoComparacao": tabela_comparacao, "ResultadoDRE": tabela_dre,
    "ResultadoEvolucao": tabela_evolucao, "ResultadoRanking": tabela_ranking,
    "ResultadoDesviosConta": tabela_contas, "ResultadoCobertura": tabela_cobertura,
}


def tabela(resultado: Any) -> pd.DataFrame:
    return _TABELAS[type(resultado).__name__](resultado)


def colorir_avaliacao(df: pd.DataFrame):
    """Styler com a coluna Avaliação colorida (quando existir)."""
    def cor(valor: str) -> str:
        c = CORES_AVALIACAO.get(valor)
        return f"color: {c}; font-weight: 600" if c else ""
    estilo = df.style
    if "Avaliação" in df.columns:
        estilo = estilo.map(cor, subset=["Avaliação"])
    return estilo


# --- gráficos -----------------------------------------------------------------


def _eixo_brl() -> alt.Axis:
    # Separador de milhar pt-BR (o d3-format do Vega usa o padrão americano).
    return alt.Axis(labelExpr="replace(format(datum.value, ',.0f'), /,/g, '.')", title=None,
                    labelColor="#4A4F57", gridColor="#E6E2D8")


def grafico_evolucao(r: ResultadoEvolucao) -> alt.Chart:
    dados = pd.DataFrame([
        {"Competência": p.competencia.isoformat(), "Cenário": nome, "Valor": float(v), "Valor (R$)": brl(v)}
        for p in r.pontos
        for nome, v in (("Realizado", p.realizado), ("Orçado", p.orcado), ("Previsto", p.previsto))
        if v is not None
    ])
    return (
        alt.Chart(dados, title=_titulo_linha(r.posicao.descricao_dre))
        .mark_line(point=alt.OverlayMarkDef(size=28), strokeWidth=2)
        .encode(
            # utcyearmonth: datas sem fuso; com yearmonth o navegador em UTC-3 mostra o mês anterior.
            x=alt.X("utcyearmonth(Competência):T", title=None, axis=alt.Axis(format="%m/%Y", labelAngle=0)),
            y=alt.Y("Valor:Q", axis=_eixo_brl()),
            color=alt.Color("Cenário:N", scale=alt.Scale(domain=list(CORES_CENARIO), range=list(CORES_CENARIO.values())),
                            legend=alt.Legend(orient="top", title=None)),
            strokeDash=alt.condition(alt.datum.Cenário == "Realizado", alt.value([1, 0]), alt.value([5, 3])),
            tooltip=[alt.Tooltip("utcyearmonth(Competência):T", title="Competência", format="%m/%Y"),
                     "Cenário:N", "Valor (R$):N"],
        )
        .properties(height=320)
    )


def _barras_desvio(dados: pd.DataFrame, categoria: str, titulo: str) -> alt.Chart:
    return (
        alt.Chart(dados, title=titulo)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            y=alt.Y(f"{categoria}:N", sort=None, title=None, axis=alt.Axis(labelOverlap=False, labelLimit=260)),
            x=alt.X("Desvio:Q", axis=_eixo_brl()),
            color=alt.Color("Avaliação:N", scale=alt.Scale(domain=list(CORES_AVALIACAO), range=list(CORES_AVALIACAO.values())),
                            legend=alt.Legend(orient="top", title=None)),
            tooltip=[f"{categoria}:N", "Desvio (R$):N", "Avaliação:N"],
        )
        # A altura inclui título, legenda e eixo (autosize "fit" do Streamlit).
        .properties(height=120 + 44 * len(dados))
    )


def grafico_ranking(r: ResultadoRanking) -> alt.Chart | None:
    dados = pd.DataFrame([
        {"Filial": f.filial, "Desvio": float(f.desvio_rs), "Desvio (R$)": brl(f.desvio_rs), "Avaliação": _aval(f)}
        for f in r.filiais if f.desvio_rs is not None
    ])
    if dados.empty:
        return None
    titulo = f"Desvio por filial — {_titulo_linha(r.posicao.descricao_dre)} x {NOME_CENARIO[r.base]}"
    return _barras_desvio(dados, "Filial", titulo)


def grafico_contas(r: ResultadoDesviosConta) -> alt.Chart | None:
    dados = pd.DataFrame([
        {"Conta": c.conta, "Desvio": float(c.desvio_rs), "Desvio (R$)": brl(c.desvio_rs), "Avaliação": _aval(c)}
        for c in r.contas if c.desvio_rs is not None
    ])
    if dados.empty:
        return None
    return _barras_desvio(dados, "Conta", f"Desvio por conta x {NOME_CENARIO[r.base]}")


_GRAFICOS = {"ResultadoEvolucao": grafico_evolucao, "ResultadoRanking": grafico_ranking,
             "ResultadoDesviosConta": grafico_contas}


def grafico(resultado: Any) -> alt.Chart | None:
    funcao = _GRAFICOS.get(type(resultado).__name__)
    return funcao(resultado) if funcao else None
