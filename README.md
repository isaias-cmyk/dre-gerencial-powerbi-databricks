# Management P&L — Power BI on Databricks

*Versão em português: [README.pt-BR.md](README.pt-BR.md)*

A management **profit and loss (P&L / DRE)** report comparing Actual, Budget and Forecast for three branches. The data is built in Databricks as bronze, silver and gold layers on Unity Catalog, and the report is a Power BI project in PBIP format (TMDL model + PBIR report), so every change is versioned as text. Portfolio and study project on a fictional teaching dataset (`DIDATICA-1.0`).

## Highlights

- **Medallion pipeline in Databricks:** Excel source → bronze (one Delta table per sheet, with lineage) → silver (typed, validated, 9 ledger tables consolidated into one) → gold star schema and an Actual × Budget × Forecast view. Notebook source in [databricks/](databricks/).
- **Comparable period:** variances only use months in which every selected branch has Actuals, so a filter that reaches months without Actuals returns blank instead of a false variance.
- **Reconciled against the source:** each batch of DAX measures was checked against independent SQL in Databricks with a R$ 0.01 tolerance, keeping BLANK and NULL distinct from zero (see [docs/homologacao-fase5.md](docs/homologacao-fase5.md)).
- **Drill-down by account:** P&L line → group → account, with accounting sign and the same comparable-period rule.
- **Accessibility:** alt text on every visual, defined tab order and slicers synced across pages.
- **DRE AI:** a natural-language assistant over the same gold views (LangChain + local Qwen3 8B on Ollama, Pydantic, Streamlit). The LLM only picks one of six fixed queries; figures come from SQL and the validated rules. See [below](#dre-ai--ask-the-pl-in-plain-portuguese).

## Screenshots

| Executive | P&L |
| --- | --- |
| ![Executive overview](docs/img/01-executiva.png) | ![P&L](docs/img/02-dre.png) |
| **Branches** | **Revenue** |
| ![Branches](docs/img/03-filiais.png) | ![Revenue](docs/img/04-receitas.png) |
| **Expenses** | |
| ![Expenses](docs/img/05-despesas.png) | |

## Pages

| Page | Content |
| --- | --- |
| Executive | Cards for Net Revenue, Contribution Margin and Net Income (Actual, Budget, variances, budget achievement); monthly Net Revenue; waterfall of the Net Income variance by P&L line |
| P&L (DRE) | Matrix of P&L lines with Actual, Budget, Forecast, variances in R$ and %, and colour-coded status; EBITDA and EBIT cards |
| Branches | Net Revenue, Margin and Net Income by branch; revenue variance and impact on Net Income by branch |
| Revenue | Gross Revenue and Deductions by group and account; variance by account |
| Expenses | Costs, operating expenses, financial result, depreciation, other items and income tax by group and account; variance by account |

The report itself is in Portuguese (pt-BR).

## Architecture

```text
Excel workbook (Unity Catalog volume)
  └─► bronze  one Delta table per sheet + _aba_origem         databricks/01_Ingestao_Excel.py
       └─► silver  typed and validated; 9 ledger tables → 1    databricks/03_Silver.py
            └─► gold  star schema + comparison views          databricks/04_Gold.py, 05_Validacao_DRE.py

Databricks (workspace.gold)                Power BI (Import, native Databricks connector)
  fato_lancamentos  ─┐                      dim_calendario (date table)
  fato_orcamento    ─┼─► vw_dre_comparativo ─► dim_filial
  fato_previsao     ─┘                      dim_conta (P&L line, group, account)
  dim_conta, dim_dre, dim_filial            _ConfigCobertura (months with Actuals)
                                            _Medidas (87 measures)
```

- Star schema with single-direction relationships; auto date/time off; implicit measures discouraged.
- `_ConfigCobertura` records, per branch and scenario, which months are covered; it drives the comparable-period rule.

### Measures (`_Medidas` table)

| Folder | Content |
| --- | --- |
| DRE\Bases e linhas | Actual, Budget and Forecast per P&L line |
| DRE\Comparabilidade | Comparable values, branch-month pairs and filter status |
| DRE\Desvios | Actual vs Budget / Forecast variance in R$ and % |
| DRE\Desempenho | Impact on Net Income, status (Favourable / On target / Unfavourable) and budget achievement |
| DRE\Formatação | Status colours (hidden, used in conditional formatting) |
| DRE\EBITDA e EBIT | EBITDA and EBIT (Brazilian CVM standard) with comparables, variances and status |
| Contas | The same metrics per account |

Conventions: revenue positive and costs negative (P&L sign); a positive variance is better than the reference; "On target" when |variance| ≤ R$ 0.01.

## DRE AI — ask the P&L in plain Portuguese

![DRE AI demo](docs/img/dre-ai/dre-ai-demo.gif)

**Live demo:** [dre-ai-xpbucks.streamlit.app](https://dre-ai-xpbucks.streamlit.app)

A Streamlit assistant in [dre-ai/](dre-ai/README.md): ask "Which branch had the worst net revenue variance in 2022?" and get exact figures, the table, a chart and the SQL used. A local LLM (Qwen3 8B via Ollama and LangChain) only chooses one of six read-only queries; period, branch and P&L line are extracted by rules, results follow the comparable-period and status rules of the Power BI model, and the answer text is assembled by rules. Routing 33/33 on the evaluation set and 10/10 on unseen paraphrases; demo mode runs from a verified Parquet snapshot without Databricks or Ollama. All free (Databricks Free Edition, Ollama, open-source libraries).

## Validation

| Test | Result |
| --- | --- |
| Base measures × independent SQL (branch × month × 11 lines × 3 scenarios) | 9/9 identical sets |
| Comparables, variances, impact, status and achievement × SQL (5 groups × 7 filters × 3 lines) | 1,260/1,260 |
| Regression of the P&L measures after optimisation | 53,300/53,300 cells |
| Account-level measures × Databricks | 9/9 sets (3,741 cells per scenario) |
| EBITDA and EBIT × SQL (5 groups × 7 filters) | 665/665 |

Control totals (consolidated Actual, full period): Net Revenue R$ 146,417,811.17; Contribution Margin R$ 52,828,995.11; EBITDA R$ 6,475,368.38; EBIT R$ 6,188,060.91; Net Income R$ 5,038,227.39.

## How to open

1. Recent Power BI Desktop with PBIP support.
2. Open `DRE Moderno - Databricks2.pbip`.
3. To refresh: Home → Transform data → Edit parameters, set `DatabricksHost` (e.g. `your-workspace.cloud.databricks.com`) and `DatabricksHttpPath` (the SQL Warehouse HTTP path), refresh and sign in with your own credentials (OAuth or personal access token). The repository contains no credentials.
4. To rebuild the data, import the notebooks in [databricks/](databricks/) into a workspace, upload the source workbook to the volume and run them in order.

## Repository structure

```text
DRE Moderno - Databricks2.pbip
DRE Moderno - Databricks2.SemanticModel/   semantic model (TMDL)
DRE Moderno - Databricks2.Report/          report (PBIR)
databricks/                                bronze, silver and gold notebooks
docs/                                      plans, validations, evidence and sign-off (Portuguese)
docs/dev-log/                              working rules and phase plan used during development
dre-ai/                                    DRE AI assistant: Python package, Streamlit app, tests, snapshot
```

## Limitations

- Fictional teaching data: Actuals until 2023-05; Budget and Forecast until 2023-12.
- Model culture en-US (number formats defined in the measures).
- EBITDA and EBIT are not provided by the source; they are DAX measures following the CVM standard: EBITDA = Contribution Margin + Operating Expenses + Other Income and Expenses; EBIT = EBITDA + Depreciation and Amortisation.
- The Databricks notebooks run interactively; there is no scheduled job or automated refresh.

## How it was built

I built this project with the help of AI coding assistants for generating TMDL/PBIR code, DAX, SQL and test scripts. I defined the business rules and modelling decisions, and I reviewed and validated the results in Power BI Desktop and Databricks. The working rules given to the assistants and the phase plan are kept in [docs/dev-log/](docs/dev-log/) for transparency.

## Author

**Isaias Oliveira** · [LinkedIn](https://www.linkedin.com/in/isaias-oliveira-a4086558/)

## License

Code and documentation under the [MIT License](LICENSE). Fictional data (teaching dataset).
