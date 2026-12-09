"""Respostas em português montadas por regras a partir dos resultados.

Modo padrão de redação do agente. Na avaliação de 09/12/2026, o Qwen3 8B
redigindo livremente inverteu sinais de percentuais, inventou avaliações e
atribuiu valores ao mês errado em ~10 de 27 respostas. Aqui cada frase é
preenchida com os valores exatos do resultado.
"""

from __future__ import annotations

from typing import Any

from .formatacao import NOME_CENARIO, _titulo_linha, brl, mes, pct
from .regras import StatusComparabilidade
from .resultados import (
    ResultadoCobertura,
    ResultadoComparacao,
    ResultadoDesviosConta,
    ResultadoDRE,
    ResultadoEvolucao,
    ResultadoRanking,
)
from .schemas import PERIODOS, Cenario

FIM_REALIZADO = PERIODOS[Cenario.REALIZADO][1]
LINHAS_DESTAQUE = (3, 5, 13)


def _onde(resultado: Any, nomes: dict[str, str] | None = None) -> str:
    f = resultado.filtros
    if f.filiais:
        rotulos = [nomes.get(c, c) if nomes else c for c in f.filiais]
        filiais = ", ".join(rotulos)
    else:
        filiais = "consolidado das filiais"
    periodo = mes(f.inicio) if f.inicio == f.fim else f"{mes(f.inicio)} a {mes(f.fim)}"
    return f"{filiais}, {periodo}"


def _nota_periodo(resultado: Any) -> str:
    p = resultado.periodo
    f = resultado.filtros
    if p.status is StatusComparabilidade.SEM_REALIZADO:
        return (f"Não há realizado no recorte (o realizado vai até {mes(FIM_REALIZADO)}), "
                "por isso não há comparação.")
    if (p.inicio, p.fim) != (f.inicio, f.fim):
        return (f"Comparação feita no período comparável {mes(p.inicio)} a {mes(p.fim)}, "
                f"pois o realizado vai até {mes(FIM_REALIZADO)}.")
    return ""


def _avaliacao(item: Any) -> str:
    return item.classificacao.value.lower() if item.classificacao else "sem avaliação"


def _frase_comparada(linha: Any, base: str) -> str:
    if linha.status is StatusComparabilidade.PENDENTE_HOMOLOGACAO:
        return f"{_titulo_linha(linha.descricao_dre)}: pendente de homologação contábil, sem cálculo."
    if linha.realizado is None:
        return f"{_titulo_linha(linha.descricao_dre)}: sem realizado no período."
    frase = (f"{_titulo_linha(linha.descricao_dre)}: Realizado {brl(linha.realizado)} contra "
             f"{base} {brl(linha.base)}, desvio de {brl(linha.desvio_rs)} "
             f"({pct(linha.desvio_pct)}), {_avaliacao(linha)}.")
    if linha.cumprimento_pct is not None:
        frase += f" Cumprimento do orçamento: {pct(linha.cumprimento_pct)}."
    return frase


def _comparacao(r: ResultadoComparacao, foco: int | None, nomes: dict[str, str]) -> str:
    base = NOME_CENARIO[r.base]
    alvo = [l for l in r.linhas if l.ordem_dre == foco] or [
        l for l in r.linhas if l.ordem_dre in LINHAS_DESTAQUE
    ]
    partes = [f"Realizado x {base} ({_onde(r, nomes)})."]
    nota = _nota_periodo(r)
    if r.periodo.status is StatusComparabilidade.SEM_REALIZADO:
        return f"{partes[0]} {nota}"
    partes += [_frase_comparada(l, base) for l in alvo]
    if nota:
        partes.append(nota)
    if foco is None:
        partes.append("As demais linhas da DRE estão na tabela.")
    return " ".join(partes)


def _dre(r: ResultadoDRE, foco: int | None, nomes: dict[str, str]) -> str:
    alvo = [l for l in r.linhas if l.ordem_dre == foco] or [
        l for l in r.linhas if l.ordem_dre in (1,) + LINHAS_DESTAQUE
    ]
    partes = [f"DRE ({_onde(r, nomes)}), valores de cada cenário sem comparação."]
    for l in alvo:
        partes.append(f"{_titulo_linha(l.descricao_dre)}: Realizado {brl(l.realizado)}, "
                      f"Orçado {brl(l.orcado)}, Previsto {brl(l.previsto)}.")
    if r.aviso:
        partes.append(r.aviso)
    if foco is None:
        partes.append("EBITDA e EBIT estão pendentes de homologação; as demais linhas estão na tabela.")
    return " ".join(partes)


def _evolucao(r: ResultadoEvolucao, nomes: dict[str, str]) -> str:
    linha = _titulo_linha(r.posicao.descricao_dre)
    com_real = [p for p in r.pontos if p.realizado is not None]
    if not com_real:
        return f"{linha} ({_onde(r, nomes)}): não há realizado no período; o gráfico mostra Orçado e Previsto."
    maior = max(com_real, key=lambda p: p.realizado)
    menor = min(com_real, key=lambda p: p.realizado)
    primeiro, ultimo = com_real[0], com_real[-1]
    partes = [
        f"{linha} ({_onde(r, nomes)}): {len(com_real)} meses com realizado.",
        f"Começou em {brl(primeiro.realizado)} ({mes(primeiro.competencia)}) e terminou em "
        f"{brl(ultimo.realizado)} ({mes(ultimo.competencia)}).",
        f"Maior valor: {brl(maior.realizado)} em {mes(maior.competencia)}; menor: "
        f"{brl(menor.realizado)} em {mes(menor.competencia)}.",
    ]
    if len(com_real) < len(r.pontos):
        partes.append(f"Após {mes(ultimo.competencia)} só há Orçado e Previsto.")
    return " ".join(partes)


def _ranking(r: ResultadoRanking) -> str:
    base = NOME_CENARIO[r.base]
    linha = _titulo_linha(r.posicao.descricao_dre)
    com = [f for f in r.filiais if f.desvio_rs is not None]
    cabeca = f"{linha}, Realizado x {base} por filial ({_onde(r)})."
    if not com:
        return f"{cabeca} {_nota_periodo(r)}"
    pior, melhor = com[0], com[-1]
    partes = [cabeca]
    partes.append(f"Pior desempenho: {pior.filial}, desvio de {brl(pior.desvio_rs)} "
                  f"({pct(pior.desvio_pct)}), {_avaliacao(pior)}.")
    if melhor is not pior:
        partes.append(f"Melhor desempenho: {melhor.filial}, desvio de {brl(melhor.desvio_rs)} "
                      f"({pct(melhor.desvio_pct)}), {_avaliacao(melhor)}.")
    for f in com[1:-1]:
        partes.append(f"{f.filial}: desvio de {brl(f.desvio_rs)} ({pct(f.desvio_pct)}), {_avaliacao(f)}.")
    nota = _nota_periodo(r)
    if nota:
        partes.append(nota)
    return " ".join(partes)


def _contas(r: ResultadoDesviosConta, nomes: dict[str, str]) -> str:
    base = NOME_CENARIO[r.base]
    tipo = {"desfavoraveis": "desfavoráveis", "favoraveis": "favoráveis", "todas": ""}[r.sentido]
    alvo = f" da linha {_titulo_linha(r.contas[0].descricao_dre)}" if r.ordem_dre and r.contas else ""
    cabeca = f"Contas com maiores desvios {tipo}{alvo}, Realizado x {base} ({_onde(r, nomes)})."
    if r.periodo.status is StatusComparabilidade.SEM_REALIZADO:
        return f"{cabeca} {_nota_periodo(r)}"
    if not r.contas:
        return f"{cabeca} Nenhuma conta com desvio {tipo} acima de R$ 0,01."
    itens = [
        f"{i}) {c.conta}{'' if c.grupo == c.conta else f' ({c.grupo})'}: {brl(c.desvio_rs)} ({pct(c.desvio_pct)})"
        for i, c in enumerate(r.contas, 1)
    ]
    texto = f"{cabeca} " + "; ".join(itens) + "."
    nota = _nota_periodo(r)
    return f"{texto} {nota}".strip()


def _cobertura(r: ResultadoCobertura) -> str:
    periodos = {p.cenario: p for p in r.periodos}
    real = periodos.get(Cenario.REALIZADO)
    orc = periodos.get(Cenario.ORCADO)
    prev = periodos.get(Cenario.PREVISTO)
    pendentes = [_titulo_linha(p.descricao_dre) for p in r.posicoes if p.pendente_homologacao]
    return (
        f"Realizado de {mes(real.inicio)} a {mes(real.fim)}; Orçado de {mes(orc.inicio)} a "
        f"{mes(orc.fim)}; Previsto de {mes(prev.inicio)} a {mes(prev.fim)}. "
        f"Filiais: {', '.join(f.filial for f in r.filiais)}. "
        f"A DRE tem {len(r.posicoes)} linhas; {' e '.join(pendentes)} estão pendentes de homologação."
    )


def narrar(resultado: Any, foco_ordem: int | None = None, nomes_filiais: dict[str, str] | None = None) -> str:
    nomes = nomes_filiais or {}
    if isinstance(resultado, ResultadoComparacao):
        return _comparacao(resultado, foco_ordem, nomes)
    if isinstance(resultado, ResultadoDRE):
        return _dre(resultado, foco_ordem, nomes)
    if isinstance(resultado, ResultadoEvolucao):
        return _evolucao(resultado, nomes)
    if isinstance(resultado, ResultadoRanking):
        return _ranking(resultado)
    if isinstance(resultado, ResultadoDesviosConta):
        return _contas(resultado, nomes)
    if isinstance(resultado, ResultadoCobertura):
        return _cobertura(resultado)
    raise TypeError(f"resultado não suportado: {type(resultado).__name__}")
