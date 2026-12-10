"""Interpretador por palavras-chave, alternativa ao LLM.

Usado no modo demonstração quando o Ollama não está disponível (por exemplo,
na nuvem gratuita do Streamlit). Escolhe só a ferramenta, o sentido e o
limite; período, filial, linha e cenário vêm da mesma extração por regras que
o `Resolvedor` já aplica ao interpretador por LLM. É menos flexível com
paráfrases que o modelo e está avaliado nas mesmas 33 perguntas.
"""

from __future__ import annotations

import re
from typing import Any

from .extracao import extrair_posicao
from .intencao import Intencao, normalizar

_COBERTURA = re.compile(r"\bate quando\b|\bdisponive|\bcobertura\b|\bquais filiais\b|\bque linhas\b")
_CONTAS = re.compile(r"\b(quais|que)\s+(as\s+|os\s+)?(\d+\s+)?(contas|despesas|custos|gastos|itens)\b|\bcontas?\b")
_RANKING = re.compile(r"\branking\b|\bqual filial\b|\bque filial\b|\bfiliais\b|\bpor filial\b")
_EVOLUCAO = re.compile(r"\bevolu|\btendencia|\bmes a mes\b|\bmensal|\bgrafico\b|\bao longo\b|\bhistorico\b")
_DRE = re.compile(r"\bdre\b|\bquanto foi\b|\bvalores?\b|\bqual (foi )?(a|o)\b")
_COMPARAR = re.compile(r"\bcontra\b|\bversus\b|\bvs\b|\bx\b|\bfrente\b|\bdesvio|\bbateu\b|\batingiu\b|\bmeta\b"
                       r"|\bacima\b|\babaixo\b|\bcompar|\bficou\b|\bforam\b")
_FAVORAVEL = re.compile(r"\bfavorave(l|is)\b|\bmelhor|\bajudaram\b")
_LIMITE = re.compile(r"\b(\d{1,2})\s+(contas|despesas|custos|itens|maiores)\b")
_DADOS_DRE = re.compile(r"\blucro|\breceita|\bcusto|\bdespesa|\bmargem|\bresultado|\bdeduc|\bfaturamento|\bimposto|\bebit(da)?\b|\blajid?a?\b|\blajir\b"
                        r"|\brealizado|\borcad|\bprevist|\bdre\b|\bfilia|\bcontas?\b")


def interpretar_por_regras(pergunta: str) -> Intencao:
    texto = normalizar(pergunta)
    if _COBERTURA.search(texto):
        return Intencao(ferramenta="cobertura_dados")
    if not _DADOS_DRE.search(texto):
        return Intencao(ferramenta="fora_do_escopo")
    ordem = extrair_posicao(pergunta)
    if _CONTAS.search(texto):
        limite = _LIMITE.search(texto)
        return Intencao(
            ferramenta="maiores_desvios_conta", ordem_dre=ordem,
            sentido="favoraveis" if _FAVORAVEL.search(texto) else "desfavoraveis",
            limite=int(limite.group(1)) if limite else None,
        )
    if _RANKING.search(texto):
        return Intencao(ferramenta="ranking_filiais", ordem_dre=ordem)
    if _EVOLUCAO.search(texto):
        return Intencao(ferramenta="evolucao_mensal", ordem_dre=ordem)
    if _COMPARAR.search(texto) and not re.search(r"\bquanto foi orcad|\bmostre a dre\b", texto):
        return Intencao(ferramenta="comparar_cenarios", ordem_dre=ordem)
    return Intencao(ferramenta="dre_periodo", ordem_dre=ordem)


class InterpretadorRegras:
    """Mesma interface do interpretador LangChain (`invoke(mensagens)`)."""

    def invoke(self, mensagens: list[Any]) -> Intencao:
        return interpretar_por_regras(str(mensagens[-1].content))
