"""Consultas SQL fixas e versionadas sobre as views ajustadas.

Nenhum SQL é montado a partir de texto livre: apenas nomes de objetos vindos
da configuração validada e parâmetros nomeados (`:nome`).
"""

from __future__ import annotations

from typing import Any

from .db import LeitorDatabricks
from .resultados import Rastreabilidade
from .schemas import Filtros, LinhaConta, LinhaDRE

_SQL_LINHAS_DRE = """
SELECT cod_filial, filial, competencia, ano, ordem_dre, descricao_dre,
       subtotal, realizado, orcado, previsto
FROM {vw_dre}
WHERE competencia BETWEEN :inicio AND :fim{filtro_filial}
ORDER BY cod_filial, competencia, ordem_dre
""".strip()

_SQL_CONTAS = """
WITH posicoes AS (
  SELECT DISTINCT ordem_dre, descricao_dre FROM {vw_dre}
)
SELECT f.cod_filial,
       f.competencia,
       substring(f.planocontas_id, 4) AS conta_codigo,
       c.descricaon2 AS conta,
       c.descricaon1 AS grupo,
       p.ordem_dre,
       p.descricao_dre,
       f.realizado,
       f.orcado,
       f.previsto
FROM {vw_fin} f
JOIN {dim_conta} c
  ON c.id_conta = f.planocontas_id AND c.cod_filial = f.cod_filial
JOIN posicoes p
  ON p.ordem_dre = CAST(split(f.mascaradre_id, '[.]')[1] AS INT)
WHERE f.competencia BETWEEN :inicio AND :fim{filtro_filial}
ORDER BY f.cod_filial, f.competencia, conta_codigo
""".strip()

_SQL_FILIAIS = "SELECT cod_filial, filial FROM {dim_filial} ORDER BY cod_filial"


def _filtro_filiais(filtros: Filtros, coluna: str) -> tuple[str, dict[str, Any]]:
    if filtros.filiais is None:
        return "", {}
    nomes = [f"filial_{i}" for i in range(len(filtros.filiais))]
    fragmento = f"\n  AND {coluna} IN ({', '.join(':' + n for n in nomes)})"
    return fragmento, dict(zip(nomes, filtros.filiais))


def carregar_linhas_dre(
    leitor: LeitorDatabricks, filtros: Filtros
) -> tuple[list[LinhaDRE], Rastreabilidade]:
    cfg = leitor.configuracao
    fragmento, params_filial = _filtro_filiais(filtros, "cod_filial")
    vw_dre = cfg.objeto("vw_dre_comparativo")
    sql = _SQL_LINHAS_DRE.format(vw_dre=vw_dre, filtro_filial=fragmento)
    params = {"inicio": filtros.inicio, "fim": filtros.fim, **params_filial}
    linhas = [LinhaDRE.model_validate(l) for l in leitor.consultar(sql, params)]
    return linhas, Rastreabilidade(fontes=(vw_dre,), sql=sql, parametros=params)


def carregar_contas(
    leitor: LeitorDatabricks, filtros: Filtros
) -> tuple[list[LinhaConta], Rastreabilidade]:
    cfg = leitor.configuracao
    fragmento, params_filial = _filtro_filiais(filtros, "f.cod_filial")
    fontes = {
        "vw_fin": cfg.objeto("vw_financeiro_comparativo"),
        "dim_conta": cfg.objeto("dim_conta"),
        "vw_dre": cfg.objeto("vw_dre_comparativo"),
    }
    sql = _SQL_CONTAS.format(**fontes, filtro_filial=fragmento)
    params = {"inicio": filtros.inicio, "fim": filtros.fim, **params_filial}
    linhas = [LinhaConta.model_validate(l) for l in leitor.consultar(sql, params)]
    return linhas, Rastreabilidade(
        fontes=tuple(fontes.values()), sql=sql, parametros=params
    )


def carregar_filiais(leitor: LeitorDatabricks) -> tuple[list[dict[str, Any]], str]:
    sql = _SQL_FILIAIS.format(dim_filial=leitor.configuracao.objeto("dim_filial"))
    return leitor.consultar(sql), sql
