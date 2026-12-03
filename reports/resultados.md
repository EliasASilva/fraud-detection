# Resultados (gerado automaticamente por src/treinar.py)

Base: 2.770.393 transações TRANSFER e CASH_OUT, 8.197 fraudes (0,30%).
Custo considerado por alerta revisado: 10.

## 1. Divisão no tempo

|           | horas     | transações   | fraudes   | taxa de fraude   |
|:----------|:----------|:-------------|:----------|:-----------------|
| treino    | 1 a 281   | 1.672.904    | 3.190     | 0,19%            |
| validação | 282 a 354 | 544.998      | 762       | 0,14%            |
| teste     | 355 a 743 | 552.491      | 4.245     | 0,77%            |

## 2. Qualidade do ranking (período de teste)

|                                | PR-AUC   | ROC-AUC   |
|:-------------------------------|:---------|:----------|
| XGBoost                        | 0,996    | 1,000     |
| Isolation Forest               | 0,183    | 0,883     |
| XGBoost com todas as variáveis | 1,000    | 1,000     |

PR-AUC de um modelo aleatório = taxa de fraude do teste (0,77%).

## 3. Resultado de negócio (período de teste)

|                                | valor fraudado pego   | fraudes pegas   | alertas por dia   | precisão   | custo total   |
|:-------------------------------|:----------------------|:----------------|:------------------|:-----------|:--------------|
| XGBoost                        | 100,0%                | 4241 de 4245    | 280               | 93,3%      | 652.789       |
| Isolation Forest               | 100,0%                | 4167 de 4245    | 23.913            | 1,1%       | 7.148.487     |
| XGBoost com todas as variáveis | 100,0%                | 4245 de 4245    | 262               | 100,0%     | 42.470        |
| Regra atual do sistema         | 1,1%                  | 13 de 4245      | 1                 | 100,0%     | 6.631.642.851 |
| Sem nenhum controle            | 0,0%                  | 0 de 4245       | 0                 | 0,0%       | 6.702.594.765 |

O XGBoost reduz o custo total em **100,0%** em relação a não ter nenhum controle.

## 4. Drift (PSI treino -> teste)

PSI do score do modelo: **0,066**

|                     | psi   | situacao   |
|:--------------------|:------|:-----------|
| destino_qtd_24h     | 1,093 | forte      |
| destino_valor_24h   | 0,604 | forte      |
| hora_do_dia         | 0,068 | estável    |
| saldo_destino_antes | 0,006 | estável    |
| valor               | 0,002 | estável    |
| pct_saldo_usado     | 0,002 | estável    |
| saldo_origem_antes  | 0,001 | estável    |
| eh_transferencia    | 0,000 | estável    |

## 5. Importância das variáveis (XGBoost)

|                     | importancia           |
|:--------------------|:----------------------|
| pct_saldo_usado     | 0.7551000118255615    |
| saldo_origem_antes  | 0.13819999992847443   |
| valor               | 0.05079999938607216   |
| eh_transferencia    | 0.02710000053048134   |
| hora_do_dia         | 0.010400000028312206  |
| saldo_destino_antes | 0.008200000040233135  |
| destino_qtd_24h     | 0.007600000128149986  |
| destino_valor_24h   | 0.0027000000700354576 |
