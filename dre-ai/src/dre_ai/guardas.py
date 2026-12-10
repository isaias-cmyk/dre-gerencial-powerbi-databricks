"""Guardas do agente.

1. Guarda numérica: todo número no texto do modelo precisa existir no resumo
   dos dados (aceitando arredondamento e escala mil/milhão). Se algum número
   não tiver origem, o texto é descartado e vale a resposta determinística.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

# Número em formato brasileiro, com sinal opcional antes do número ou de "R$":
# 1.234.567,89 | -R$ 1.234,56 | 1234,5 | -12,3%
_NUMERO = re.compile(
    r"(?<![\w.,])(?P<sinal>-\s?(?:R\$\s?)?)?(?:R\$\s?)?"
    r"(?P<num>\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)(?![\d])"
)
_ESCALAS = (Decimal(1), Decimal(1_000), Decimal(1_000_000))
_AVALIACOES = {
    "Desfavorável": re.compile(r"\bdesfavoravel\b"),
    "Favorável": re.compile(r"\bfavoravel\b"),
    "Em linha": re.compile(r"\bem linha\b"),
}


def extrair_numeros(texto: str) -> list[tuple[Decimal, int, bool]]:
    """Números do texto: (valor absoluto, casas decimais exibidas, negativo)."""
    numeros = []
    for m in _NUMERO.finditer(texto):
        normal = m.group("num").replace(".", "").replace(",", ".")
        try:
            valor = Decimal(normal)
        except InvalidOperation:
            continue
        casas = len(normal.split(".")[1]) if "." in normal else 0
        numeros.append((valor, casas, bool(m.group("sinal"))))
    return numeros


def numeros_permitidos(resumo: dict[str, Any], pergunta: str = "") -> set[tuple[Decimal, bool]]:
    texto = json.dumps(resumo, ensure_ascii=False) + " " + pergunta
    return {(v, neg) for v, _, neg in extrair_numeros(texto)}


def _confere(valor: Decimal, casas: int, negativo: bool,
             permitidos: set[tuple[Decimal, bool]]) -> bool:
    """Aceita o valor se algum dado, na mesma escala, difere menos de 1 unidade
    da última casa exibida (cobre arredondamento e truncamento). Número escrito
    com sinal negativo só confere com dado negativo; sem sinal, com qualquer um
    (o texto pode dizer "queda de R$ 10")."""
    unidade = Decimal(1).scaleb(-casas)
    for permitido, permitido_neg in permitidos:
        if negativo and not permitido_neg:
            continue
        for escala in _ESCALAS:
            if abs(permitido / escala - valor) < unidade:
                return True
    return False


def numeros_sem_origem(texto: str, resumo: dict[str, Any], pergunta: str = "") -> list[str]:
    """Lista os números do texto que não podem ser explicados pelos dados."""
    permitidos = numeros_permitidos(resumo, pergunta)
    sem_origem = []
    for valor, casas, negativo in extrair_numeros(texto):
        if casas == 0 and valor <= 13 and not negativo:  # contagens, posições, meses
            continue
        if not _confere(valor, casas, negativo, permitidos):
            sem_origem.append(("-" if negativo else "") + str(valor))
    return sem_origem


def avaliacoes_sem_origem(texto: str, resumo: dict[str, Any]) -> list[str]:
    """Avaliações citadas no texto que não aparecem em nenhum dado do resumo."""
    from .intencao import normalizar

    dados = normalizar(json.dumps(resumo, ensure_ascii=False))
    texto_n = normalizar(texto)
    return [
        nome for nome, padrao in _AVALIACOES.items()
        if padrao.search(texto_n) and not padrao.search(dados)
    ]
