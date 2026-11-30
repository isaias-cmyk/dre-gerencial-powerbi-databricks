# Databricks notebook source

import pandas as pd

caminho = "/Volumes/workspace/bronze/arquivos_excel/BaseDados.xlsx"

excel = pd.ExcelFile(caminho)

print("Abas encontradas no arquivo:")
for aba in excel.sheet_names:
    print("-", aba)


# COMMAND ----------

# MAGIC %pip install openpyxl

# COMMAND ----------


resumo = []

for aba in excel.sheet_names:
    df = pd.read_excel(excel, sheet_name=aba)

    resumo.append({
        "Tabela": aba,
        "Linhas": len(df),
        "Colunas": len(df.columns),
        "Campos": ", ".join(map(str, df.columns))
    })

df_resumo = pd.DataFrame(resumo)

display(df_resumo)


# COMMAND ----------


for aba in excel.sheet_names:
    print(f"\nTABELA: {aba}")

    df = pd.read_excel(excel, sheet_name=aba)

    display(df.head(5))


# COMMAND ----------


print("Total de abas:", len(excel.sheet_names))

for item in resumo:
    print(
        f"Tabela: {item['Tabela']} | "
        f"Linhas: {item['Linhas']} | "
        f"Colunas: {item['Colunas']}"
    )


# COMMAND ----------


import pandas as pd
from pyspark.sql.functions import current_timestamp, lit
import re
import unicodedata

catalogo = "workspace"
schema = "bronze"
origem = "BaseDados.xlsx"

def normalizar_nome(nome):
    nome = unicodedata.normalize("NFKD", str(nome))
    nome = "".join(
        c for c in nome
        if not unicodedata.combining(c)
    )
    nome = re.sub(r"[^a-zA-Z0-9_]", "_", nome)
    return nome.lower()

for aba in excel.sheet_names:
    print(f"Processando: {aba}")

    pdf = pd.read_excel(
        excel,
        sheet_name=aba,
        dtype=str
    )

    if pdf.empty:
        print("Aba vazia, ignorada.")
        continue

    # Preservar valores textuais e evitar colisões de nomes
    colunas = [normalizar_nome(c) for c in pdf.columns]

    if len(colunas) != len(set(colunas)):
        raise ValueError(
            f"Colunas duplicadas após normalização: {aba}"
        )

    pdf.columns = colunas

    # Converter valores ausentes para None
    pdf = pdf.astype(object).where(
        pd.notna(pdf), None
    )

    spark_df = spark.createDataFrame(
        pdf,
        schema=[c for c in pdf.columns]
    )

    spark_df = (
        spark_df
        .withColumn("_arquivo_origem", lit(origem))
        .withColumn("_aba_origem", lit(aba))
        .withColumn("_data_ingestao", current_timestamp())
    )

    nome_tabela = normalizar_nome(aba)

    destino = f"{catalogo}.{schema}.{nome_tabela}"

    spark_df.write \
        .format("delta") \
        .mode("overwrite") \
        .saveAsTable(destino)

    print(
        f"Tabela criada: {destino} "
        f"({spark_df.count()} registros)"
    )


# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SHOW TABLES IN workspace.bronze;
# MAGIC

# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT *
# MAGIC FROM workspace.bronze.destruturadre
# MAGIC LIMIT 10;
# MAGIC

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC     table_name AS tabela,
# MAGIC     table_type AS tipo
# MAGIC FROM workspace.information_schema.tables
# MAGIC WHERE table_schema = 'bronze'
# MAGIC   AND table_type = 'MANAGED'
# MAGIC ORDER BY table_name;

# COMMAND ----------


tabelas = spark.sql("""
    SELECT table_name
    FROM workspace.information_schema.tables
    WHERE table_schema = 'bronze'
      AND table_type = 'MANAGED'
    ORDER BY table_name
""").collect()

resultado = []

for tabela in tabelas:
    nome = tabela["table_name"]
    total = spark.table(
        f"workspace.bronze.`{nome}`"
    ).count()

    resultado.append((nome, total))

df_contagem = spark.createDataFrame(
    resultado,
    ["Tabela", "Registros"]
)

display(df_contagem)


# COMMAND ----------


# Comparar abas do Excel com tabelas Bronze

abas_excel = {
    normalizar_nome(aba): aba
    for aba in excel.sheet_names
}

tabelas_bronze = {
    row.table_name
    for row in spark.sql("""
        SELECT table_name
        FROM workspace.information_schema.tables
        WHERE table_schema = 'bronze'
          AND table_type = 'MANAGED'
    """).collect()
}

comparacao = []

for nome_normalizado, aba_original in abas_excel.items():
    pdf = pd.read_excel(excel, sheet_name=aba_original)

    existe = nome_normalizado in tabelas_bronze

    qtd_bronze = (
        spark.table(
            f"workspace.bronze.`{nome_normalizado}`"
        ).count()
        if existe else None
    )

    comparacao.append((
        aba_original,
        len(pdf),
        qtd_bronze,
        "OK" if qtd_bronze == len(pdf)
        else "DIVERGENTE"
    ))

df_validacao = spark.createDataFrame(
    comparacao,
    ["Aba_Excel", "Linhas_Excel",
     "Linhas_Bronze", "Status"]
)

display(df_validacao)
