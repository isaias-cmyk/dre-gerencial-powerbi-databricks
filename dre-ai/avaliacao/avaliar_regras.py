"""Avalia o interpretador por regras (sem LLM) nas mesmas 33 perguntas, com o snapshot.

Uso:  python avaliacao/avaliar_regras.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from avaliar import _conferir  # noqa: E402
from casos import CASOS  # noqa: E402

from dre_ai.agente import AgenteDRE  # noqa: E402
from dre_ai.ferramentas import CatalogoDRE  # noqa: E402
from dre_ai.snapshot import LeitorSnapshot  # noqa: E402

if __name__ == "__main__":
    agente = AgenteDRE(CatalogoDRE(LeitorSnapshot()), interpretacao="regras")
    acertos = 0
    for n, caso in enumerate(CASOS, 1):
        r = agente.responder(caso["pergunta"])
        erros = _conferir(caso, r)
        acertos += not erros
        if erros:
            print(f"#{n} {caso['pergunta']}: {erros}")
    print(f"Roteamento por regras: {acertos}/{len(CASOS)}")
