"""Snapshot local das consultas fixas, para o modo demonstração.

`gerar_snapshot` executa as MESMAS consultas do `repositorio` no Databricks,
sobre o período inteiro, e grava o resultado em Parquet. `LeitorSnapshot`
responde a essas consultas aplicando só os filtros de período e filial, sem
reimplementar SQL. Um teste de integração confere que as ferramentas dão o
mesmo resultado com o snapshot e com o Databricks.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from . import repositorio
from .config import RAIZ, Configuracao
from .db import LeitorDatabricks, validar_somente_leitura
from .schemas import LINHA_RESULTADO_LIQUIDO, Cenario, Filtros

PASTA_PADRAO = RAIZ / "dados" / "snapshot"
ARQUIVOS = {"linhas_dre": "linhas_dre.parquet", "contas": "contas.parquet", "filiais": "filiais.parquet"}


def _sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def gerar_snapshot(leitor: LeitorDatabricks, pasta: Path = PASTA_PADRAO) -> dict[str, Any]:
    pasta.mkdir(parents=True, exist_ok=True)
    filtros = Filtros()
    linhas, rastro_dre = repositorio.carregar_linhas_dre(leitor, filtros)
    contas, rastro_contas = repositorio.carregar_contas(leitor, filtros)
    filiais, sql_filiais = repositorio.carregar_filiais(leitor)
    tabelas = {
        "linhas_dre": [l.model_dump() for l in linhas],
        "contas": [c.model_dump() for c in contas],
        "filiais": filiais,
    }
    for nome, linhas_tabela in tabelas.items():
        pq.write_table(pa.Table.from_pylist(linhas_tabela), pasta / ARQUIVOS[nome])

    controle = {
        c.value: str(sum((l.valor(c) for l in linhas
                          if l.ordem_dre == LINHA_RESULTADO_LIQUIDO and l.valor(c) is not None),
                         Decimal("0")))
        for c in Cenario
    }
    manifesto = {
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "origem": rastro_dre.fontes + rastro_contas.fontes[:2] + (leitor.configuracao.objeto("dim_filial"),),
        "linhas": {k: len(v) for k, v in tabelas.items()},
        "controle_linha_13": controle,
        "sha256": {k: _sha256(pasta / v) for k, v in ARQUIVOS.items()},
        "consultas": {"linhas_dre": rastro_dre.sql, "contas": rastro_contas.sql, "filiais": sql_filiais},
    }
    (pasta / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifesto


class SnapshotInvalido(RuntimeError):
    """Arquivos do snapshot ausentes ou diferentes do manifesto."""


class LeitorSnapshot:
    """Mesma interface do `LeitorDatabricks`, servindo o snapshot local."""

    def __init__(self, pasta: Path = PASTA_PADRAO) -> None:
        self.pasta = pasta
        manifesto_path = pasta / "manifesto.json"
        if not manifesto_path.exists():
            raise SnapshotInvalido(f"snapshot não encontrado em {pasta}")
        self.manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
        for nome, arquivo in ARQUIVOS.items():
            if _sha256(pasta / arquivo) != self.manifesto["sha256"][nome]:
                raise SnapshotInvalido(f"{arquivo} não confere com o manifesto")
        self._dados = {n: pq.read_table(pasta / a).to_pylist() for n, a in ARQUIVOS.items()}
        # Sem credenciais: só os nomes de objeto são usados (rastreabilidade).
        self.configuracao = Configuracao.model_construct(catalogo="workspace", schema_="gold")

    @property
    def descricao(self) -> str:
        return f"snapshot de {self.manifesto['gerado_em'][:16].replace('T', ' ')}"

    def consultar(self, sql: str, parametros: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        validar_somente_leitura(sql)
        p = parametros or {}
        if "dim_filial" in sql and "vw_" not in sql:
            return [dict(f) for f in self._dados["filiais"]]
        tabela = "contas" if "vw_financeiro_comparativo" in sql else "linhas_dre"
        filiais = {v for k, v in p.items() if k.startswith("filial_")}
        return [
            dict(l) for l in self._dados[tabela]
            if p["inicio"] <= l["competencia"] <= p["fim"]
            and (not filiais or l["cod_filial"] in filiais)
        ]

    def fechar(self) -> None:  # interface do LeitorDatabricks
        pass

    def __enter__(self) -> "LeitorSnapshot":
        return self

    def __exit__(self, *_: object) -> None:
        pass
