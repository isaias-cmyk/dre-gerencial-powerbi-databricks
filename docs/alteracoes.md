# Histórico de alterações

## 02/11/2026 — Fase 0: Segurança e Diagnóstico

Solicitação: executar exclusivamente a Fase 0. Responsável: Codex.

- Lidos integralmente AGENTS.md e PLANS.md.
- Criados inventários de arquivos, schemas declarados, tabelas/colunas/tipos/lineageTags, conexões, relações com IDs, medidas, páginas, visuais e temas.
- Conferido Git: instalado, sem repositório nesta pasta. Nenhum init, commit ou publicação.
- Criado backup `backups/fase0-20261102-145703`, com 33 arquivos incluídos, quatro arquivos .pbi excluídos e manifesto SHA-256.
- Testada restauração do ZIP para pasta isolada: 33 arquivos com hashes idênticos e referências relativas de entrada preservadas.
- Criados docs/arquitetura.md, docs/validacoes.md e evidências reproduzíveis em docs/evidencias/.
- Atualizado PLANS.md para registrar conclusão apenas da Fase 0 e manter F1–F10 pendentes.
- Registrada diferença preexistente: visual anteriormente descrito no plano ausente na entrada atual; uma página sem arquivos de visual encontrados. Nenhum visual removido ou recriado nesta fase.

Impacto: somente documentação, evidências e cópias de segurança. Fontes PBIP/PBIR/TMDL/JSON, planilha e configurações locais preservadas. Nenhuma medida, relação, consulta ou página alterada.

Validações e limites: ver [validacoes.md](validacoes.md). Não se executaram auditoria da Fase 1, consultas de dados, DAX, homologação financeira ou inspeção visual no Desktop.

## 02/11/2026 — Fase 1: auditoria estática e registro de bloqueios

Responsável: Codex. Criado docs/auditoria-modelo-semantico.md, com inventário de 56 colunas de negócio, 18 relacionamentos, diagrama textual, riscos, recomendações, checklist de aceite e ações para desbloquear. Criados script/evidências em docs/evidencias/fase1-auditar.py e docs/evidencias/fase1/; roteiros SQL/DAX somente leitura preparados, não executados.

PLANS.md atualizado: F0 continua concluída; F1 Bloqueada para aceite por falta de testes de dados/mecanismo e contratos DRE/conta; F2–F10 não iniciadas. Arquitetura e validações receberam adendos, preservando o histórico da F0.

Fontes PBIP/PBIR/TMDL/JSON, consultas M, conexões, credenciais e configurações locais preservadas. Nenhuma melhoria de organização, alteração de relacionamento, nova medida ou mudança visual foi implementada. Valores da linha 13 não foram revalidados por consulta.

## 02/11/2026 — Continuação da Fase 1: completar execução dinâmica

Reutilizados os roteiros existentes; criados docs/execucao-testes-fase1.md, docs/evidencias/fase1-completar-testes.py e complemento em docs/evidencias/fase1-dinamica/. Produzidos vinte arquivos DAX, SQL complementar, fallback DMV, registro de testes e verificações locais. Atualizados auditoria-modelo-semantico.md, PLANS.md e validacoes.md.

Recomendada abordagem 1 para os visuais DRE, sem implementação. Descoberta de recursos confirmou ausência de modelo carregado/sessão autenticada disponível: zero testes SQL/DAX executados contra dados. Fase 1 continua Bloqueada; Fase 2 não liberada. Nenhuma alteração em AGENTS.md, consultas, conexões, credenciais, relações, medidas ou páginas de produção.

## 02/11/2026 — Testes dinâmicos reais no Power BI aberto

Após o usuário abrir o projeto, criada conexão ADOMD local somente leitura e executadas 23 consultas DAX/INFO. Identidade conferida pelo catálogo/tabelas esperadas. Saídas em quatro diretórios docs/evidencias/fase1-execucao-20261102-*; scripts de execução/consolidação preservados. Acrescentadas três consultas de auditoria (contrato DRE, partições e mês/filiais múltiplas), sem medidas ou objetos de produção.

Testes locais aprovados: integridade/chaves, propriedades efetivas das relações, 80 casos filial/período, quatro casos ano/mês/filiais múltiplas e 36 comparações de interseção nas fatos. Controles da linha 13 coincidiram a centavos; BLANK após maio/2023 preservado. Conta e dim_dre não filtram automaticamente a view; relação Filial–Conta permaneceu inativa.

Atualizados auditoria-modelo-semantico.md, PLANS.md, execucao-testes-fase1.md e validacoes.md com os resultados medidos. Comparação independente com Databricks SQL e aceite da estratégia/limites continuam pendentes; Fase 1 ainda sem aceite global, Fase 2 não iniciada. Nenhum arquivo de produção foi alterado pelo executor, comprovado pelos hashes das quatro rodadas.

## 02/11/2026 — Aceite técnico da Fase 1

Lidos integralmente AGENTS.md, PLANS.md, auditoria-modelo-semantico.md e execucao-testes-fase1.md. Conferida compatibilidade das evidências DAX existentes com os resultados da conciliação SQL informados pelo usuário: 16 linhas, controles da linha 13 coincidentes, diferenças consolidadas de R$ 0,00 e totais por filial coincidentes. Proveniência da confirmação SQL e da aprovação da abordagem DRE registrada em docs/evidencias/fase1-aceite-tecnico/aceite.json; nenhuma execução SQL atribuída ao agente nesta tarefa.

PLANS.md e auditoria atualizados: Fase 1 concluída com aceite técnico; Fase 2 liberada e ainda não iniciada. Guia de execução e validações sincronizados, mantendo os logs anteriores como histórico. Registrados estratégia inicial aprovada, pré-requisitos de F2 e pendências de homologação contábil de Resultado Líquido, EBITDA e EBIT.

Somente documentação e registro de aceite alterados. AGENTS.md, modelo semântico, consultas, conexões, credenciais, relacionamentos, medidas e páginas preservados; nenhuma implementação de F2 executada.

## 02/11/2026 — Fase 2 / Lote 2.1

Depois de o usuário fechar o Desktop, criado backup atualizado/verificável com 176 arquivos e restauração isolada conferida por hash. Estado do Git: sem repositório, nenhuma inicialização ou commit. Diferenças preexistentes de PLANS.md e dois localSettings.json preservadas.

Criados contratos em docs/contratos-medidas-dax.md antes das seis medidas. Adicionada tabela calculada local _Medidas.tmdl, com coluna auxiliar oculta e seis medidas fundamentais; model.tmdl recebeu somente sua referência. Não foram modificadas consultas M, conexões, credenciais, relações, tabelas anteriores ou páginas. AGENTS.md preservado.

Bases respeitam posição única e retornam BLANK em múltiplas posições/indicadores EBIT pendentes. As três específicas de Resultado Líquido usam interseção com ordem_dre = 13 e metadados de provisoriedade. Nenhuma medida de margem, desvio, YTD ou outro lote criada.

Parser TMDL instalado leu a definição completa sem erro: 15 tabelas, 18 relações e seis medidas; verificadas preservação de fontes/IDs e integridade. Criadas nove consultas em docs/testes/lote2-1/ e relatório docs/validacao-lote2-1.md. PLANS.md atualizado para F2 em andamento apenas neste lote, aguardando validação dinâmica. Lote 2.1 não concluído e Lote 2.2 não iniciado.


## Encerramento do Lote 2.1 — 02/11/2026

Lote concluído tecnicamente: 11 consultas DAX/INFO em leitura, zero erros, 20 casos filial/período e 60 verificações de cenário aprovadas. _Medidas materializada com uma linha e partição Ready, sem erro. Controles integrais coincidentes a centavos; BLANK, totais e EBITDA/EBIT conferidos. Cartão R$ 5,04M confirmado pelo usuário. Evidências em docs/evidencias/lote2-1-encerramento-20261102-162739 e relatório docs/validacao-lote2-1.md. Nenhuma alteração de produção nesta rodada. Lote 2.2 planejado em docs/plano-lote2-2.md e não iniciado. Homologações contábeis permanecem pendentes.


## Lote 2.2 — 02/11/2026

Implementadas 30 medidas de posições autorizadas na tabela _Medidas, preservando as seis existentes. Backup lote2-2-20261102-163559, 237 arquivos restaurados e hashes verificados. Parser TMDL aprovado: 36 medidas, 15 tabelas, 18 relações e oito partições M. Único arquivo de produção alterado: _Medidas.tmdl. Contratos e dez consultas DAX/uma SQL documentados. DAX/SQL não executados; lote não concluído até evidência dinâmica e conciliação independente. Ver docs/validacao-lote2-2.md. Lote 2.3 não iniciado; pendências contábeis mantidas.

## 09/12/2026 — DRE AI, Fase 1

- Branch `feature/dre-ai`. Nova pasta `dre-ai/` com pacote `dre_ai`: configuração (`config.py`), leitor somente leitura do SQL Warehouse (`db.py`), contratos Pydantic (`schemas.py`) e primeira consulta fixa (`repositorio.py`), mais 41 testes.
- `docs/plano-dre-ai.md`: plano do assistente.
- `.gitignore`: passa a versionar `.env.example` e ignora `*.egg-info/`.
- Impacto: nenhuma alteração no PBIP, no TMDL, no PBIR ou no Databricks.

## 09/12/2026 — DRE AI, Fase 2

- `regras.py`: desvio, percentual, impacto, classificação (tolerância R$ 0,01), cumprimento e corte do período comparável, replicando as medidas DAX M40–M48 e `DRE | * Comparável`.
- `resultados.py`: contratos Pydantic de saída com rastreabilidade (fontes, SQL e parâmetros).
- `ferramentas.py`: catálogo fechado `CatalogoDRE` com `cobertura_dados`, `dre_periodo`, `comparar_cenarios`, `evolucao_mensal`, `ranking_filiais` e `maiores_desvios_conta`.
- `repositorio.py`: filtro de filial passa para o SQL (parâmetros nomeados); nova consulta de contas (`vw_financeiro_comparativo` + `dim_conta`).
- `schemas.py`: novo contrato `LinhaConta`.
- Impacto: nenhuma alteração no PBIP ou no Databricks.

## 09/12/2026 — DRE AI, Fase 3

- Dependências: `langchain-core` 1.9.2 e `langchain-ollama` 1.2.0; modelo local `qwen3:8b` no Ollama (CPU, `reasoning=False`, temperatura 0).
- `agente.py`: `AgenteDRE` com fluxo guarda de tema → interpretação estruturada (`Intencao`, JSON Schema) → resolução validada → consulta → narração → guarda numérica.
- `intencao.py`: `Intencao` (saída do modelo), `Resolvedor` e `Chamada` validada.
- `extracao.py`: período (ano, mês, trimestre, semestre, faixas, "desde"/"até"), filial e linha da DRE extraídos do texto por regras; prevalecem sobre o modelo.
- `guardas.py`: recusa de EBITDA/EBIT antes do modelo; guarda numérica que descarta texto com número sem origem nos dados.
- `formatacao.py`: formatação pt-BR, resumo compacto entregue ao modelo e resposta determinística.
- `avaliacao/`: 34 perguntas com roteamento esperado e script de avaliação.
- Decisão de projeto: no primeiro teste real, o modelo pôs o ano em `limite` e omitiu o período, e a resposta chamou de "lucro de 2023" o valor do período inteiro. A guarda numérica não pega isso (o número existe nos dados); por isso período e filial passaram a vir do texto, por regras.
- Impacto: nenhuma alteração no PBIP ou no Databricks.
- Após a primeira avaliação: redação padrão passa a ser por regras (`narrativa.py`); a redação pelo modelo fica opcional (`redacao="modelo"`), com guarda de sinal e guarda de avaliação além da guarda numérica. Correções de roteamento: cenário citado no texto prevalece (`extrair_base`), "quais/que contas|despesas…" vai para `maiores_desvios_conta`, pergunta sobre a DRE com período fora da base vira esclarecimento. `maiores_desvios_conta` filtra pela classificação pedida e ganha `sentido="todas"`. `formatacao.texto_deterministico` removido (substituído por `narrativa.narrar`).

## DRE AI — Fase 4 — 09/12/2026

- `dre-ai/app.py`: interface Streamlit com quatro abas: chat ("Pergunte à DRE"), DRE comparativa, evolução e ranking de filiais, desvios por conta. Cada resposta do chat abre os dados, a interpretação (ferramenta e argumentos), o período comparável e o SQL executado. Identidade visual em `.streamlit/config.toml` e `apresentacao.py` (verde-escuro, dourado, neutros; avaliação em verde/vermelho).
- Modo demonstração (padrão): `snapshot.py` + `dados/snapshot/` (Parquet, 95 KB, base fictícia). Gerado por `scripts/gerar_snapshot.py` com as mesmas consultas do `repositorio`; `LeitorSnapshot` só aplica período e filial e confere o SHA-256 de cada arquivo contra o manifesto. Databricks ao vivo fica disponível na barra lateral quando há `.env`.
- `interpretacao_regras.py`: interpretador por palavras-chave usado quando o Ollama não está disponível (ex.: Streamlit Community Cloud). `AgenteDRE(interpretacao="regras")` não cria modelo; redação pelo modelo exige interpretação pelo modelo.
- `CASOS_INEDITOS` em `avaliacao/casos.py`: 10 paráfrases não usadas para ajuste, com `avaliar_ineditos.py` e `avaliar_regras.py`.
- Dependências: `streamlit`, `altair`. Narrativa de contas não repete o grupo quando é igual ao nome da conta.

Uso: `cd dre-ai; .venv\Scripts\python -m streamlit run app.py`.

## DRE AI — Fase 5 — 09/12/2026

- Documentação de portfólio: `dre-ai/README.md` (inglês) e `dre-ai/README.pt-BR.md`, com diagrama Mermaid do fluxo, módulos, telas, avaliação, execução e limitações; seção e destaque do DRE AI nos READMEs da raiz; `docs/regras-financeiras.md` (novo) e adendo do DRE AI em `docs/arquitetura.md`.
- Imagens em `docs/img/dre-ai/`: GIF do chat (pergunta inédita respondida pelo Qwen3) e quatro telas, capturadas com Playwright no Edge a partir do app local em modo demonstração.
- Publicação gratuita: `dre-ai/requirements.txt` só com as dependências da demonstração; `app.py` acrescenta `src/` ao `sys.path` para rodar sem instalação (Streamlit Community Cloud).
- Correção: o cache do Streamlit passa a usar a identidade das classes na chave, e tabelas/gráficos são escolhidos pelo nome da classe. Antes, editar um módulo com o app aberto deixava o catálogo e o histórico com classes antigas (erro de validação Pydantic e `KeyError`).
- Tabelas com até 15 linhas aparecem inteiras (a DRE comparativa mostra as 13 linhas sem rolagem).

## DRE AI — EBITDA e EBIT pelo padrão CVM — 09/12/2026

Decisão do usuário: liberar EBITDA e EBIT no assistente pelo padrão CVM já homologado nas medidas DAX (Fase 5 do Power BI, 09/11/2026).

- `schemas.py`: `LINHAS_PENDENTES_HOMOLOGACAO` substituída por `LINHAS_CVM` (EBITDA = 5 + 6 + 10; EBIT = EBITDA + 9) e `ANALITICAS_DO_SUBTOTAL`; `LinhaDRE` ganha `calculada` e a propriedade `calculada_cvm`. Valor vindo da view nas linhas 8/11 continua rejeitado.
- `regras.py`: `calcular_linhas_cvm` preenche as linhas 8 e 11 por filial e competência antes de qualquer agregação; indicador ausente quando a margem de contribuição é ausente (NULL não vira zero). EBITDA/EBIT passam a ter avaliação favorável/desfavorável como indicadores de resultado. Status `PENDENTE_HOMOLOGACAO` removido.
- `ferramentas.py`: as seis ferramentas usam as linhas calculadas; `maiores_desvios_conta` com EBITDA/EBIT reúne as contas das linhas componentes e informa a linha pedida no resultado.
- Agente: removidos o bloqueio de tema e a mensagem de recusa; extração por palavras-chave reconhece EBITDA/LAJIDA (8) e EBIT/LAJIR (11); prompt do Qwen3 atualizado.
- Textos, tabelas e app: "padrão CVM" no lugar de "pendente de homologação"; sugestão "Como ficou o EBITDA de 2022 contra o orçamento?"; siglas EBITDA/EBIT mantidas em maiúsculas.
- Snapshot da demonstração: sem regeneração (guarda os dados brutos da view; o cálculo é feito na leitura).
- Testes: controles CVM do período inteiro nos três cenários, identidade Resultado líquido = EBIT + Resultado financeiro + IR/CSLL por filial e mês, EBITDA/EBIT × SQL independente em 5 grupos × 7 recortes, evolução mensal e desvios por conta do EBITDA; casos de avaliação de recusa de EBITDA/EBIT trocados por casos de comparação e ranking.

## DRE AI — imagens com EBITDA — 09/12/2026

- GIF e telas de `docs/img/dre-ai/` recapturados (Playwright no Edge, app local em modo demonstração com Qwen3 8B): o GIF mostra a pergunta inédita "Quanto o LAJIDA desviou do previsto em 2022?" (EBITDA Realizado R$ 2.721.762,16 x Previsto R$ 2.670.829,53, favorável); a DRE comparativa traz EBITDA e EBIT calculados; as abas de evolução e de contas aparecem com EBITDA selecionado. Legenda do GIF nos READMEs do DRE AI.
