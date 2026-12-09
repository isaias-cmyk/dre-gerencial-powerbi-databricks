"""Compara os interpretadores (LLM e regras) nas paráfrases inéditas, com o snapshot.

Uso:  python avaliacao/avaliar_ineditos.py [modelo|regras]
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from avaliar import _conferir  # noqa: E402
from casos import CASOS_INEDITOS  # noqa: E402

from dre_ai.agente import AgenteDRE  # noqa: E402
from dre_ai.ferramentas import CatalogoDRE  # noqa: E402
from dre_ai.snapshot import LeitorSnapshot  # noqa: E402

if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "modelo"
    agente = AgenteDRE(CatalogoDRE(LeitorSnapshot()), interpretacao=modo)
    acertos = 0
    for caso in CASOS_INEDITOS:
        t = time.perf_counter()
        r = agente.responder(caso["pergunta"])
        erros = _conferir(caso, r)
        acertos += not erros
        print(f"{'OK ' if not erros else 'ERR'} {time.perf_counter() - t:5.1f}s {caso['pergunta']} -> "
              f"{r.ferramenta or r.origem_texto} {erros or ''}", flush=True)
    print(f"Interpretação {modo}, paráfrases inéditas: {acertos}/{len(CASOS_INEDITOS)}")
