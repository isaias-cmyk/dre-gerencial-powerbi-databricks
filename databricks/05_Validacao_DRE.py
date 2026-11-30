# Databricks notebook source

from pyspark.sql import functions as F

df_lanc = spark.table("workspace.gold.fato_lancamentos")
df_conta = spark.table("workspace.gold.dim_conta")
df_dre = spark.table("workspace.gold.dim_dre")

print("Lançamentos:", df_lanc.count())
print("Contas:", df_conta.count())
print("Linhas DRE:", df_dre.count())


# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     c.tipolancamento,
# MAGIC     COUNT(*) AS quantidade,
# MAGIC     SUM(f.valor) AS valor_original,
# MAGIC     SUM(
# MAGIC         CASE
# MAGIC             WHEN f.valor < 0 THEN 1 ELSE 0
# MAGIC         END
# MAGIC     ) AS registros_negativos,
# MAGIC     MIN(f.valor) AS menor_valor,
# MAGIC     MAX(f.valor) AS maior_valor
# MAGIC FROM workspace.gold.fato_lancamentos f
# MAGIC JOIN workspace.gold.dim_conta c
# MAGIC     ON f.planocontas_id = c.id_conta
# MAGIC GROUP BY c.tipolancamento
# MAGIC ORDER BY c.tipolancamento;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     d.cod_filial,
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal,
# MAGIC     COUNT(c.id_conta) AS contas_associadas,
# MAGIC     SUM(f.valor) AS valor_original
# MAGIC FROM workspace.gold.dim_dre d
# MAGIC LEFT JOIN workspace.gold.dim_conta c
# MAGIC     ON c.mascaradre_id = d.id_dre
# MAGIC LEFT JOIN workspace.gold.fato_lancamentos f
# MAGIC     ON f.planocontas_id = c.id_conta
# MAGIC GROUP BY
# MAGIC     d.cod_filial,
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal
# MAGIC ORDER BY
# MAGIC     d.cod_filial,
# MAGIC     d.ordem_dre;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     c.tipolancamento,
# MAGIC     COUNT(*) AS registros,
# MAGIC     ROUND(SUM(f.valor), 2) AS valor_original,
# MAGIC     ROUND(
# MAGIC         SUM(f.valor * c.tipolancamento), 2
# MAGIC     ) AS valor_ajustado,
# MAGIC     SUM(CASE WHEN f.valor < 0 THEN 1 ELSE 0 END)
# MAGIC         AS registros_negativos
# MAGIC FROM workspace.gold.fato_lancamentos f
# MAGIC JOIN workspace.gold.dim_conta c
# MAGIC     ON f.planocontas_id = c.id_conta
# MAGIC GROUP BY c.tipolancamento
# MAGIC ORDER BY c.tipolancamento;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     d.filial,
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal,
# MAGIC     COUNT(DISTINCT c.id_conta) AS contas_distintas,
# MAGIC     COUNT(f.planocontas_id) AS lancamentos,
# MAGIC     ROUND(SUM(f.valor), 2) AS valor_original,
# MAGIC     ROUND(
# MAGIC         SUM(f.valor * c.tipolancamento), 2
# MAGIC     ) AS valor_ajustado
# MAGIC FROM workspace.gold.dim_dre d
# MAGIC LEFT JOIN workspace.gold.dim_conta c
# MAGIC     ON c.mascaradre_id = d.id_dre
# MAGIC LEFT JOIN workspace.gold.fato_lancamentos f
# MAGIC     ON f.planocontas_id = c.id_conta
# MAGIC GROUP BY
# MAGIC     d.filial,
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal
# MAGIC ORDER BY
# MAGIC     d.filial,
# MAGIC     d.ordem_dre;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC WITH movimentos AS (
# MAGIC     SELECT
# MAGIC         f.cod_filial,
# MAGIC         f.competencia_data,
# MAGIC         c.mascaradre_id AS id_dre,
# MAGIC         f.valor,
# MAGIC         c.tipolancamento,
# MAGIC         f.valor * c.tipolancamento AS valor_ajustado
# MAGIC     FROM workspace.gold.fato_lancamentos f
# MAGIC     INNER JOIN workspace.gold.dim_conta c
# MAGIC         ON f.planocontas_id = c.id_conta
# MAGIC )
# MAGIC SELECT
# MAGIC     d.filial,
# MAGIC     YEAR(m.competencia_data) AS ano,
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal,
# MAGIC     COUNT(*) AS lancamentos,
# MAGIC     ROUND(SUM(m.valor), 2) AS valor_original,
# MAGIC     ROUND(SUM(m.valor_ajustado), 2) AS valor_ajustado
# MAGIC FROM movimentos m
# MAGIC INNER JOIN workspace.gold.dim_dre d
# MAGIC     ON m.id_dre = d.id_dre
# MAGIC GROUP BY
# MAGIC     d.filial,
# MAGIC     YEAR(m.competencia_data),
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal
# MAGIC ORDER BY
# MAGIC     d.filial,
# MAGIC     ano,
# MAGIC     d.ordem_dre;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     d.filial,
# MAGIC     YEAR(f.competencia_data) AS ano,
# MAGIC     COUNT(*) AS lancamentos,
# MAGIC     ROUND(
# MAGIC         SUM(f.valor * c.tipolancamento), 2
# MAGIC     ) AS resultado_ajustado
# MAGIC FROM workspace.gold.fato_lancamentos f
# MAGIC JOIN workspace.gold.dim_conta c
# MAGIC     ON f.planocontas_id = c.id_conta
# MAGIC JOIN workspace.gold.dim_filial d
# MAGIC     ON f.cod_filial = d.cod_filial
# MAGIC GROUP BY
# MAGIC     d.filial,
# MAGIC     YEAR(f.competencia_data)
# MAGIC ORDER BY
# MAGIC     d.filial,
# MAGIC     ano;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     d.filial,
# MAGIC     MIN(f.competencia_data) AS primeira_competencia,
# MAGIC     MAX(f.competencia_data) AS ultima_competencia,
# MAGIC     COUNT(DISTINCT DATE_TRUNC('MONTH', f.competencia_data))
# MAGIC         AS meses_com_movimento,
# MAGIC     COUNT(*) AS lancamentos
# MAGIC FROM workspace.gold.fato_lancamentos f
# MAGIC JOIN workspace.gold.dim_filial d
# MAGIC     ON f.cod_filial = d.cod_filial
# MAGIC GROUP BY d.filial
# MAGIC ORDER BY d.filial;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC WITH BASE AS (
# MAGIC     SELECT
# MAGIC         f.cod_filial,
# MAGIC         f.competencia_data,
# MAGIC         c.mascaradre_id,
# MAGIC         f.valor * c.tipolancamento AS valor_ajustado
# MAGIC     FROM workspace.gold.fato_lancamentos f
# MAGIC     INNER JOIN workspace.gold.dim_conta c
# MAGIC         ON f.planocontas_id = c.id_conta
# MAGIC )
# MAGIC SELECT
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal,
# MAGIC     COUNT(*) AS lancamentos,
# MAGIC     ROUND(SUM(b.valor_ajustado), 2) AS valor_ajustado
# MAGIC FROM BASE b
# MAGIC JOIN workspace.gold.dim_dre d
# MAGIC     ON b.mascaradre_id = d.id_dre
# MAGIC GROUP BY
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal
# MAGIC ORDER BY d.ordem_dre;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC WITH BASE AS (
# MAGIC     SELECT
# MAGIC         f.valor * c.tipolancamento AS valor_ajustado,
# MAGIC         c.mascaradre_id
# MAGIC     FROM workspace.gold.fato_lancamentos f
# MAGIC     JOIN workspace.gold.dim_conta c
# MAGIC         ON f.planocontas_id = c.id_conta
# MAGIC ),
# MAGIC AGRUPADO AS (
# MAGIC     SELECT
# MAGIC         COUNT(*) AS registros,
# MAGIC         SUM(b.valor_ajustado) AS valor_ajustado
# MAGIC     FROM BASE b
# MAGIC     JOIN workspace.gold.dim_dre d
# MAGIC         ON b.mascaradre_id = d.id_dre
# MAGIC )
# MAGIC SELECT
# MAGIC     registros,
# MAGIC     ROUND(valor_ajustado, 2) AS total_classificado,
# MAGIC     3741 AS registros_esperados,
# MAGIC     CAST(5038227.39 AS DECIMAL(18,2))
# MAGIC         AS total_esperado,
# MAGIC     ROUND(
# MAGIC         valor_ajustado - 5038227.39, 2
# MAGIC     ) AS diferenca
# MAGIC FROM AGRUPADO;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC CREATE OR REPLACE TEMPORARY VIEW vw_dre_validacao AS
# MAGIC WITH movimentos AS (
# MAGIC     SELECT
# MAGIC         f.cod_filial,
# MAGIC         CAST(DATE_TRUNC('MONTH', f.competencia_data)
# MAGIC              AS DATE) AS competencia,
# MAGIC         d.ordem_dre,
# MAGIC         SUM(f.valor * c.tipolancamento) AS valor
# MAGIC     FROM workspace.gold.fato_lancamentos f
# MAGIC     JOIN workspace.gold.dim_conta c
# MAGIC         ON f.planocontas_id = c.id_conta
# MAGIC     JOIN workspace.gold.dim_dre d
# MAGIC         ON c.mascaradre_id = d.id_dre
# MAGIC     WHERE d.subtotal = 0
# MAGIC     GROUP BY
# MAGIC         f.cod_filial,
# MAGIC         CAST(DATE_TRUNC('MONTH', f.competencia_data)
# MAGIC              AS DATE),
# MAGIC         d.ordem_dre
# MAGIC ),
# MAGIC resumo AS (
# MAGIC     SELECT
# MAGIC         cod_filial,
# MAGIC         competencia,
# MAGIC         SUM(CASE WHEN ordem_dre = 1 THEN valor ELSE 0 END) AS l1,
# MAGIC         SUM(CASE WHEN ordem_dre = 2 THEN valor ELSE 0 END) AS l2,
# MAGIC         SUM(CASE WHEN ordem_dre = 4 THEN valor ELSE 0 END) AS l4,
# MAGIC         SUM(CASE WHEN ordem_dre = 6 THEN valor ELSE 0 END) AS l6,
# MAGIC         SUM(CASE WHEN ordem_dre = 7 THEN valor ELSE 0 END) AS l7,
# MAGIC         SUM(CASE WHEN ordem_dre = 9 THEN valor ELSE 0 END) AS l9,
# MAGIC         SUM(CASE WHEN ordem_dre = 10 THEN valor ELSE 0 END) AS l10,
# MAGIC         SUM(CASE WHEN ordem_dre = 12 THEN valor ELSE 0 END) AS l12
# MAGIC     FROM movimentos
# MAGIC     GROUP BY cod_filial, competencia
# MAGIC ),
# MAGIC dre_calculada AS (
# MAGIC     SELECT
# MAGIC         r.cod_filial,
# MAGIC         r.competencia,
# MAGIC         d.ordem_dre,
# MAGIC         d.descricao_dre,
# MAGIC         d.subtotal,
# MAGIC         CASE d.ordem_dre
# MAGIC             WHEN 1 THEN r.l1
# MAGIC             WHEN 2 THEN r.l2
# MAGIC             WHEN 3 THEN r.l1 + r.l2
# MAGIC             WHEN 4 THEN r.l4
# MAGIC             WHEN 5 THEN r.l1 + r.l2 + r.l4
# MAGIC             WHEN 6 THEN r.l6
# MAGIC             WHEN 7 THEN r.l7
# MAGIC             WHEN 8 THEN NULL
# MAGIC             WHEN 9 THEN r.l9
# MAGIC             WHEN 10 THEN r.l10
# MAGIC             WHEN 11 THEN NULL
# MAGIC             WHEN 12 THEN r.l12
# MAGIC             WHEN 13 THEN
# MAGIC                 r.l1 + r.l2 + r.l4 + r.l6
# MAGIC                 + r.l7 + r.l9 + r.l10 + r.l12
# MAGIC         END AS valor_dre
# MAGIC     FROM resumo r
# MAGIC     JOIN workspace.gold.dim_dre d
# MAGIC         ON r.cod_filial = d.cod_filial
# MAGIC )
# MAGIC SELECT
# MAGIC     f.filial,
# MAGIC     d.competencia,
# MAGIC     YEAR(d.competencia) AS ano,
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal,
# MAGIC     ROUND(d.valor_dre, 2) AS valor_dre
# MAGIC FROM dre_calculada d
# MAGIC JOIN workspace.gold.dim_filial f
# MAGIC     ON d.cod_filial = f.cod_filial
# MAGIC ORDER BY
# MAGIC     f.filial,
# MAGIC     d.competencia,
# MAGIC     d.ordem_dre;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     COUNT(*) AS total_linhas,
# MAGIC     COUNT(DISTINCT filial) AS filiais,
# MAGIC     COUNT(DISTINCT competencia) AS competencias,
# MAGIC     ROUND(
# MAGIC         SUM(
# MAGIC             CASE WHEN ordem_dre = 13
# MAGIC             THEN valor_dre ELSE 0 END
# MAGIC         ), 2
# MAGIC     ) AS resultado_liquido,
# MAGIC     ROUND(
# MAGIC         SUM(
# MAGIC             CASE WHEN ordem_dre = 13
# MAGIC             THEN valor_dre ELSE 0 END
# MAGIC         ) - 5038227.39, 2
# MAGIC     ) AS diferenca
# MAGIC FROM vw_dre_validacao;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC WITH resultado_fato AS (
# MAGIC     SELECT
# MAGIC         f.cod_filial,
# MAGIC         YEAR(f.competencia_data) AS ano,
# MAGIC         SUM(f.valor * c.tipolancamento) AS total_fato
# MAGIC     FROM workspace.gold.fato_lancamentos f
# MAGIC     JOIN workspace.gold.dim_conta c
# MAGIC         ON f.planocontas_id = c.id_conta
# MAGIC     GROUP BY f.cod_filial, YEAR(f.competencia_data)
# MAGIC ),
# MAGIC resultado_dre AS (
# MAGIC     SELECT
# MAGIC         d.cod_filial,
# MAGIC         YEAR(v.competencia) AS ano,
# MAGIC         SUM(v.valor_dre) AS total_dre
# MAGIC     FROM vw_dre_validacao v
# MAGIC     JOIN workspace.gold.dim_filial d
# MAGIC         ON v.filial = d.filial
# MAGIC     WHERE v.ordem_dre = 13
# MAGIC     GROUP BY d.cod_filial, YEAR(v.competencia)
# MAGIC )
# MAGIC SELECT
# MAGIC     f.cod_filial,
# MAGIC     f.ano,
# MAGIC     ROUND(f.total_fato, 2) AS total_fato,
# MAGIC     ROUND(d.total_dre, 2) AS total_dre,
# MAGIC     ROUND(f.total_fato - d.total_dre, 2) AS diferenca
# MAGIC FROM resultado_fato f
# MAGIC JOIN resultado_dre d
# MAGIC     ON f.cod_filial = d.cod_filial
# MAGIC    AND f.ano = d.ano
# MAGIC ORDER BY f.cod_filial, f.ano;
# MAGIC

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE VIEW IF NOT EXISTS workspace.gold.vw_dre_provisoria
# MAGIC COMMENT 'DRE de conferência. EBITDA e EBIT pendentes de homologação contábil.'
# MAGIC AS
# MAGIC WITH movimentos AS (
# MAGIC     SELECT
# MAGIC         f.cod_filial,
# MAGIC         CAST(DATE_TRUNC('MONTH', f.competencia_data)
# MAGIC              AS DATE) AS competencia,
# MAGIC         d.ordem_dre,
# MAGIC         SUM(f.valor * c.tipolancamento) AS valor
# MAGIC     FROM workspace.gold.fato_lancamentos f
# MAGIC     JOIN workspace.gold.dim_conta c
# MAGIC         ON f.planocontas_id = c.id_conta
# MAGIC     JOIN workspace.gold.dim_dre d
# MAGIC         ON c.mascaradre_id = d.id_dre
# MAGIC     WHERE d.subtotal = 0
# MAGIC     GROUP BY
# MAGIC         f.cod_filial,
# MAGIC         CAST(DATE_TRUNC('MONTH', f.competencia_data)
# MAGIC              AS DATE),
# MAGIC         d.ordem_dre
# MAGIC ),
# MAGIC resumo AS (
# MAGIC     SELECT
# MAGIC         cod_filial,
# MAGIC         competencia,
# MAGIC         SUM(CASE WHEN ordem_dre = 1 THEN valor ELSE 0 END) AS l1,
# MAGIC         SUM(CASE WHEN ordem_dre = 2 THEN valor ELSE 0 END) AS l2,
# MAGIC         SUM(CASE WHEN ordem_dre = 4 THEN valor ELSE 0 END) AS l4,
# MAGIC         SUM(CASE WHEN ordem_dre = 6 THEN valor ELSE 0 END) AS l6,
# MAGIC         SUM(CASE WHEN ordem_dre = 7 THEN valor ELSE 0 END) AS l7,
# MAGIC         SUM(CASE WHEN ordem_dre = 9 THEN valor ELSE 0 END) AS l9,
# MAGIC         SUM(CASE WHEN ordem_dre = 10 THEN valor ELSE 0 END) AS l10,
# MAGIC         SUM(CASE WHEN ordem_dre = 12 THEN valor ELSE 0 END) AS l12
# MAGIC     FROM movimentos
# MAGIC     GROUP BY cod_filial, competencia
# MAGIC ),
# MAGIC dre_calculada AS (
# MAGIC     SELECT
# MAGIC         r.cod_filial,
# MAGIC         r.competencia,
# MAGIC         d.ordem_dre,
# MAGIC         d.descricao_dre,
# MAGIC         d.subtotal,
# MAGIC         CASE d.ordem_dre
# MAGIC             WHEN 1 THEN r.l1
# MAGIC             WHEN 2 THEN r.l2
# MAGIC             WHEN 3 THEN r.l1 + r.l2
# MAGIC             WHEN 4 THEN r.l4
# MAGIC             WHEN 5 THEN r.l1 + r.l2 + r.l4
# MAGIC             WHEN 6 THEN r.l6
# MAGIC             WHEN 7 THEN r.l7
# MAGIC             WHEN 8 THEN NULL
# MAGIC             WHEN 9 THEN r.l9
# MAGIC             WHEN 10 THEN r.l10
# MAGIC             WHEN 11 THEN NULL
# MAGIC             WHEN 12 THEN r.l12
# MAGIC             WHEN 13 THEN
# MAGIC                 r.l1 + r.l2 + r.l4 + r.l6
# MAGIC                 + r.l7 + r.l9 + r.l10 + r.l12
# MAGIC         END AS valor_dre
# MAGIC     FROM resumo r
# MAGIC     JOIN workspace.gold.dim_dre d
# MAGIC         ON r.cod_filial = d.cod_filial
# MAGIC )
# MAGIC SELECT
# MAGIC     f.filial,
# MAGIC     d.competencia,
# MAGIC     YEAR(d.competencia) AS ano,
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal,
# MAGIC     ROUND(d.valor_dre, 2) AS valor_dre
# MAGIC FROM dre_calculada d
# MAGIC JOIN workspace.gold.dim_filial f
# MAGIC     ON d.cod_filial = f.cod_filial;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC     filial,
# MAGIC     YEAR(competencia) AS ano,
# MAGIC     ROUND(SUM(valor_dre), 2) AS resultado
# MAGIC FROM workspace.gold.vw_dre_provisoria
# MAGIC WHERE ordem_dre = 13
# MAGIC GROUP BY filial, YEAR(competencia)
# MAGIC ORDER BY filial, ano;

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC WITH fontes AS (
# MAGIC     SELECT
# MAGIC         'Orçamento' AS cenario,
# MAGIC         cod_filial,
# MAGIC         competencia_data,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_orcamento
# MAGIC
# MAGIC     UNION ALL
# MAGIC
# MAGIC     SELECT
# MAGIC         'Previsão' AS cenario,
# MAGIC         cod_filial,
# MAGIC         competencia_data,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_previsao
# MAGIC )
# MAGIC SELECT
# MAGIC     cenario,
# MAGIC     cod_filial,
# MAGIC     YEAR(competencia_data) AS ano,
# MAGIC     COUNT(*) AS registros,
# MAGIC     COUNT(DISTINCT competencia_data) AS meses,
# MAGIC     MIN(competencia_data) AS primeira_data,
# MAGIC     MAX(competencia_data) AS ultima_data,
# MAGIC     ROUND(SUM(valor), 2) AS valor_original
# MAGIC FROM fontes
# MAGIC GROUP BY
# MAGIC     cenario,
# MAGIC     cod_filial,
# MAGIC     YEAR(competencia_data)
# MAGIC ORDER BY
# MAGIC     cenario,
# MAGIC     cod_filial,
# MAGIC     ano;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC WITH cenarios AS (
# MAGIC     SELECT
# MAGIC         'Realizado' AS cenario,
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_lancamentos
# MAGIC
# MAGIC     UNION ALL
# MAGIC
# MAGIC     SELECT
# MAGIC         'Orçamento',
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_orcamento
# MAGIC
# MAGIC     UNION ALL
# MAGIC
# MAGIC     SELECT
# MAGIC         'Previsão',
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_previsao
# MAGIC )
# MAGIC SELECT
# MAGIC     f.cenario,
# MAGIC     COUNT(*) AS registros,
# MAGIC     ROUND(SUM(f.valor), 2) AS valor_original,
# MAGIC     ROUND(
# MAGIC         SUM(f.valor * c.tipolancamento), 2
# MAGIC     ) AS valor_ajustado,
# MAGIC     SUM(CASE WHEN f.valor < 0 THEN 1 ELSE 0 END)
# MAGIC         AS valores_negativos
# MAGIC FROM cenarios f
# MAGIC JOIN workspace.gold.dim_conta c
# MAGIC     ON f.planocontas_id = c.id_conta
# MAGIC GROUP BY f.cenario
# MAGIC ORDER BY f.cenario;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC CREATE VIEW IF NOT EXISTS workspace.gold.vw_financeiro_comparativo AS
# MAGIC
# MAGIC WITH cenarios AS (
# MAGIC     SELECT
# MAGIC         'Realizado' AS cenario,
# MAGIC         cod_filial,
# MAGIC         competencia_data,
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_lancamentos
# MAGIC
# MAGIC     UNION ALL
# MAGIC
# MAGIC     SELECT
# MAGIC         'Orçamento',
# MAGIC         cod_filial,
# MAGIC         competencia_data,
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_orcamento
# MAGIC
# MAGIC     UNION ALL
# MAGIC
# MAGIC     SELECT
# MAGIC         'Previsão',
# MAGIC         cod_filial,
# MAGIC         competencia_data,
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_previsao
# MAGIC ),
# MAGIC base AS (
# MAGIC     SELECT
# MAGIC         f.cenario,
# MAGIC         f.cod_filial,
# MAGIC         CAST(DATE_TRUNC('MONTH', f.competencia_data)
# MAGIC              AS DATE) AS competencia,
# MAGIC         f.planocontas_id,
# MAGIC         c.mascaradre_id,
# MAGIC         f.valor * c.tipolancamento AS valor_ajustado
# MAGIC     FROM cenarios f
# MAGIC     JOIN workspace.gold.dim_conta c
# MAGIC         ON f.planocontas_id = c.id_conta
# MAGIC ),
# MAGIC resumo AS (
# MAGIC     SELECT
# MAGIC         cod_filial,
# MAGIC         competencia,
# MAGIC         planocontas_id,
# MAGIC         mascaradre_id,
# MAGIC         SUM(CASE WHEN cenario = 'Realizado'
# MAGIC                  THEN valor_ajustado END) AS realizado,
# MAGIC         SUM(CASE WHEN cenario = 'Orçamento'
# MAGIC                  THEN valor_ajustado END) AS orcado,
# MAGIC         SUM(CASE WHEN cenario = 'Previsão'
# MAGIC                  THEN valor_ajustado END) AS previsto
# MAGIC     FROM base
# MAGIC     GROUP BY
# MAGIC         cod_filial,
# MAGIC         competencia,
# MAGIC         planocontas_id,
# MAGIC         mascaradre_id
# MAGIC )
# MAGIC SELECT
# MAGIC     r.*,
# MAGIC     CASE
# MAGIC         WHEN r.realizado IS NOT NULL AND r.orcado IS NOT NULL
# MAGIC         THEN r.realizado - r.orcado
# MAGIC     END AS desvio_orcamento,
# MAGIC     CASE
# MAGIC         WHEN r.realizado IS NOT NULL
# MAGIC          AND r.orcado IS NOT NULL
# MAGIC          AND r.orcado <> 0
# MAGIC         THEN (r.realizado - r.orcado) / ABS(r.orcado)
# MAGIC     END AS desvio_orcamento_pct
# MAGIC FROM resumo r;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     YEAR(competencia) AS ano,
# MAGIC     COUNT(*) AS linhas,
# MAGIC     COUNT(realizado) AS linhas_realizado,
# MAGIC     COUNT(orcado) AS linhas_orcamento,
# MAGIC     COUNT(previsto) AS linhas_previsao,
# MAGIC     ROUND(SUM(realizado), 2) AS realizado,
# MAGIC     ROUND(SUM(orcado), 2) AS orcado,
# MAGIC     ROUND(SUM(previsto), 2) AS previsto
# MAGIC FROM workspace.gold.vw_financeiro_comparativo
# MAGIC GROUP BY YEAR(competencia)
# MAGIC ORDER BY ano;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     YEAR(competencia) AS ano,
# MAGIC     ROUND(SUM(realizado), 2) AS realizado,
# MAGIC     ROUND(
# MAGIC         SUM(CASE WHEN realizado IS NOT NULL
# MAGIC                  THEN orcado END), 2
# MAGIC     ) AS orcado_comparavel,
# MAGIC     ROUND(
# MAGIC         SUM(CASE WHEN realizado IS NOT NULL
# MAGIC                  THEN previsto END), 2
# MAGIC     ) AS previsto_comparavel
# MAGIC FROM workspace.gold.vw_financeiro_comparativo
# MAGIC GROUP BY YEAR(competencia)
# MAGIC ORDER BY ano;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC WITH meses_realizados AS (
# MAGIC     SELECT DISTINCT
# MAGIC         cod_filial,
# MAGIC         competencia_data AS competencia
# MAGIC     FROM workspace.gold.fato_lancamentos
# MAGIC ),
# MAGIC comparativo AS (
# MAGIC     SELECT
# MAGIC         v.cod_filial,
# MAGIC         v.competencia,
# MAGIC         v.realizado,
# MAGIC         v.orcado,
# MAGIC         v.previsto
# MAGIC     FROM workspace.gold.vw_financeiro_comparativo v
# MAGIC     INNER JOIN meses_realizados m
# MAGIC         ON m.cod_filial = v.cod_filial
# MAGIC        AND m.competencia = v.competencia
# MAGIC )
# MAGIC SELECT
# MAGIC     YEAR(competencia) AS ano,
# MAGIC     ROUND(SUM(realizado), 2) AS realizado,
# MAGIC     ROUND(SUM(orcado), 2) AS orcado_comparavel,
# MAGIC     ROUND(SUM(previsto), 2) AS previsto_comparavel,
# MAGIC     ROUND(
# MAGIC         SUM(realizado) - SUM(orcado), 2
# MAGIC     ) AS desvio_orcamento,
# MAGIC     ROUND(
# MAGIC         100 * (SUM(realizado) - SUM(orcado))
# MAGIC         / NULLIF(ABS(SUM(orcado)), 0), 2
# MAGIC     ) AS desvio_pct
# MAGIC FROM comparativo
# MAGIC GROUP BY YEAR(competencia)
# MAGIC ORDER BY ano;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC WITH meses_realizados AS (
# MAGIC     SELECT DISTINCT
# MAGIC         cod_filial,
# MAGIC         competencia_data AS competencia
# MAGIC     FROM workspace.gold.fato_lancamentos
# MAGIC )
# MAGIC SELECT
# MAGIC     f.filial,
# MAGIC     YEAR(v.competencia) AS ano,
# MAGIC     COUNT(DISTINCT v.competencia) AS meses,
# MAGIC     ROUND(SUM(v.realizado), 2) AS realizado,
# MAGIC     ROUND(SUM(v.orcado), 2) AS orcado,
# MAGIC     ROUND(SUM(v.previsto), 2) AS previsto,
# MAGIC     ROUND(
# MAGIC         SUM(v.realizado) - SUM(v.orcado), 2
# MAGIC     ) AS desvio_orcamento
# MAGIC FROM workspace.gold.vw_financeiro_comparativo v
# MAGIC JOIN meses_realizados m
# MAGIC     ON v.cod_filial = m.cod_filial
# MAGIC    AND v.competencia = m.competencia
# MAGIC JOIN workspace.gold.dim_filial f
# MAGIC     ON v.cod_filial = f.cod_filial
# MAGIC GROUP BY f.filial, YEAR(v.competencia)
# MAGIC ORDER BY f.filial, ano;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC CREATE VIEW IF NOT EXISTS workspace.gold.vw_dre_comparativo
# MAGIC COMMENT 'DRE comparativa provisoria; EBITDA e EBIT pendentes de homologacao'
# MAGIC AS
# MAGIC WITH fontes AS (
# MAGIC     SELECT
# MAGIC         'Realizado' AS cenario,
# MAGIC         cod_filial,
# MAGIC         competencia_data,
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_lancamentos
# MAGIC
# MAGIC     UNION ALL
# MAGIC
# MAGIC     SELECT
# MAGIC         'Orcamento',
# MAGIC         cod_filial,
# MAGIC         competencia_data,
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_orcamento
# MAGIC
# MAGIC     UNION ALL
# MAGIC
# MAGIC     SELECT
# MAGIC         'Previsao',
# MAGIC         cod_filial,
# MAGIC         competencia_data,
# MAGIC         planocontas_id,
# MAGIC         valor
# MAGIC     FROM workspace.gold.fato_previsao
# MAGIC ),
# MAGIC movimentos AS (
# MAGIC     SELECT
# MAGIC         f.cenario,
# MAGIC         f.cod_filial,
# MAGIC         CAST(DATE_TRUNC('MONTH', f.competencia_data) AS DATE)
# MAGIC             AS competencia,
# MAGIC         d.ordem_dre,
# MAGIC         f.valor * c.tipolancamento AS valor_ajustado
# MAGIC     FROM fontes f
# MAGIC     JOIN workspace.gold.dim_conta c
# MAGIC         ON f.planocontas_id = c.id_conta
# MAGIC     JOIN workspace.gold.dim_dre d
# MAGIC         ON c.mascaradre_id = d.id_dre
# MAGIC     WHERE d.subtotal = 0
# MAGIC ),
# MAGIC grupos AS (
# MAGIC     SELECT
# MAGIC         cenario,
# MAGIC         cod_filial,
# MAGIC         competencia,
# MAGIC         ordem_dre,
# MAGIC         SUM(valor_ajustado) AS valor
# MAGIC     FROM movimentos
# MAGIC     GROUP BY cenario, cod_filial, competencia, ordem_dre
# MAGIC ),
# MAGIC resumo AS (
# MAGIC     SELECT
# MAGIC         cenario,
# MAGIC         cod_filial,
# MAGIC         competencia,
# MAGIC         SUM(CASE WHEN ordem_dre = 1 THEN valor ELSE 0 END) AS l1,
# MAGIC         SUM(CASE WHEN ordem_dre = 2 THEN valor ELSE 0 END) AS l2,
# MAGIC         SUM(CASE WHEN ordem_dre = 4 THEN valor ELSE 0 END) AS l4,
# MAGIC         SUM(CASE WHEN ordem_dre = 6 THEN valor ELSE 0 END) AS l6,
# MAGIC         SUM(CASE WHEN ordem_dre = 7 THEN valor ELSE 0 END) AS l7,
# MAGIC         SUM(CASE WHEN ordem_dre = 9 THEN valor ELSE 0 END) AS l9,
# MAGIC         SUM(CASE WHEN ordem_dre = 10 THEN valor ELSE 0 END) AS l10,
# MAGIC         SUM(CASE WHEN ordem_dre = 12 THEN valor ELSE 0 END) AS l12
# MAGIC     FROM grupos
# MAGIC     GROUP BY cenario, cod_filial, competencia
# MAGIC ),
# MAGIC calculo AS (
# MAGIC     SELECT
# MAGIC         r.cenario,
# MAGIC         r.cod_filial,
# MAGIC         r.competencia,
# MAGIC         d.ordem_dre,
# MAGIC         d.descricao_dre,
# MAGIC         d.subtotal,
# MAGIC         CASE d.ordem_dre
# MAGIC             WHEN 1 THEN r.l1
# MAGIC             WHEN 2 THEN r.l2
# MAGIC             WHEN 3 THEN r.l1 + r.l2
# MAGIC             WHEN 4 THEN r.l4
# MAGIC             WHEN 5 THEN r.l1 + r.l2 + r.l4
# MAGIC             WHEN 6 THEN r.l6
# MAGIC             WHEN 7 THEN r.l7
# MAGIC             WHEN 8 THEN NULL
# MAGIC             WHEN 9 THEN r.l9
# MAGIC             WHEN 10 THEN r.l10
# MAGIC             WHEN 11 THEN NULL
# MAGIC             WHEN 12 THEN r.l12
# MAGIC             WHEN 13 THEN r.l1 + r.l2 + r.l4 + r.l6
# MAGIC                          + r.l7 + r.l9 + r.l10 + r.l12
# MAGIC         END AS valor_dre
# MAGIC     FROM resumo r
# MAGIC     JOIN workspace.gold.dim_dre d
# MAGIC         ON r.cod_filial = d.cod_filial
# MAGIC )
# MAGIC SELECT
# MAGIC     d.cod_filial,
# MAGIC     f.filial,
# MAGIC     d.competencia,
# MAGIC     YEAR(d.competencia) AS ano,
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal,
# MAGIC     MAX(CASE WHEN cenario = 'Realizado'
# MAGIC              THEN valor_dre END) AS realizado,
# MAGIC     MAX(CASE WHEN cenario = 'Orcamento'
# MAGIC              THEN valor_dre END) AS orcado,
# MAGIC     MAX(CASE WHEN cenario = 'Previsao'
# MAGIC              THEN valor_dre END) AS previsto
# MAGIC FROM calculo d
# MAGIC JOIN workspace.gold.dim_filial f
# MAGIC     ON d.cod_filial = f.cod_filial
# MAGIC GROUP BY
# MAGIC     d.cod_filial,
# MAGIC     f.filial,
# MAGIC     d.competencia,
# MAGIC     YEAR(d.competencia),
# MAGIC     d.ordem_dre,
# MAGIC     d.descricao_dre,
# MAGIC     d.subtotal;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     COUNT(*) AS total_linhas,
# MAGIC     COUNT(DISTINCT filial) AS filiais,
# MAGIC     COUNT(DISTINCT competencia) AS meses,
# MAGIC     COUNT(realizado) AS linhas_realizado,
# MAGIC     COUNT(orcado) AS linhas_orcamento,
# MAGIC     COUNT(previsto) AS linhas_previsao
# MAGIC FROM workspace.gold.vw_dre_comparativo;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     ROUND(SUM(realizado), 2) AS realizado,
# MAGIC     ROUND(SUM(orcado), 2) AS orcado,
# MAGIC     ROUND(SUM(previsto), 2) AS previsto
# MAGIC FROM workspace.gold.vw_dre_comparativo
# MAGIC WHERE ordem_dre = 13;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     competencia,
# MAGIC     filial,
# MAGIC     realizado,
# MAGIC     orcado,
# MAGIC     previsto
# MAGIC FROM workspace.gold.vw_dre_comparativo
# MAGIC WHERE ordem_dre = 13
# MAGIC   AND competencia >= DATE '2023-05-01'
# MAGIC ORDER BY competencia, filial;
# MAGIC