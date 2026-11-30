# Databricks notebook source

from pyspark.sql import functions as F

catalogo = "workspace"
origem = "bronze"

tabelas = spark.sql(f"""
    SHOW TABLES IN {catalogo}.{origem}
""").collect()

inventario = []

for tabela in tabelas:
    nome = tabela.tableName
    df = spark.table(f"{catalogo}.{origem}.`{nome}`")

    for campo in df.schema.fields:
        inventario.append((
            nome,
            campo.name,
            str(campo.dataType),
            campo.nullable
        ))

df_inventario = spark.createDataFrame(
    inventario,
    ["Tabela", "Coluna", "Tipo_Atual", "Permite_Nulo"]
)

display(df_inventario.orderBy("Tabela", "Coluna"))


# COMMAND ----------


palavras_chave = [
    "data", "dt", "valor", "vlr",
    "saldo", "total", "conta",
    "filial", "empresa", "id",
    "mes", "ano"
]

df_campos = df_inventario.filter(
    F.expr(
        " OR ".join([
            f"lower(Coluna) LIKE '%{p}%'"
            for p in palavras_chave
        ])
    )
)

display(df_campos.orderBy("Tabela", "Coluna"))


# COMMAND ----------


df_orcamento = spark.table(
    "workspace.bronze.forcamento"
)

print("Estrutura da tabela de orçamento:")
df_orcamento.printSchema()

print("Primeiros registros:")
display(
    df_orcamento.limit(10)
)


# COMMAND ----------


from pyspark.sql import functions as F

# 1. Ler a tabela Bronze
df_bronze = spark.table(
    "workspace.bronze.forcamento"
)

# 2. Converter os tipos
df_silver = (
    df_bronze
    .withColumn(
        "competencia_data",
        F.to_date(
            F.try_to_timestamp(
                F.col("competencia_data")
            )
        )
    )
    .withColumn(
        "planocontas_id",
        F.trim(F.col("planocontas_id"))
    )
    .withColumn(
        "valor",
        F.expr(
            "try_cast(trim(valor) AS DECIMAL(18,2))"
        )
    )
)

# 3. Verificar possíveis erros de conversão
df_erros = df_silver.filter(
    (
        F.col("competencia_data").isNull()
        & F.col("planocontas_id").isNotNull()
    )
    | (
        F.col("valor").isNull()
    )
)

print("Registros Bronze:", df_bronze.count())
print("Registros Silver:", df_silver.count())
print("Registros com possíveis erros:", df_erros.count())

# 4. Exibir amostra tratada
display(df_silver.limit(10))


# COMMAND ----------


from pyspark.sql import functions as F

resumo = df_silver.agg(
    F.count("*").alias("total_registros"),
    F.sum("valor").alias("total_orcamento"),
    F.min("competencia_data").alias("data_inicial"),
    F.max("competencia_data").alias("data_final"),
    F.countDistinct("planocontas_id").alias("total_contas")
)

display(resumo)

if df_erros.count() > 0:
    print("ATENÇÃO: existem registros que exigem revisão.")
    display(df_erros.limit(20))
else:
    print("Nenhum erro de conversão identificado.")


# COMMAND ----------


# Nome da tabela de destino
destino = "workspace.silver.forcamento"

# Conferir se a tabela já existe
existe = spark.catalog.tableExists(destino)

if df_erros.count() > 0:
    print("ERRO: existem registros inválidos.")
    print("Gravação cancelada.")

elif existe:
    print(f"ATENÇÃO: a tabela {destino} já existe.")
    print("Nenhum dado foi substituído.")

else:
    # Criar a tabela Delta
    (
        df_silver.write
        .format("delta")
        .mode("overwrite")
        .saveAsTable(destino)
    )

    print("Tabela Silver criada com sucesso!")
    print("Registros gravados:", spark.table(destino).count())


# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC     COUNT(*) AS total_registros,
# MAGIC     ROUND(SUM(valor), 2) AS total_orcamento,
# MAGIC     MIN(competencia_data) AS primeira_data,
# MAGIC     MAX(competencia_data) AS ultima_data,
# MAGIC     COUNT(DISTINCT planocontas_id) AS total_contas
# MAGIC FROM workspace.silver.forcamento;

# COMMAND ----------


df_previsao_bronze = spark.table(
    "workspace.bronze.fprevisao"
)

print("Estrutura da previsão:")
df_previsao_bronze.printSchema()

print("Primeiros registros:")
display(df_previsao_bronze.limit(10))

print("Total de registros:", df_previsao_bronze.count())


# COMMAND ----------


from pyspark.sql import functions as F

campos = {"competencia_data", "planocontas_id", "valor"}

if not campos.issubset(set(df_previsao_bronze.columns)):
    raise ValueError("A previsão possui colunas diferentes do orçamento.")

df_previsao_silver = (
    df_previsao_bronze
    .withColumn(
        "competencia_data",
        F.to_date(F.try_to_timestamp("competencia_data"))
    )
    .withColumn(
        "planocontas_id",
        F.trim("planocontas_id")
    )
    .withColumn(
        "valor",
        F.expr("try_cast(trim(valor) AS DECIMAL(18,2))")
    )
)

df_erros_previsao = df_previsao_silver.filter(
    F.col("competencia_data").isNull()
    | F.col("planocontas_id").isNull()
    | (F.col("planocontas_id") == "")
    | F.col("valor").isNull()
)

print("Registros Bronze:", df_previsao_bronze.count())
print("Registros tratados:", df_previsao_silver.count())
print("Registros inválidos:", df_erros_previsao.count())

display(
    df_previsao_silver.agg(
        F.sum("valor").alias("total_previsao"),
        F.min("competencia_data").alias("data_inicial"),
        F.max("competencia_data").alias("data_final"),
        F.countDistinct("planocontas_id").alias("contas")
    )
)


# COMMAND ----------


destino = "workspace.silver.fprevisao"

if df_erros_previsao.count() > 0:
    print("Gravação cancelada: existem registros inválidos.")

elif spark.catalog.tableExists(destino):
    print("Tabela já existe. Nenhuma alteração realizada.")

else:
    (
        df_previsao_silver.write
        .format("delta")
        .mode("overwrite")
        .saveAsTable(destino)
    )

    print("Tabela Silver de previsão criada!")
    print("Registros:", spark.table(destino).count())


# COMMAND ----------


from pyspark.sql import functions as F

tabelas_lancamentos = [
    f"flancamento{filial}_ano{ano}"
    for ano in range(1, 4)
    for filial in range(1, 4)
]

inventario = []

for nome in tabelas_lancamentos:
    df = spark.table(f"workspace.bronze.{nome}")

    inventario.append((
        nome,
        df.count(),
        ", ".join(df.columns)
    ))

display(
    spark.createDataFrame(
        inventario,
        ["Tabela", "Registros", "Colunas"]
    )
)


# COMMAND ----------


from functools import reduce
from pyspark.sql import functions as F

campos_obrigatorios = {
    "competencia_data",
    "planocontas_id",
    "valor",
    "_aba_origem"
}

dataframes = []
total_bronze = 0

for nome in tabelas_lancamentos:
    df = spark.table(f"workspace.bronze.{nome}")

    if not campos_obrigatorios.issubset(set(df.columns)):
        raise ValueError(f"Colunas obrigatórias ausentes: {nome}")

    total_bronze += df.count()

    df_tratado = (
        df
        .withColumn(
            "competencia_data",
            F.to_date(F.try_to_timestamp("competencia_data"))
        )
        .withColumn(
            "planocontas_id",
            F.trim("planocontas_id")
        )
        .withColumn(
            "valor",
            F.expr("try_cast(trim(valor) AS DECIMAL(18,2))")
        )
        .withColumn(
            "_tabela_origem",
            F.lit(nome)
        )
    )

    dataframes.append(df_tratado)

df_lancamentos = reduce(
    lambda a, b: a.unionByName(b),
    dataframes
)

df_erros_lancamentos = df_lancamentos.filter(
    F.col("competencia_data").isNull()
    | F.col("planocontas_id").isNull()
    | (F.col("planocontas_id") == "")
    | F.col("valor").isNull()
)

print("Registros Bronze:", total_bronze)
print("Registros consolidados:", df_lancamentos.count())
print("Registros inválidos:", df_erros_lancamentos.count())

display(df_lancamentos.limit(10))


# COMMAND ----------


resumo_lancamentos = df_lancamentos.agg(
    F.count("*").alias("total_registros"),
    F.sum("valor").alias("valor_total"),
    F.min("competencia_data").alias("data_inicial"),
    F.max("competencia_data").alias("data_final"),
    F.countDistinct("planocontas_id").alias("contas_distintas")
)

display(resumo_lancamentos)

display(
    df_lancamentos.groupBy("_tabela_origem")
    .agg(
        F.count("*").alias("registros"),
        F.sum("valor").alias("valor_total")
    )
    .orderBy("_tabela_origem")
)


# COMMAND ----------


destino = "workspace.silver.flancamentos"

qtd_erros = df_erros_lancamentos.count()
qtd_final = df_lancamentos.count()

if qtd_erros > 0:
    print(f"Gravação cancelada: {qtd_erros} registros inválidos.")
    display(df_erros_lancamentos.limit(20))

elif qtd_final != total_bronze:
    print("Gravação cancelada: divergência na quantidade.")

elif spark.catalog.tableExists(destino):
    print("Tabela já existe. Nenhum dado foi substituído.")

else:
    (
        df_lancamentos.write
        .format("delta")
        .mode("overwrite")
        .saveAsTable(destino)
    )

    print("Tabela Silver de lançamentos criada!")
    print("Registros:", spark.table(destino).count())


# COMMAND ----------


df_contas = spark.table(
    "workspace.bronze.dplanoconta"
)

df_dre = spark.table(
    "workspace.bronze.destruturadre"
)

print("=== PLANO DE CONTAS ===")
df_contas.printSchema()
display(df_contas.limit(15))

print("=== ESTRUTURA DA DRE ===")
df_dre.printSchema()
display(df_dre.limit(20))


# COMMAND ----------


from pyspark.sql import functions as F

contas = (
    df_contas
    .select(
        F.trim(F.col("id")).alias("id_conta")
    )
    .distinct()
)

fontes = [
    "flancamentos",
    "forcamento",
    "fprevisao"
]

for nome in fontes:
    dados = spark.table(
        f"workspace.silver.{nome}"
    )

    sem_cadastro = (
        dados
        .select(
            F.trim("planocontas_id").alias("id_conta")
        )
        .distinct()
        .join(
            contas,
            on="id_conta",
            how="left_anti"
        )
    )

    print(f"\nFonte: {nome}")
    print("Contas sem cadastro:", sem_cadastro.count())

    display(sem_cadastro.limit(20))


# COMMAND ----------


display(
    df_dre
    .groupBy("empresa")
    .agg(
        F.count("*").alias("linhas_dre"),
        F.countDistinct("id").alias("ids_distintos")
    )
    .orderBy("empresa")
)

display(
    df_contas.select(
        "id",
        "descricao1",
        "descricao2",
        "mascaradre_id"
    ).limit(30)
)


# COMMAND ----------


# Verificar colunas disponíveis
print("Colunas do plano de contas:")
print(df_contas.columns)

# Selecionar somente campos existentes
campos = [
    "id",
    "descricao1",
    "descricao2",
    "mascaradre_id",
    "tipolancamento"
]

campos_validos = [
    c for c in campos
    if c in df_contas.columns
]

display(
    df_contas.select(*campos_validos)
    .limit(30)
)


# COMMAND ----------


from pyspark.sql import functions as F

df_contas_silver = (
    df_contas
    .withColumn("id", F.trim("id"))
    .withColumn("mascaradre_id", F.trim("mascaradre_id"))
    .withColumn("descricao1", F.trim("descricao1"))
    .withColumn("descricao2", F.trim("descricao2"))
    .withColumn(
        "index",
        F.expr("try_cast(trim(`index`) AS INT)")
    )
    .withColumn(
        "detalharn2",
        F.expr("try_cast(trim(detalharn2) AS INT)")
    )
    .withColumn(
        "tipolancamento",
        F.expr("try_cast(trim(tipolancamento) AS INT)")
    )
)

display(df_contas_silver.limit(15))


# COMMAND ----------


from pyspark.sql import functions as F

# Ler novamente a tabela original
df_contas = spark.table(
    "workspace.bronze.dplanoconta"
)

# Remover espaços dos nomes das colunas
df_contas = df_contas.toDF(
    *[coluna.strip() for coluna in df_contas.columns]
)

print("Colunas corrigidas:")
print(df_contas.columns)

display(df_contas.limit(5))


# COMMAND ----------


from pyspark.sql import functions as F

# 1. Ler novamente a tabela Bronze
df_contas_original = spark.table(
    "workspace.bronze.dplanoconta"
)

# 2. Normalizar TODOS os nomes de colunas
nomes_originais = df_contas_original.columns
nomes_corrigidos = [nome.strip() for nome in nomes_originais]

print("Colunas originais:")
print([repr(nome) for nome in nomes_originais])

print("\nColunas corrigidas:")
print([repr(nome) for nome in nomes_corrigidos])

# Garantir que não existam nomes duplicados
if len(nomes_corrigidos) != len(set(nomes_corrigidos)):
    raise ValueError(
        "Existem nomes de colunas duplicados após remover espaços."
    )

df_contas = df_contas_original.toDF(*nomes_corrigidos)

# 3. Validar existência dos campos
campos_obrigatorios = [
    "id",
    "index",
    "descricao1",
    "descricao2",
    "detalharn2",
    "mascaradre_id",
    "tipolancamento"
]

faltantes = [
    campo for campo in campos_obrigatorios
    if campo not in df_contas.columns
]

if faltantes:
    raise ValueError(f"Colunas não encontradas: {faltantes}")

# 4. Transformar os dados
df_contas_silver = (
    df_contas
    .withColumn("id", F.trim(F.col("id")))
    .withColumn("descricao1", F.trim(F.col("descricao1")))
    .withColumn("descricao2", F.trim(F.col("descricao2")))
    .withColumn(
        "mascaradre_id",
        F.trim(F.col("mascaradre_id"))
    )
    .withColumn(
        "index",
        F.expr("try_cast(trim(`index`) AS INT)")
    )
    .withColumn(
        "detalharn2",
        F.expr("try_cast(trim(detalharn2) AS INT)")
    )
    .withColumn(
        "tipolancamento",
        F.expr("try_cast(trim(tipolancamento) AS INT)")
    )
)

# 5. Exibir resultado
print("\nRegistros:", df_contas_silver.count())

df_contas_silver.printSchema()

display(df_contas_silver.limit(15))


# COMMAND ----------


from pyspark.sql import functions as F

# Ler a tabela original
df_contas = spark.table(
    "workspace.bronze.dplanoconta"
)

# Remover espaços e aspas externas dos nomes
nomes = [
    c.strip().strip("'\"").strip()
    for c in df_contas.columns
]

if len(nomes) != len(set(nomes)):
    raise ValueError("Nomes duplicados após normalização")

df_contas = df_contas.toDF(*nomes)

# Converter e padronizar os campos
df_contas_silver = (
    df_contas
    .withColumn("id", F.trim(F.col("id")))
    .withColumn(
        "descricaon1",
        F.trim(F.col("descricaon1"))
    )
    .withColumn(
        "descricaon2",
        F.trim(F.col("descricaon2"))
    )
    .withColumn(
        "mascaradre_id",
        F.trim(F.col("mascaradre_id"))
    )
    .withColumn(
        "index",
        F.expr("try_cast(trim(`index`) AS INT)")
    )
    .withColumn(
        "detalharn2",
        F.expr("try_cast(trim(detalharn2) AS INT)")
    )
    .withColumn(
        "tipolancamento",
        F.expr("try_cast(trim(tipolancamento) AS INT)")
    )
)

print("Total de registros:", df_contas_silver.count())

df_contas_silver.printSchema()

display(df_contas_silver.limit(15))


# COMMAND ----------


from pyspark.sql import functions as F

# Ler novamente a estrutura DRE da Bronze
df_dre = spark.table(
    "workspace.bronze.destruturadre"
)

# Padronizar nomes das colunas
nomes = [
    c.strip().strip("'\"").strip()
    for c in df_dre.columns
]

if len(nomes) != len(set(nomes)):
    raise ValueError("Colunas duplicadas na DRE")

df_dre = df_dre.toDF(*nomes)

# Converter os campos
df_dre_silver = (
    df_dre
    .withColumn("id", F.trim(F.col("id")))
    .withColumn(
        "contagerencial",
        F.trim(F.col("contagerencial"))
    )
    .withColumn(
        "empresa",
        F.trim(F.col("empresa"))
    )
    .withColumn(
        "index",
        F.expr("try_cast(trim(`index`) AS INT)")
    )
    .withColumn(
        "subtotal",
        F.expr("try_cast(trim(subtotal) AS INT)")
    )
)

print("Total de registros:", df_dre_silver.count())

df_dre_silver.printSchema()

display(
    df_dre_silver.orderBy("empresa", "index")
)


# COMMAND ----------


from pyspark.sql import functions as F

# Validar plano de contas
erros_contas = df_contas_silver.filter(
    F.col("id").isNull()
    | (F.col("id") == "")
    | F.col("descricaon1").isNull()
    | F.col("mascaradre_id").isNull()
    | (F.col("mascaradre_id") == "")
    | F.col("index").isNull()
    | F.col("detalharn2").isNull()
    | F.col("tipolancamento").isNull()
)

# Validar estrutura da DRE
erros_dre = df_dre_silver.filter(
    F.col("id").isNull()
    | (F.col("id") == "")
    | F.col("contagerencial").isNull()
    | F.col("empresa").isNull()
    | F.col("index").isNull()
    | F.col("subtotal").isNull()
)

# Verificar IDs duplicados
duplicados_contas = (
    df_contas_silver.groupBy("id")
    .count()
    .filter(F.col("count") > 1)
)

duplicados_dre = (
    df_dre_silver.groupBy("id")
    .count()
    .filter(F.col("count") > 1)
)

print("=== VALIDAÇÃO SILVER ===")
print("Contas:", df_contas_silver.count())
print("Erros contas:", erros_contas.count())
print("IDs duplicados contas:", duplicados_contas.count())

print("Linhas DRE:", df_dre_silver.count())
print("Erros DRE:", erros_dre.count())
print("IDs duplicados DRE:", duplicados_dre.count())

if erros_contas.count() > 0:
    display(erros_contas.limit(20))

if erros_dre.count() > 0:
    display(erros_dre.limit(20))

if duplicados_contas.count() > 0:
    display(duplicados_contas)

if duplicados_dre.count() > 0:
    display(duplicados_dre)


# COMMAND ----------


tabelas = [
    (
        "workspace.silver.dplanoconta",
        df_contas_silver
    ),
    (
        "workspace.silver.destruturadre",
        df_dre_silver
    )
]

# Impedir gravação de dados inconsistentes
total_erros = (
    erros_contas.count()
    + erros_dre.count()
    + duplicados_contas.count()
    + duplicados_dre.count()
)

if total_erros > 0:
    raise ValueError(
        f"Gravação cancelada: {total_erros} "
        "problemas identificados."
    )

for destino, dataframe in tabelas:

    if spark.catalog.tableExists(destino):
        print(f"Tabela existente: {destino}")
        print("Nenhuma alteração realizada.")

    else:
        (
            dataframe.write
            .format("delta")
            .mode("overwrite")
            .saveAsTable(destino)
        )

        print(f"Tabela criada: {destino}")
        print(
            "Registros gravados:",
            spark.table(destino).count()
        )


# COMMAND ----------


from pyspark.sql import functions as F

# Máscaras utilizadas pelo plano de contas
mascaras_contas = (
    df_contas_silver
    .select(
        F.col("mascaradre_id").alias("id_dre")
    )
    .distinct()
)

# Identificadores existentes na DRE
mascaras_dre = (
    df_dre_silver
    .select(
        F.col("id").alias("id_dre")
    )
    .distinct()
)

# Localizar máscaras sem correspondência
contas_sem_dre = mascaras_contas.join(
    mascaras_dre,
    on="id_dre",
    how="left_anti"
)

print(
    "Máscaras sem correspondência:",
    contas_sem_dre.count()
)

display(contas_sem_dre)


# COMMAND ----------


nomes = [
    "forcamento",
    "fprevisao",
    "flancamentos",
    "dplanoconta",
    "destruturadre"
]

resultado = []

for nome in nomes:
    tabela = f"workspace.silver.{nome}"

    if spark.catalog.tableExists(tabela):
        registros = spark.table(tabela).count()
        status = "OK"
    else:
        registros = None
        status = "AUSENTE"

    resultado.append((nome, registros, status))

display(
    spark.createDataFrame(
        resultado,
        ["Tabela", "Registros", "Status"]
    )
)
