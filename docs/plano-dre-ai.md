# Plano — DRE AI (assistente inteligente sobre a DRE Gerencial)

Data: 09/12/2026. Estado: **Fases 1 a 5 concluídas (209/209 testes; roteamento 33/33 e 10/10 em paráfrases inéditas). Demo publicada em https://dre-ai-xpbucks.streamlit.app. EBITDA/EBIT liberados pelo padrão CVM (decisão de 09/12/2026).**
Base: este repositório (`main` @ `eefa111`), PBIP `DRE Moderno - Databricks2`, Databricks Free Edition `workspace.gold`.

## 1. Objetivo

Assistente em português que responde perguntas sobre a DRE da XPBucks ("qual filial mais desviou do orçamento em 2022?", "explique a queda da margem em março/2023") com números rastreáveis até o Databricks e as mesmas regras já homologadas no Power BI. Projeto de portfólio, custo zero.

## 2. Stack (toda gratuita)

| Camada | Tecnologia | Uso |
| --- | --- | --- |
| Dados | Databricks Free Edition, SQL Warehouse serverless | Views ajustadas `vw_dre_comparativo` e `vw_financeiro_comparativo`, somente leitura |
| Acesso | Python 3.11 + `databricks-sql-connector` + `databricks-sdk` (perfil `bi-free`) | Consultas parametrizadas e cache local em Parquet |
| Contratos | Pydantic v2 | Filtros de entrada, linhas da DRE, respostas e validação de regras |
| IA | LangChain + `langchain-ollama`, modelo `qwen3:8b` local, `think=False` | Interpreta a pergunta, escolhe a ferramenta e redige a explicação |
| Interface | Streamlit | Chat, DRE interativa e painel de desvios |
| BI | Power BI (PBIP existente) | Painel analítico; **não será alterado** |

Hardware verificado: 40 GB RAM, i7-1165G7 (4 núcleos), GPU integrada Iris Xe, sem CUDA. O Qwen3 8B roda em CPU (≈ 5 GB, poucas palavras por segundo). Por isso a IA não escreve SQL livre.

## 3. Princípio de segurança financeira

**O modelo nunca calcula nem inventa números.**

1. A IA converte a pergunta num objeto Pydantic (`ferramenta` + filtros). Se for inválido, a resposta é recusada com explicação.
2. A ferramenta executa SQL **fixo e versionado**, com parâmetros validados (filial, período, cenário, linha DRE).
3. O resultado volta como objeto Pydantic tipado; a IA só redige o texto sobre esses valores.
4. Toda resposta mostra a tabela de origem, o período comparável usado e a consulta executada.

## 4. Ferramentas previstas (catálogo fechado)

| Ferramenta | Fonte | Regra principal |
| --- | --- | --- |
| `cobertura_dados` | `vw_dre_comparativo` | Informa períodos disponíveis por cenário e filial |
| `dre_periodo` | `vw_dre_comparativo` | Retorna as linhas da DRE **por posição**, sem somar as 13 linhas |
| `comparar_cenarios` | `vw_dre_comparativo` | Realizado × Orçado/Previsto só em pares filial-competência com realizado (período comparável) |
| `evolucao_mensal` | `vw_dre_comparativo` | Série de uma linha DRE; `NULL` permanece ausente |
| `ranking_filiais` | `vw_dre_comparativo` | Mesma regra comparável por filial |
| `maiores_desvios_conta` | `vw_financeiro_comparativo` | Top N contas por desvio, com natureza favorável/desfavorável |

`vw_dre_provisoria` não tem `cod_filial`; será usada apenas em teste de conferência, não pelo assistente. As tabelas `*_lab` do schema são ignoradas.

## 5. Regras herdadas (AGENTS.md e homologação Fase 5)

- Valores já ajustados das views; não reaplicar `tipolancamento`.
- Não somar as 13 linhas; subtotais vêm da própria linha.
- `NULL` de realizado não vira zero.
- Realizado jan/2021–mai/2023; Orçamento/Previsão jan/2021–dez/2023; comparações só em períodos equivalentes.
- Desvio favorável/desfavorável conforme a natureza da linha, replicando a lógica das medidas `DRE | Classificação x Orçado`.
- Tolerância de R$ 0,01 nas conciliações.
- **EBITDA/EBIT:** há divergência documental. `docs/homologacao-fase5.md` registra homologação pelo padrão CVM como medidas DAX; o AGENTS.md do projeto original pede manter sem cálculo. Decisão de 09/12/2026: o assistente calcula EBITDA/EBIT pelo padrão CVM, igual às medidas DAX ([regras-financeiras.md](regras-financeiras.md)).

## 6. Estrutura proposta

```
dre-ai/
  pyproject.toml            dependências fixadas
  .env.example              perfil, warehouse, modelo (sem segredos)
  src/dre_ai/
    config.py               pydantic-settings
    db.py                   conexão somente leitura + cache Parquet
    consultas/*.sql         SQL fixo por ferramenta
    schemas.py              modelos Pydantic de entrada e saída
    regras.py               período comparável, natureza do desvio, guarda de NULL
    ferramentas.py          funções do catálogo
    agente.py               LangChain + ChatOllama
  app/streamlit_app.py      interface
  tests/                    pytest: controles, regras, guardrails, avaliação de perguntas
```

## 7. Fases

| Fase | Entrega | Critério de aceite |
| --- | --- | --- |
| 1 | Ambiente, conexão, schemas e testes de controle | Linha 13 = R$ 5.038.227,39 / 6.622.493,82 / 6.157.931,19; controles C01 da Fase 5 conferidos |
| 2 | Catálogo de consultas + regras | Testes de período comparável, NULL e natureza; conciliação com valores homologados no Power BI |
| 3 | Agente LangChain + Ollama | ≥ 30 perguntas de avaliação: ferramenta correta, números idênticos ao SQL, recusa de EBITDA/EBIT e de perguntas fora do escopo |
| 4 | Streamlit | Chat com fonte e consulta visíveis; filtros de filial e período; modo demo com snapshot Parquet |
| 5 | Documentação e portfólio | README do DRE AI, diagrama, GIF/vídeo, limitações |

## 8. Impacto no projeto existente

- PBIP, TMDL e PBIR: **nenhuma alteração**.
- Databricks: somente leitura; nenhum objeto criado.
- Repositório: nova pasta `dre-ai/` e este documento, em branch `feature/dre-ai`.

## 9. Pré-requisitos e pendências

- SQL Warehouse ligado (estava parado em 09/12/2026; controles da linha 13 ainda não conferidos nesta rodada).
- Ollama instalado e `qwen3:8b` baixado.
- ~~Decisão sobre EBITDA/EBIT no assistente~~ — padrão CVM (09/12/2026).
- Streamlit Community Cloud não executa o Ollama: a versão pública, se houver, roda em modo demo (snapshot + respostas sem LLM ou gravadas); a versão completa roda localmente.
