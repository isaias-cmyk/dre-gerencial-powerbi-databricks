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

## Pendências contábeis

- **EBITDA (linha 8) e EBIT (linha 11):** `NULL` na view. O modelo Power BI os calcula como medidas DAX pelo padrão CVM ([homologacao-fase5.md](homologacao-fase5.md)), enquanto o `AGENTS.md` pede mantê-los sem cálculo até homologação contábil. O DRE AI segue o `AGENTS.md`: não calcula nem responde EBITDA/EBIT e indica o relatório. A divergência entre os dois documentos precisa de decisão do responsável contábil.
