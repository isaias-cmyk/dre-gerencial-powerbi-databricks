# DRE AI — ask the P&L in plain Portuguese

*Versão em português: [README.pt-BR.md](README.pt-BR.md)*

A question-answering assistant for the management P&L (DRE) of the [Power BI + Databricks project](../README.md). You ask "Which branch had the worst net revenue variance in 2022?" and get an answer with exact figures, the table and chart behind it, and the SQL that produced it.

The design rule: **the language model never does the math.** A local LLM (Qwen3 8B on Ollama) only picks one of six fixed, tested queries. Numbers come from SQL on the Databricks gold views and from the same financial rules validated in the Power BI model, and the answer text is assembled from those numbers by rules.

Everything is free: Databricks Free Edition, Ollama running locally, open-source Python libraries, and an optional demo on Streamlit Community Cloud.

![DRE AI demo](../docs/img/dre-ai/dre-ai-demo.gif)

*Qwen3 8B reads "LAJIDA" (the Portuguese acronym for EBITDA) and the forecast scenario; EBITDA is calculated by the CVM standard and compared over the same months.*

**Live demo:** [dre-ai-xpbucks.streamlit.app](https://dre-ai-xpbucks.streamlit.app) — demo mode on Streamlit Community Cloud (snapshot data, keyword interpreter, no LLM in the cloud; try the suggested questions).

## Highlights

- **Closed tool catalogue:** six read-only queries (period P&L, scenario comparison, monthly trend, branch ranking, account variances, data coverage). The LLM fills a Pydantic `Intencao`; it cannot write SQL.
- **Rules override the model:** period, branch, P&L line and scenario mentioned in the question are extracted by rules and take precedence over what the model filled in.
- **Same financial rules as the Power BI model:** comparable period (only months in which every selected branch has Actuals), favourable/unfavourable by P&L sign with a R$ 0.01 tolerance, budget achievement only for revenue lines, NULL Actuals kept as missing (never zero), subtotals read from the view (the 13 lines are never summed).
- **Traceable answers:** every answer shows the tool, its arguments, the comparable period, the table, a chart and the exact SQL with parameters.
- **Demo mode without Databricks or Ollama:** a Parquet snapshot (95 KB, checked by SHA-256) proven identical to Databricks for all six tools; without Ollama a keyword interpreter takes over (with known limits, below).
- **EBITDA and EBIT by the CVM standard:** the view has no values on these lines; the assistant calculates them per branch and month exactly like the homologated DAX measures (EBITDA = Contribution Margin + Operating Expenses + Other Income and Expenses; EBIT = EBITDA + Depreciation and Amortisation) and checks them against the Power BI control totals.
- **Refusals:** off-topic questions and prompt injection are refused; out-of-range periods get a clarification.

## How it works

```mermaid
flowchart LR
    Q[Question] --> I["Interpretation<br/>Qwen3 8B via Ollama<br/>(or keywords in the demo)"]
    I --> X["Rule-based extraction<br/>period · branch · line · scenario<br/>(overrides the model)"]
    X --> V["Pydantic validation<br/>Intencao → Filtros"]
    V --> T["Fixed query (1 of 6)<br/>read-only SQL"]
    T --> D[("Databricks gold views<br/>or Parquet snapshot")]
    D --> F["Financial rules<br/>EBITDA/EBIT (CVM) · comparable period · variance · status"]
    F --> N["Answer text by rules<br/>exact figures"]
    N --> UI["Streamlit<br/>text · table · chart · SQL"]
```

| Module | Role |
| --- | --- |
| `config.py`, `db.py` | Settings from `.env`; read-only Databricks connection (OAuth via CLI profile, no token in the project); rejects anything that is not a single `SELECT`/`WITH` |
| `schemas.py`, `resultados.py` | Pydantic contracts: periods, filters, P&L lines and every tool result with traceability (sources, SQL, parameters) |
| `repositorio.py`, `ferramentas.py`, `regras.py` | Fixed SQL and the six tools; EBITDA/EBIT (CVM), comparable period, variance, status and achievement |
| `intencao.py`, `extracao.py` | The LLM's structured output and rule-based extraction that overrides it |
| `agente.py`, `narrativa.py`, `guardas.py` | LangChain + Ollama orchestration; rule-based answer text; guards for the optional LLM-written text |
| `snapshot.py`, `interpretacao_regras.py` | Demo mode: verified snapshot and keyword interpreter |
| `apresentacao.py`, `app.py` | Tables and charts; Streamlit interface |

## Screenshots

| Chat with data and SQL | P&L comparison |
| --- | --- |
| ![Chat](../docs/img/dre-ai/chat.png) | ![P&L](../docs/img/dre-ai/dre.png) |
| **Trend and branches** | **Account variances** |
| ![Trend](../docs/img/dre-ai/evolucao.png) | ![Accounts](../docs/img/dre-ai/contas.png) |

## Evaluation

Real Databricks, Qwen3 8B on CPU (Intel i7-1165G7, no GPU). Details and raw results in [docs/validacoes.md](../docs/validacoes.md) and [docs/evidencias/dre-ai-avaliacao-20261209/](../docs/evidencias/dre-ai-avaliacao-20261209/).

| Test | Result |
| --- | --- |
| Routing, 33 questions (comparisons, P&L, trend, ranking, accounts, coverage, EBITDA/EBIT, refusals) | **33/33** |
| Routing, 10 unseen paraphrases (never used for tuning) — Qwen3 8B | **10/10** |
| Same 10 paraphrases — keyword interpreter (demo fallback) | 4/10 |
| Answer time (rule-based text), median / max | 15.7 s / 21.5 s |
| Automated tests (offline + integration with Databricks) | 209/209 |

**Why the answer text is written by rules, not by the LLM.** In the first evaluation the model wrote the text itself: about 10 of 27 answers were factually wrong even after a numeric guard (flipped percentage signs, "favourable" invented for a worse-than-budget result, a value attributed to the wrong month). Since then the LLM only interprets the question. An LLM-written mode is still available (`redacao="modelo"`) behind guards for numbers, signs and status words; in the last run the guards rejected 9 of 27 texts, which were replaced by the rule-based text.

## Running it

Requirements: Python 3.11+, Windows/macOS/Linux.

```powershell
cd dre-ai
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m streamlit run app.py
```

- **Demo mode** (default): works right away from `dados/snapshot/`.
- **Natural-language questions with the LLM:** install [Ollama](https://ollama.com) and run `ollama pull qwen3:8b`; the app detects it.
- **Live Databricks:** copy `.env.example` to `.env`, set the Databricks CLI profile (`databricks auth login`) and the SQL Warehouse HTTP path. Regenerate the snapshot with `python scripts/gerar_snapshot.py`.
- **Tests:** `pytest -m "not integracao"` (offline, no Databricks or Ollama) or `pytest` (all; needs Databricks).
- **Free hosting (demo):** on [Streamlit Community Cloud](https://streamlit.io/cloud), point a new app to `dre-ai/app.py`; `dre-ai/requirements.txt` holds only the demo dependencies. Without Ollama in the cloud, questions go through the keyword interpreter.

## Limitations

- **EBITDA and EBIT follow the CVM standard** adopted in the Power BI model ([docs/plano-ebitda-ebit.md](../docs/plano-ebitda-ebit.md)); another definition (for example, with financial result above EBIT) would need a new sign-off.
- **Keyword interpreter is limited:** it got 4/10 on unseen paraphrases. In the hosted demo, prefer the suggested questions or similar wording.
- **Compound questions** ("compare 2022 and 2023") are not split into several queries.
- **CPU-only LLM:** 13–50 s per question on the test machine.
- **Snapshot is a picture:** changes in Databricks only reach the demo after regenerating it.
- Fictional teaching data: Actuals until 2023-05; Budget and Forecast until 2023-12.

## How it was built

Built with the help of AI coding assistants (code, tests and documentation). I defined the scope, the financial rules and the design decisions, and reviewed the results; every figure was checked against independent SQL in Databricks. Phase plan: [docs/plano-dre-ai.md](../docs/plano-dre-ai.md); change log: [docs/alteracoes.md](../docs/alteracoes.md).
