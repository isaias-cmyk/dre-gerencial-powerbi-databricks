# Databricks notebooks — bronze, silver and gold layers

Source of the Databricks notebooks that build the data consumed by the Power BI model. They were exported from the workspace in `SOURCE` format (`databricks workspace export --format SOURCE`) and can be imported back with **Workspace → Import**. Comments and identifiers are in Portuguese.

| Notebook | Layer | What it does |
| --- | --- | --- |
| [00_Primeiro_Contato.py](00_Primeiro_Contato.py) | setup | Creates the `workspace.bronze`, `workspace.silver` and `workspace.gold` schemas and checks the Unity Catalog volume that holds the source workbook. |
| [01_Ingestao_Excel.py](01_Ingestao_Excel.py) | bronze | Reads every sheet of `BaseDados.xlsx` from the volume (pandas + openpyxl), keeps the source sheet name as lineage and writes one managed Delta table per sheet with `saveAsTable`. Ends with a row-count check against the workbook. |
| [03_Silver.py](03_Silver.py) | silver | Types and cleans the bronze tables (dates, account codes as text, `DECIMAL(18,2)` values) and consolidates the 9 ledger tables (3 branches × 3 years) into `silver.flancamentos` with `unionByName`, keeping `_tabela_origem`. Writes are cancelled if any row fails the mandatory-field checks. |
| [04_Gold.py](04_Gold.py) | gold | Builds the star schema: `dim_filial`, `dim_conta`, `dim_dre`, `dim_calendario`, `fato_lancamentos`, `fato_orcamento` and `fato_previsao`. |
| [05_Validacao_DRE.py](05_Validacao_DRE.py) | gold / validation | Profiles the gold layer (account signs, accounts mapped to each P&L line, totals) and creates the views `vw_dre_provisoria`, `vw_financeiro_comparativo` and `vw_dre_comparativo` (Actual × Budget × Forecast), the last one read by Power BI. |

Notes:

- The notebooks were run interactively in the workspace. They are not orchestrated as a job and there is no scheduled refresh.
- Tables live in the `workspace` catalog; adjust the names if you use another catalog.
- The source workbook is a fictional teaching dataset and is not included in this repository.
- No hosts, tokens or credentials are stored in these files.
