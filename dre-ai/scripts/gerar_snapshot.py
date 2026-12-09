"""Gera o snapshot do modo demonstração a partir do Databricks.

Uso:  python scripts/gerar_snapshot.py
Exige SQL Warehouse ligado e o perfil do .env autenticado.
"""

import json

from dre_ai.db import LeitorDatabricks
from dre_ai.snapshot import PASTA_PADRAO, gerar_snapshot

if __name__ == "__main__":
    with LeitorDatabricks() as leitor:
        manifesto = gerar_snapshot(leitor)
    resumo = {k: manifesto[k] for k in ("gerado_em", "linhas", "controle_linha_13")}
    print(f"Snapshot gravado em {PASTA_PADRAO}")
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
