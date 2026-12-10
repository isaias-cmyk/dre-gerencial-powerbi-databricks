# Regras financeiras

Regras de cálculo aplicadas pelo assistente DRE AI (`dre-ai/`), alinhadas ao modelo Power BI. As medidas DAX do relatório estão documentadas em [contratos-medidas-dax.md](contratos-medidas-dax.md) e a homologação em [homologacao-fase5.md](homologacao-fase5.md).

## Origem dos valores

- Valores lidos já ajustados das views `workspace.gold.vw_dre_comparativo` (linhas da DRE) e `vw_financeiro_comparativo` (contas, já no sinal da DRE). `tipolancamento` não é reaplicado.
- Subtotais (linhas 3, 5 e 13) vêm da própria view. As 13 linhas nunca são somadas entre si; somas só ocorrem dentro de uma mesma linha, entre filiais e meses.
- Realizado ausente (`NULL`) continua ausente: não vira zero. Uma soma sem nenhum valor presente é ausente.

## Períodos

| Cenário | Período disponível |
| --- | --- |
| Realizado | 01/2021 a 05/2023 |
| Orçado | 01/2021 a 12/2023 |
| Previsto | 01/2021 a 12/2023 |

Pedido fora desses limites é recusado com esclarecimento (ex.: "competência 01/2019 fora do período disponível").

## Período comparável

Regra igual à da tabela `_ConfigCobertura` do modelo: o corte é o último mês com realizado comum a todas as filiais selecionadas; a comparação usa os pares filial × mês até o corte, e os dois cenários são somados sobre os mesmos pares. Se o recorte não tem realizado, a comparação retorna "sem realizado no recorte", sem desvio.

## Desvio, avaliação e cumprimento

- Desvio (R$) = Realizado − Base; desvio (%) = desvio ÷ |Base|. Base = Orçado ou Previsto.
- Avaliação pelo sinal da DRE (receita positiva, custo negativo): desvio > R$ 0,01 é **favorável**, < −R$ 0,01 é **desfavorável**, dentro da tolerância é **em linha**.
- Cumprimento do orçamento só nas linhas 1 (receita bruta) e 3 (receita líquida), com Orçado > 0 e Realizado ≥ 0.
- Ranking de filiais e desvios por conta usam o mesmo período comparável e a mesma avaliação.

## Controles

Linha 13 (resultado líquido), período total: Realizado R$ 5.038.227,39; Orçado R$ 6.622.493,82; Previsto R$ 6.157.931,19. Conferidos no Databricks e no snapshot da demonstração (`dre-ai/tests/test_controles.py`, `test_snapshot.py`).

EBITDA e EBIT, padrão CVM, período total ([plano-ebitda-ebit.md](plano-ebitda-ebit.md)): Realizado R$ 6.475.368,38 / R$ 6.188.060,91; Orçado R$ 8.460.586,44 / R$ 8.100.193,13; Previsto R$ 7.995.184,87 / R$ 7.635.015,48. Identidade: Resultado líquido = EBIT + Resultado financeiro + IR/CSLL, por filial e mês, nos três cenários (`test_controles.py`).

## EBITDA e EBIT (padrão CVM)

Decisão do usuário em 09/12/2026: o DRE AI adota o padrão CVM já homologado no Power BI em 09/11/2026 (Resolução CVM 156, antiga ICVM 527). Isso encerra a divergência entre o `AGENTS.md` ("sem cálculo até homologação contábil") e a homologação da Fase 5.

- A view traz as linhas 8 e 11 sem valor; o assistente as calcula por filial e competência, antes de qualquer agregação:
  - EBITDA (8) = Margem de contribuição (5) + Despesas operacionais (6) + Outras receitas e despesas (10);
  - EBIT (11) = EBITDA + Depreciação e amortização (9);
  - Resultado financeiro (7) e IR/CSLL (12) ficam abaixo do EBIT.
- Mesma regra das medidas DAX: o indicador fica ausente (`None`) quando a margem de contribuição do cenário é ausente; nunca vira zero. Componentes ausentes com margem presente contam como zero (não há esse caso no Databricks, conferido em 09/12/2026: 0 de 108 pares filial-mês).
- São indicadores de resultado: realizado acima da base é favorável.
- Desvios por conta do EBITDA/EBIT reúnem as contas das linhas analíticas que os compõem (1, 2, 4, 6, 10 e, no EBIT, 9).

## Pendências contábeis

- Nenhuma pendência aberta no assistente. Outra definição de EBITDA/EBIT exigiria nova homologação nas medidas DAX e no DRE AI.
