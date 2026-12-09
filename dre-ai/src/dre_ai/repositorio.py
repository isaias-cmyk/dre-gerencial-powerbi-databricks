"""Consultas fixas e versionadas sobre as views ajustadas."""

from __future__ import annotations

from .db import LeitorDatabricks
from .schemas import Filtros, LinhaDRE

_SQL_LINHAS_DRE = """
SELECT cod_filial, filial, competencia, ano, ordem_dre, descricao_dre,
       subtotal, realizado, orcado, previsto
FROM {view}
WHERE competencia BETWEEN :inicio AND :fim
ORDER BY cod_filial, competencia, ordem_dre
"""


def carregar_linhas_dre(leitor: LeitorDatabricks, filtros: Filtros) -> list[LinhaDRE]:
    """Linhas da vw_dre_comparativo no recorte, validadas pelo Pydantic."""
    sql = _SQL_LINHAS_DRE.format(
        view=leitor.configuracao.objeto("vw_dre_comparativo")
    )
    linhas = leitor.consultar(sql, {"inicio": filtros.inicio, "fim": filtros.fim})
    resultado = [LinhaDRE.model_validate(linha) for linha in linhas]
    if filtros.filiais is not None:
        resultado = [l for l in resultado if l.cod_filial in filtros.filiais]
    return resultado
