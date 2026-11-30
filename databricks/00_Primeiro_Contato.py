# Databricks notebook source

print("Meu primeiro projeto Databricks!")
print("Projeto: DRE Moderno - Databricks")

df = spark.range(1, 6)

display(df)


# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     'XPBucks' AS empresa,
# MAGIC     'DRE Moderno - Databricks' AS projeto,
# MAGIC     current_date() AS data_execucao
# MAGIC

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW CATALOGS;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT current_catalog() AS catalogo_atual;

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC CREATE SCHEMA IF NOT EXISTS workspace.bronze;
# MAGIC
# MAGIC CREATE SCHEMA IF NOT EXISTS workspace.silver;
# MAGIC
# MAGIC CREATE SCHEMA IF NOT EXISTS workspace.gold;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SHOW SCHEMAS IN workspace;
# MAGIC

# COMMAND ----------


caminho = "/Volumes/workspace/bronze/arquivos_excel/"

arquivos = dbutils.fs.ls(caminho)

for arquivo in arquivos:
    print(arquivo.name, arquivo.size, "bytes")
