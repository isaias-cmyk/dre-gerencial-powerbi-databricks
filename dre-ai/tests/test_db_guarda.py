"""Testes offline da guarda de somente leitura."""

import pytest

from dre_ai.db import ConsultaNaoPermitida, validar_somente_leitura


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "  with x as (select 1 as a) select a from x",
        "SELECT competencia FROM workspace.gold.vw_dre_comparativo WHERE ano = :ano",
    ],
)
def test_aceita_leitura(sql):
    validar_somente_leitura(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM t",
        "SELECT 1; DROP TABLE t",
        "UPDATE t SET a = 1",
        "CREATE TABLE t AS SELECT 1",
        "SELECT * FROM t WHERE 1=1 UNION SELECT * FROM t2 -- \nINSERT INTO x VALUES (1)",
        "SET spark.x = 1",
        "",
    ],
)
def test_rejeita_escrita(sql):
    with pytest.raises(ConsultaNaoPermitida):
        validar_somente_leitura(sql)
