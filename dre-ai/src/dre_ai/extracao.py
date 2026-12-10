"""Extração determinística de período, filial e linha da DRE a partir do texto.

Um modelo de 8B em CPU erra campos numéricos (ex.: põe o ano em `limite`).
Período e filial citados explicitamente na pergunta são extraídos aqui, por
regras, e prevalecem sobre a interpretação do modelo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from .intencao import normalizar
from .schemas import PERIODO_TOTAL

_MESES = {
    "janeiro": 1, "jan": 1, "fevereiro": 2, "fev": 2, "marco": 3, "mar": 3,
    "abril": 4, "abr": 4, "maio": 5, "mai": 5, "junho": 6, "jun": 6,
    "julho": 7, "jul": 7, "agosto": 8, "ago": 8, "setembro": 9, "set": 9,
    "outubro": 10, "out": 10, "novembro": 11, "nov": 11, "dezembro": 12, "dez": 12,
}
_ORDINAIS = {"primeiro": 1, "1o": 1, "1": 1, "segundo": 2, "2o": 2, "2": 2,
             "terceiro": 3, "3o": 3, "3": 3, "quarto": 4, "4o": 4, "4": 4}

_NOME_MES = "|".join(sorted(_MESES, key=len, reverse=True))
_ANO = r"(20\d{2})"

_PADROES = [
    # de março a junho de 2022 | jan a mai/2023
    ("faixa_meses", re.compile(rf"\b({_NOME_MES})\.?\s*(?:a|ate|e)\s*({_NOME_MES})\.?\s*(?:de|/|-)?\s*{_ANO}")),
    # 1o trimestre de 2022 | primeiro trimestre 2022 | T1 2022 | Q1/2022
    ("trimestre", re.compile(rf"\b(primeiro|segundo|terceiro|quarto|[1-4]o?)\s*trimestre\s*(?:de|do|/)?\s*{_ANO}")),
    ("trimestre", re.compile(rf"\b[tq]([1-4])\s*(?:de|/|-)?\s*{_ANO}")),
    ("semestre", re.compile(rf"\b(primeiro|segundo|[12]o?)\s*semestre\s*(?:de|do|/)?\s*{_ANO}")),
    # março de 2023 | mar/2023 | marco 2023
    ("mes_nome", re.compile(rf"\b({_NOME_MES})\.?\s*(?:de|/|-)?\s*{_ANO}")),
    # 03/2023 | 2023-03
    ("mes_num", re.compile(rf"\b(0?[1-9]|1[0-2])/{_ANO}\b")),
    ("ano_mes", re.compile(rf"\b{_ANO}-(0[1-9]|1[0-2])\b")),
    ("ano", re.compile(rf"\b{_ANO}\b")),
]


@dataclass(frozen=True)
class Trecho:
    inicio: date
    fim: date
    posicao: int


def _trechos(texto: str) -> list[Trecho]:
    ocupado: list[tuple[int, int]] = []
    trechos: list[Trecho] = []
    for tipo, padrao in _PADROES:
        for m in padrao.finditer(texto):
            if any(a < m.end() and m.start() < b for a, b in ocupado):
                continue
            g = m.groups()
            if tipo == "faixa_meses":
                ano = int(g[2])
                ini, fim = date(ano, _MESES[g[0]], 1), date(ano, _MESES[g[1]], 1)
            elif tipo == "trimestre":
                q = _ORDINAIS.get(g[0]) or int(g[0][0])
                ano = int(g[1])
                ini, fim = date(ano, 3 * q - 2, 1), date(ano, 3 * q, 1)
            elif tipo == "semestre":
                s = _ORDINAIS.get(g[0]) or int(g[0][0])
                ano = int(g[1])
                ini, fim = date(ano, 6 * s - 5, 1), date(ano, 6 * s, 1)
            elif tipo == "mes_nome":
                ini = fim = date(int(g[1]), _MESES[g[0]], 1)
            elif tipo == "mes_num":
                ini = fim = date(int(g[1]), int(g[0]), 1)
            elif tipo == "ano_mes":
                ini = fim = date(int(g[0]), int(g[1]), 1)
            else:
                ano = int(g[0])
                ini, fim = date(ano, 1, 1), date(ano, 12, 1)
            ocupado.append((m.start(), m.end()))
            trechos.append(Trecho(ini, fim, m.start()))
    return sorted(trechos, key=lambda t: t.posicao)


def extrair_periodo(pergunta: str) -> tuple[date, date] | None:
    """Período citado: um trecho vale por si; dois ou mais formam um intervalo."""
    trechos = _trechos(normalizar(pergunta))
    if not trechos:
        return None
    inicio, fim = min(t.inicio for t in trechos), max(t.fim for t in trechos)
    texto = normalizar(pergunta)
    if len(trechos) == 1 and re.search(r"\b(desde|a partir de)\b", texto):
        fim = PERIODO_TOTAL[1]
    elif len(trechos) == 1 and re.search(r"\b(ate|antes de)\b", texto):
        inicio = PERIODO_TOTAL[0]
    return inicio, fim


def extrair_filiais(pergunta: str, apelidos: dict[str, str]) -> tuple[str, ...] | None:
    """Códigos de filial citados por nome ou apelido (palavra inteira)."""
    texto = f" {normalizar(pergunta)} "
    encontrados = []
    for apelido in sorted(apelidos, key=len, reverse=True):
        if len(apelido) < 2 or apelido.isdigit():
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(apelido)}(?![a-z0-9])", texto):
            cod = apelidos[apelido]
            if cod not in encontrados:
                encontrados.append(cod)
            texto = texto.replace(apelido, " ")
    return tuple(sorted(encontrados)) or None


_POSICOES = [
    (13, r"lucro|resultado liquido|resultado do exercicio|resultado final"),
    (3, r"receita (operacional )?liquida"),
    (1, r"receita (operacional )?bruta|faturamento"),
    (2, r"deduc"),
    (5, r"margem"),
    (8, r"\bebitda\b|\blajida?\b"),
    (11, r"\bebit\b|\blajir\b"),
    (4, r"custo"),
    (6, r"despesas? operac|despesas? administ|despesas? comerc|despesas?(?! financ)"),
    (7, r"resultado financeiro|despesas? financ|juros"),
    (9, r"deprecia|amortiza"),
    (10, r"outras receitas"),
    (12, r"imposto de renda|\bir\b|csll|provisao"),
]


def extrair_posicao(pergunta: str) -> int | None:
    """Primeira linha da DRE citada por palavra-chave (usada só se o modelo omitir)."""
    texto = normalizar(pergunta)
    achados = []
    for ordem, padrao in _POSICOES:
        m = re.search(padrao, texto)
        if m:
            achados.append((m.start(), -len(m.group(0)), ordem))
    return min(achados)[2] if achados else None


def extrair_base(pergunta: str) -> str | None:
    """Cenário de comparação citado: previsto/previsão ou orçado/orçamento/meta."""
    texto = normalizar(pergunta)
    if re.search(r"\bprevist|\bprevisao|\bforecast", texto):
        return "previsto"
    if re.search(r"\borcad|\borcament|\bmeta\b|\bbudget", texto):
        return "orcado"
    return None
