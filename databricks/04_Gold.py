# Databricks notebook source

from pyspark.sql import functions as F

df_contas = spark.table(
    "workspace.silver.dplanoconta"
)

df_dre = spark.table(
    "workspace.silver.destruturadre"
)

df_lancamentos = spark.table(
    "workspace.silver.flancamentos"
)

df_orcamento = spark.table(
    "workspace.silver.forcamento"
)

df_previsao = spark.table(
    "workspace.silver.fprevisao"
)

print("Contas:", df_contas.count())
print("DRE:", df_dre.count())
print("Lançamentos:", df_lancamentos.count())
print("Orçamento:", df_orcamento.count())
print("Previsão:", df_previsao.count())


# COMMAND ----------


df_dim_filial = (
    df_dre
    .select(
        F.substring("id", 1, 2).alias("cod_filial"),
        F.col("empresa").alias("filial")
    )
    .distinct()
    .orderBy("cod_filial")
)

display(df_dim_filial)

print(
    "Filiais identificadas:",
    df_dim_filial.count()
)


# COMMAND ----------


duplicadas = (
    df_dim_filial
    .groupBy("cod_filial")
    .count()
    .filter(F.col("count") > 1)
)

if duplicadas.count() > 0:
    raise ValueError(
        "Uma filial possui descrições conflitantes."
    )

if df_dim_filial.count() != 3:
    raise ValueError(
        "Quantidade inesperada de filiais."
    )

print("Dimensão Filial validada.")


# COMMAND ----------


df_dim_conta = (
    df_contas
    .select(
        F.col("id").alias("id_conta"),
        F.col("index").alias("ordem_conta"),
        "descricaon1",
        "descricaon2",
        "detalharn2",
        "mascaradre_id",
        "tipolancamento"
    )
    .withColumn(
        "cod_filial",
        F.substring("id_conta", 1, 2)
    )
)

display(df_dim_conta.limit(15))

print(
    "Contas na dimensão:",
    df_dim_conta.count()
)


# COMMAND ----------


contas_sem_filial = (
    df_dim_conta
    .select("cod_filial")
    .distinct()
    .join(
        df_dim_filial.select("cod_filial"),
        "cod_filial",
        "left_anti"
    )
)

print("Contas:", df_dim_conta.count())
print("Contas sem filial:", contas_sem_filial.count())

if df_dim_conta.count() != 129:
    raise ValueError("Quantidade de contas divergente.")

if contas_sem_filial.count() > 0:
    display(contas_sem_filial)
    raise ValueError("Existem contas sem filial.")

print("Dimensão Conta validada.")


# COMMAND ----------


df_dim_dre = (
    df_dre
    .select(
        F.col("id").alias("id_dre"),
        F.col("index").alias("ordem_dre"),
        F.col("contagerencial").alias("descricao_dre"),
        "subtotal",
        F.col("empresa").alias("filial")
    )
    .withColumn(
        "cod_filial",
        F.substring("id_dre", 1, 2)
    )
)

display(
    df_dim_dre.orderBy(
        "cod_filial", "ordem_dre"
    )
)

print("Linhas DRE:", df_dim_dre.count())


# COMMAND ----------


ids_duplicados = (
    df_dim_dre.groupBy("id_dre")
    .count()
    .filter(F.col("count") > 1)
)

if df_dim_dre.count() != 39:
    raise ValueError("Quantidade de linhas DRE incorreta.")

if ids_duplicados.count() > 0:
    raise ValueError("IDs duplicados na dimensão DRE.")

print("Dimensão DRE validada.")


# COMMAND ----------


tabelas_gold = [
    ("dim_filial", df_dim_filial, 3),
    ("dim_conta", df_dim_conta, 129),
    ("dim_dre", df_dim_dre, 39)
]

# Conferência dos tamanhos esperados
for nome, df, esperado in tabelas_gold:
    atual = df.count()
    if atual != esperado:
        raise ValueError(
            f"{nome}: esperado {esperado}, encontrado {atual}"
        )

# Evitar sobrescrever tabelas existentes
existentes = [
    nome for nome, _, _ in tabelas_gold
    if spark.catalog.tableExists(
        f"workspace.gold.{nome}"
    )
]

if existentes:
    raise ValueError(
        f"Tabelas Gold já existentes: {existentes}. "
        "Nenhuma gravação iniciada."
    )

for nome, df, _ in tabelas_gold:
    destino = f"workspace.gold.{nome}"

    (
        df.write
        .format("delta")
        .mode("overwrite")
        .saveAsTable(destino)
    )

    print(f"Criada: {destino} ({df.count()} registros)")


# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT 'dim_filial' AS tabela, COUNT(*) AS registros
# MAGIC FROM workspace.gold.dim_filial
# MAGIC
# MAGIC UNION ALL
# MAGIC
# MAGIC SELECT 'dim_conta', COUNT(*)
# MAGIC FROM workspace.gold.dim_conta
# MAGIC
# MAGIC UNION ALL
# MAGIC
# MAGIC SELECT 'dim_dre', COUNT(*)
# MAGIC FROM workspace.gold.dim_dre;
# MAGIC

# COMMAND ----------


from pyspark.sql import functions as F

df_calendario = (
    spark.sql("""
        SELECT explode(
            sequence(
                DATE '2021-01-01',
                DATE '2023-12-31',
                INTERVAL 1 DAY
            )
        ) AS data
    """)
    .withColumn("ano", F.year("data"))
    .withColumn("mes", F.month("data"))
    .withColumn("dia", F.dayofmonth("data"))
    .withColumn("trimestre", F.quarter("data"))
    .withColumn(
        "ano_mes",
        F.date_format("data", "yyyy-MM")
    )
    .withColumn(
        "inicio_mes",
        F.trunc("data", "month")
    )
    .withColumn(
        "numero_ano_mes",
        F.year("data") * 100 + F.month("data")
    )
)

display(df_calendario.limit(10))

print("Dias gerados:", df_calendario.count())


# COMMAND ----------


destino = "workspace.gold.dim_calendario"

total = df_calendario.count()

if total != 1095:
    raise ValueError(
        f"Calendário incorreto: {total} dias."
    )

if spark.catalog.tableExists(destino):
    print("Dimensão calendário já existe.")
    print("Nenhum registro foi substituído.")
else:
    (
        df_calendario.write
        .format("delta")
        .mode("overwrite")
        .saveAsTable(destino)
    )

    print("Dimensão calendário criada!")
    print("Registros:", spark.table(destino).count())


# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT
# MAGIC     COUNT(*) AS total_dias,
# MAGIC     MIN(data) AS data_inicial,
# MAGIC     MAX(data) AS data_final,
# MAGIC     COUNT(DISTINCT ano_mes) AS total_meses
# MAGIC FROM workspace.gold.dim_calendario;
# MAGIC

# COMMAND ----------


from pyspark.sql import functions as F

fontes = {
    "fato_lancamentos": "workspace.silver.flancamentos",
    "fato_orcamento": "workspace.silver.forcamento",
    "fato_previsao": "workspace.silver.fprevisao"
}

fatos = {}

for nome, origem in fontes.items():

    df = spark.table(origem)

    fatos[nome] = (
        df
        .withColumn(
            "cod_filial",
            F.substring(F.col("planocontas_id"), 1, 2)
        )
    )

    print(nome, fatos[nome].count())

display(fatos["fato_lancamentos"].limit(10))


# COMMAND ----------


dim_conta = spark.table("workspace.gold.dim_conta")
dim_filial = spark.table("workspace.gold.dim_filial")
dim_calendario = spark.table("workspace.gold.dim_calendario")

esperados = {
    "fato_lancamentos": 3741,
    "fato_orcamento": 4644,
    "fato_previsao": 4644
}

for nome, df in fatos.items():

    sem_conta = df.join(
        dim_conta.select("id_conta"),
        df.planocontas_id == dim_conta.id_conta,
        "left_anti"
    ).count()

    sem_filial = df.join(
        dim_filial.select("cod_filial"),
        "cod_filial",
        "left_anti"
    ).count()

    sem_data = df.join(
        dim_calendario.select("data"),
        df.competencia_data == dim_calendario.data,
        "left_anti"
    ).count()

    nulos = df.filter(
        F.col("planocontas_id").isNull()
        | F.col("competencia_data").isNull()
        | F.col("valor").isNull()
    ).count()

    total = df.count()

    print(f"\n{nome}")
    print("Registros:", total)
    print("Sem conta:", sem_conta)
    print("Sem filial:", sem_filial)
    print("Sem data:", sem_data)
    print("Valores nulos:", nulos)

    if (
        total != esperados[nome]
        or sem_conta > 0
        or sem_filial > 0
        or sem_data > 0
        or nulos > 0
    ):
        raise ValueError(
            f"Validação não aprovada: {nome}"
        )

print("\nTodas as tabelas fato passaram nos testes.")


# COMMAND ----------


# Verificar se alguma tabela já existe
existentes = [
    nome
    for nome in fatos
    if spark.catalog.tableExists(
        f"workspace.gold.{nome}"
    )
]

if existentes:
    raise ValueError(
        f"Tabelas já existentes: {existentes}. "
        "Nenhuma gravação iniciada."
    )

# Criar as tabelas
for nome, df in fatos.items():

    destino = f"workspace.gold.{nome}"

    (
        df.write
        .format("delta")
        .mode("overwrite")
        .saveAsTable(destino)
    )

    print(
        f"Criada: {destino} | "
        f"Registros: {spark.table(destino).count()}"
    )


# COMMAND ----------

# MAGIC
# MAGIC %sql
# MAGIC SELECT 'dim_filial' AS tabela, COUNT(*) AS registros
# MAGIC FROM workspace.gold.dim_filial
# MAGIC
# MAGIC UNION ALL
# MAGIC SELECT 'dim_conta', COUNT(*)
# MAGIC FROM workspace.gold.dim_conta
# MAGIC
# MAGIC UNION ALL
# MAGIC SELECT 'dim_dre', COUNT(*)
# MAGIC FROM workspace.gold.dim_dre
# MAGIC
# MAGIC UNION ALL
# MAGIC SELECT 'dim_calendario', COUNT(*)
# MAGIC FROM workspace.gold.dim_calendario
# MAGIC
# MAGIC UNION ALL
# MAGIC SELECT 'fato_lancamentos', COUNT(*)
# MAGIC FROM workspace.gold.fato_lancamentos
# MAGIC
# MAGIC UNION ALL
# MAGIC SELECT 'fato_orcamento', COUNT(*)
# MAGIC FROM workspace.gold.fato_orcamento
# MAGIC
# MAGIC UNION ALL
# MAGIC SELECT 'fato_previsao', COUNT(*)
# MAGIC FROM workspace.gold.fato_previsao;
# MAGIC