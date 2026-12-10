"""Formatação pt-BR e resumo determinístico dos resultados.

O resumo é a única visão dos dados entregue ao modelo de linguagem (modo de
redação "modelo"): valores já formatados, para o modelo apenas copiá-los, e
base das guardas de número e avaliação.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from .resultados import (
    ResultadoCobertura,
    ResultadoComparacao,
    ResultadoDesviosConta,
    ResultadoDRE,
    ResultadoEvolucao,
    ResultadoRanking,
)
from .schemas import Cenario

NOME_CENARIO = {Cenario.REALIZADO: "Realizado", Cenario.ORCADO: "Orçado", Cenario.PREVISTO: "Previsto"}
SEM_VALOR = "sem valor"


def _agrupar(inteiro: str) -> str:
    partes = []
    while len(inteiro) > 3:
        partes.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    partes.insert(0, inteiro)
    return ".".join(partes)


def numero(valor: Decimal, casas: int = 2) -> str:
    q = Decimal(1).scaleb(-casas)
    v = valor.quantize(q, rounding=ROUND_HALF_UP)
    sinal = "-" if v < 0 else ""
    inteiro, _, frac = f"{abs(v):f}".partition(".")
    return f"{sinal}{_agrupar(inteiro)}" + (f",{frac}" if casas else "")


def brl(valor: Decimal | None) -> str:
    if valor is None:
        return SEM_VALOR
    return f"R$ {numero(valor)}" if valor >= 0 else f"-R$ {numero(-valor)}"


def pct(valor: Decimal | None) -> str:
    return SEM_VALOR if valor is None else f"{numero(valor * 100, 2)}%"


def mes(valor: date | None) -> str:
    return SEM_VALOR if valor is None else f"{valor:%m/%Y}"


def _titulo_linha(descricao: str) -> str:
    titulo = descricao.strip().lstrip("=(-) ").strip()
    return titulo if titulo in ("EBITDA", "EBIT") else titulo.capitalize()


# --- resumos ------------------------------------------------------------------


def _filtro(resultado: Any) -> dict[str, str]:
    f = resultado.filtros
    return {
        "recorte": f"{mes(f.inicio)} a {mes(f.fim)}",
        "filiais": ", ".join(f.filiais) if f.filiais else "todas (consolidado)",
    }


def _periodo(p) -> str:
    if p.inicio is None:
        return f"não há período comparável ({p.status.value})"
    return f"{mes(p.inicio)} a {mes(p.fim)} ({p.pares} pares filial-mês)"


def resumir(resultado: Any, foco_ordem: int | None = None) -> dict[str, Any]:
    """Visão compacta e formatada do resultado (entrada do narrador).

    Com `foco_ordem`, DRE e comparação trazem só a linha pedida, o que reduz o
    texto enviado ao modelo local (prefill em CPU é o maior custo de tempo).
    """
    if foco_ordem is not None and isinstance(resultado, (ResultadoComparacao, ResultadoDRE)):
        linhas = tuple(l for l in resultado.linhas if l.ordem_dre == foco_ordem)
        if linhas:
            resultado = resultado.model_copy(update={"linhas": linhas})
    if isinstance(resultado, ResultadoComparacao):
        return {
            "tipo": f"Realizado x {NOME_CENARIO[resultado.base]}",
            **_filtro(resultado),
            "periodo_comparavel": _periodo(resultado.periodo),
            "linhas": [
                {
                    "linha": _titulo_linha(l.descricao_dre),
                    "realizado": brl(l.realizado),
                    NOME_CENARIO[resultado.base].lower(): brl(l.base),
                    "desvio": brl(l.desvio_rs),
                    "desvio_pct": pct(l.desvio_pct),
                    "avaliacao": l.classificacao.value if l.classificacao else l.status.value,
                    **({"cumprimento": pct(l.cumprimento_pct)} if l.cumprimento_pct is not None else {}),
                }
                for l in resultado.linhas
            ],
        }
    if isinstance(resultado, ResultadoDRE):
        return {
            "tipo": "DRE do período (sem comparação)",
            **_filtro(resultado),
            "aviso": resultado.aviso,
            "linhas": [
                {
                    "linha": _titulo_linha(l.descricao_dre),
                    "realizado": brl(l.realizado),
                    "orcado": brl(l.orcado),
                    "previsto": brl(l.previsto),
                    **({"calculo": "padrão CVM"} if l.calculada_cvm else {}),
                }
                for l in resultado.linhas
            ],
        }
    if isinstance(resultado, ResultadoEvolucao):
        com_real = [p for p in resultado.pontos if p.realizado is not None]
        resumo: dict[str, Any] = {
            "tipo": "Evolução mensal",
            "linha": _titulo_linha(resultado.posicao.descricao_dre),
            **_filtro(resultado),
            "meses": len(resultado.pontos),
            "meses_com_realizado": len(com_real),
        }
        if com_real:
            maior = max(com_real, key=lambda p: p.realizado)
            menor = min(com_real, key=lambda p: p.realizado)
            resumo |= {
                "primeiro_mes_realizado": f"{mes(com_real[0].competencia)}: {brl(com_real[0].realizado)}",
                "ultimo_mes_realizado": f"{mes(com_real[-1].competencia)}: {brl(com_real[-1].realizado)}",
                "maior_realizado": f"{mes(maior.competencia)}: {brl(maior.realizado)}",
                "menor_realizado": f"{mes(menor.competencia)}: {brl(menor.realizado)}",
            }
        return resumo
    if isinstance(resultado, ResultadoRanking):
        return {
            "tipo": f"Ranking de filiais, Realizado x {NOME_CENARIO[resultado.base]}",
            "linha": _titulo_linha(resultado.posicao.descricao_dre),
            **_filtro(resultado),
            "periodo_comparavel": _periodo(resultado.periodo),
            "filiais_do_mais_desfavoravel_ao_mais_favoravel": [
                {
                    "filial": f.filial,
                    "realizado": brl(f.realizado),
                    NOME_CENARIO[resultado.base].lower(): brl(f.base),
                    "desvio": brl(f.desvio_rs),
                    "desvio_pct": pct(f.desvio_pct),
                    "avaliacao": f.classificacao.value if f.classificacao else SEM_VALOR,
                }
                for f in resultado.filiais
            ],
        }
    if isinstance(resultado, ResultadoDesviosConta):
        return {
            "tipo": f"Contas com maiores desvios {resultado.sentido}, Realizado x {NOME_CENARIO[resultado.base]}",
            **_filtro(resultado),
            "periodo_comparavel": _periodo(resultado.periodo),
            "contas": [
                {
                    "conta": c.conta,
                    "grupo": c.grupo,
                    "linha_dre": _titulo_linha(c.descricao_dre),
                    "desvio": brl(c.desvio_rs),
                    "desvio_pct": pct(c.desvio_pct),
                    "avaliacao": c.classificacao.value if c.classificacao else SEM_VALOR,
                }
                for c in resultado.contas
            ],
        }
    if isinstance(resultado, ResultadoCobertura):
        return {
            "tipo": "Cobertura dos dados",
            "periodos": {NOME_CENARIO[p.cenario]: f"{mes(p.inicio)} a {mes(p.fim)}" for p in resultado.periodos},
            "filiais": [f.filial for f in resultado.filiais],
            "linhas_dre": [_titulo_linha(p.descricao_dre) for p in resultado.posicoes],
            "calculadas_padrao_cvm": [
                _titulo_linha(p.descricao_dre) for p in resultado.posicoes if p.calculada_cvm
            ],
        }
    raise TypeError(f"resultado não suportado: {type(resultado).__name__}")
