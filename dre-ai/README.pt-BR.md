# DRE AI — pergunte à DRE em português

*English version: [README.md](README.md)*

Assistente de perguntas e respostas sobre a DRE gerencial do [projeto Power BI + Databricks](../README.pt-BR.md). Você pergunta "Qual filial teve o pior desvio na receita líquida em 2022?" e recebe a resposta com os valores exatos, a tabela e o gráfico que a sustentam e o SQL que a gerou.

A regra do desenho: **o modelo de linguagem nunca faz conta.** Um LLM local (Qwen3 8B no Ollama) só escolhe uma de seis consultas fixas e testadas. Os números vêm do SQL sobre as views gold do Databricks e das mesmas regras financeiras validadas no modelo Power BI, e o texto da resposta é montado por regras a partir desses números.

Tudo é gratuito: Databricks Free Edition, Ollama local, bibliotecas Python de código aberto e demonstração opcional no Streamlit Community Cloud.

![Demonstração do DRE AI](../docs/img/dre-ai/dre-ai-demo.gif)

*O Qwen3 8B entende "LAJIDA" (sigla em português de EBITDA) e o cenário previsto; o EBITDA é calculado pelo padrão CVM e comparado nos mesmos meses.*

**Demo online:** [dre-ai-xpbucks.streamlit.app](https://dre-ai-xpbucks.streamlit.app) — modo demonstração no Streamlit Community Cloud (dados do snapshot, interpretador por palavras-chave, sem LLM na nuvem; use as perguntas sugeridas).

## Destaques

- **Catálogo fechado de ferramentas:** seis consultas somente leitura (DRE do período, comparação de cenários, evolução mensal, ranking de filiais, desvios por conta, cobertura dos dados). O LLM preenche uma `Intencao` Pydantic; ele não escreve SQL.
- **As regras prevalecem sobre o modelo:** período, filial, linha da DRE e cenário citados na pergunta são extraídos por regras e substituem o que o modelo preencheu.
- **As mesmas regras financeiras do Power BI:** período comparável (só meses em que todas as filiais selecionadas têm realizado), favorável/desfavorável pelo sinal da DRE com tolerância de R$ 0,01, cumprimento só nas linhas de receita, realizado `NULL` mantido como ausente (nunca zero), subtotais lidos da view (as 13 linhas nunca são somadas).
- **Respostas rastreáveis:** cada resposta mostra a ferramenta, os argumentos, o período comparável, a tabela, um gráfico e o SQL exato com os parâmetros.
- **Modo demonstração sem Databricks nem Ollama:** snapshot Parquet (95 KB, conferido por SHA-256), comprovadamente idêntico ao Databricks nas seis ferramentas; sem Ollama, um interpretador por palavras-chave assume (com os limites descritos abaixo).
- **EBITDA e EBIT pelo padrão CVM:** a view não traz valores nessas linhas; o assistente os calcula por filial e mês com a mesma regra das medidas DAX homologadas (EBITDA = Margem de Contribuição + Despesas Operacionais + Outras Receitas e Despesas; EBIT = EBITDA + Depreciação e Amortização) e confere os totais de controle do Power BI.
- **Recusas:** assuntos fora da DRE e tentativas de injeção de instruções são recusados; período fora da base recebe um esclarecimento.

## Como funciona

```mermaid
flowchart LR
    Q[Pergunta] --> I["Interpretação<br/>Qwen3 8B via Ollama<br/>(ou palavras-chave na demo)"]
    I --> X["Extração por regras<br/>período · filial · linha · cenário<br/>(prevalece sobre o modelo)"]
    X --> V["Validação Pydantic<br/>Intencao → Filtros"]
    V --> T["Consulta fixa (1 de 6)<br/>SQL somente leitura"]
    T --> D[("Views gold do Databricks<br/>ou snapshot Parquet")]
    D --> F["Regras financeiras<br/>EBITDA/EBIT (CVM) · período comparável · desvio · avaliação"]
    F --> N["Texto por regras<br/>valores exatos"]
    N --> UI["Streamlit<br/>texto · tabela · gráfico · SQL"]
```

| Módulo | Papel |
| --- | --- |
| `config.py`, `db.py` | Configuração do `.env`; conexão somente leitura ao Databricks (OAuth pelo perfil da CLI, sem token no projeto); recusa o que não for um único `SELECT`/`WITH` |
| `schemas.py`, `resultados.py` | Contratos Pydantic: períodos, filtros, linhas da DRE e o resultado de cada ferramenta com rastreabilidade (fontes, SQL, parâmetros) |
| `repositorio.py`, `ferramentas.py`, `regras.py` | SQL fixo e as seis ferramentas; EBITDA/EBIT (CVM), período comparável, desvio, avaliação e cumprimento |
| `intencao.py`, `extracao.py` | Saída estruturada do LLM e extração por regras que a corrige |
| `agente.py`, `narrativa.py`, `guardas.py` | Orquestração LangChain + Ollama; texto por regras; guardas do texto opcional escrito pelo LLM |
| `snapshot.py`, `interpretacao_regras.py` | Modo demonstração: snapshot verificado e interpretador por palavras-chave |
| `apresentacao.py`, `app.py` | Tabelas e gráficos; interface Streamlit |

## Telas

| Chat com dados e SQL | DRE comparativa |
| --- | --- |
| ![Chat](../docs/img/dre-ai/chat.png) | ![DRE](../docs/img/dre-ai/dre.png) |
| **Evolução e filiais** | **Desvios por conta** |
| ![Evolução](../docs/img/dre-ai/evolucao.png) | ![Contas](../docs/img/dre-ai/contas.png) |

## Avaliação

Databricks real, Qwen3 8B em CPU (Intel i7-1165G7, sem GPU). Detalhes e resultados brutos em [docs/validacoes.md](../docs/validacoes.md) e [docs/evidencias/dre-ai-avaliacao-20261209/](../docs/evidencias/dre-ai-avaliacao-20261209/).

| Teste | Resultado |
| --- | --- |
| Roteamento, 33 perguntas (comparações, DRE, evolução, ranking, contas, cobertura, EBITDA/EBIT, recusas) | **33/33** |
| Roteamento, 10 paráfrases inéditas (nunca usadas para ajuste) — Qwen3 8B | **10/10** |
| Mesmas 10 paráfrases — interpretador por palavras-chave (reserva da demo) | 4/10 |
| Tempo de resposta (texto por regras), mediana / máximo | 15,7 s / 21,5 s |
| Testes automatizados (offline + integração com o Databricks) | 209/209 |

**Por que o texto é escrito por regras e não pelo LLM.** Na primeira avaliação o modelo redigia a resposta: cerca de 10 de 27 textos tinham erro factual mesmo depois de uma guarda numérica (sinal do percentual invertido, "favorável" inventado para resultado pior que o orçado, valor atribuído ao mês errado). Desde então o LLM só interpreta a pergunta. O modo em que o LLM redige continua disponível (`redacao="modelo"`), atrás de guardas de número, sinal e avaliação; na última rodada as guardas rejeitaram 9 de 27 textos, trocados pelo texto por regras.

## Como executar

Requisitos: Python 3.11+, Windows/macOS/Linux.

```powershell
cd dre-ai
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m streamlit run app.py
```

- **Modo demonstração** (padrão): funciona direto a partir de `dados/snapshot/`.
- **Perguntas em linguagem natural com o LLM:** instale o [Ollama](https://ollama.com) e rode `ollama pull qwen3:8b`; o app detecta sozinho.
- **Databricks ao vivo:** copie `.env.example` para `.env`, informe o perfil da CLI do Databricks (`databricks auth login`) e o HTTP path do SQL Warehouse. Para atualizar o snapshot: `python scripts/gerar_snapshot.py`.
- **Testes:** `pytest -m "not integracao"` (offline, sem Databricks nem Ollama) ou `pytest` (todos; exige Databricks).
- **Hospedagem gratuita (demo):** no [Streamlit Community Cloud](https://streamlit.io/cloud), crie um app apontando para `dre-ai/app.py`; `dre-ai/requirements.txt` tem só as dependências da demonstração. Sem Ollama na nuvem, as perguntas passam pelo interpretador por palavras-chave.

## Limitações

- **EBITDA e EBIT seguem o padrão CVM** adotado no modelo Power BI ([docs/plano-ebitda-ebit.md](../docs/plano-ebitda-ebit.md)); outra definição (por exemplo, com o resultado financeiro acima do EBIT) exigiria nova homologação.
- **O interpretador por palavras-chave é limitado:** acertou 4/10 nas paráfrases inéditas. Na demo hospedada, prefira as perguntas sugeridas ou formulações parecidas.
- **Perguntas compostas** ("compare 2022 e 2023") não são divididas em várias consultas.
- **LLM só em CPU:** de 13 a 50 s por pergunta na máquina de teste.
- **O snapshot é uma fotografia:** mudanças no Databricks só chegam à demo depois de gerá-lo de novo.
- Dados fictícios (base didática): realizado até 05/2023; orçado e previsto até 12/2023.

## Como foi construído

Construído com a ajuda de assistentes de IA para código, testes e documentação. Eu defini o escopo, as regras financeiras e as decisões de desenho, e revisei os resultados; todos os valores foram conferidos contra SQL independente no Databricks. Plano por fases: [docs/plano-dre-ai.md](../docs/plano-dre-ai.md); registro de alterações: [docs/alteracoes.md](../docs/alteracoes.md).
