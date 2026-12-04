# Detecção de Fraude: pipeline medalhão + XGBoost

> Pipeline de dados em camadas (bronze, prata, ouro) com DuckDB e SQL, modelo de detecção
> de fraude com ponto de corte definido pelo custo para o banco, registro de experimentos
> no MLflow e monitoramento de drift.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)
![SQL](https://img.shields.io/badge/SQL-336791?logo=postgresql&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-189FDD)
![MLflow](https://img.shields.io/badge/MLflow-0194E2?logo=mlflow&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)

![Painel de monitoramento](reports/painel_1.png)
![Drift das variáveis](reports/painel_2.png)

## Resumo

| | |
|---|---|
| **Problema** | Fraudadores invadem contas, transferem o saldo para contas "laranja" e sacam. O banco precisa barrar isso sem bloquear milhares de clientes bons. |
| **Dados** | [PaySim](https://www.kaggle.com/datasets/ealaxi/paysim1) (Kaggle): 6,3 milhões de transações de pagamento móvel simuladas a partir de dados reais, 30 dias de operação. |
| **Solução** | Pipeline medalhão em DuckDB + SQL, com checagens de qualidade. Comparação entre um modelo supervisionado (XGBoost) e um não supervisionado (Isolation Forest), com validação no tempo e ponto de corte escolhido pelo custo. |
| **Entrega** | Painel de monitoramento (Streamlit), experimentos registrados no MLflow e relatório de drift. |

## Resultados

<!-- RESULTADOS:INICIO -->
Período de teste: horas 355 a 743 da simulação (552.491 transações, 4.245 fraudes). Nenhuma delas foi vista no treino.

| | Valor fraudado evitado | Fraudes pegas | Alertas por dia | Precisão |
|---|---|---|---|---|
| **XGBoost** | **100,0%** | 4242 de 4245 | 281 | 93,3% |
| Isolation Forest | 100,0% | 4167 de 4245 | 23.913 | 1,1% |
| XGBoost com todas as variáveis (vazamento) | 100,0% | 4245 de 4245 | 262 | 100,0% |
| Regra atual do sistema | 1,1% | 13 de 4245 | 1 | 100,0% |

- **PR-AUC:** 0,996 no XGBoost contra 0,183 no Isolation Forest (um modelo aleatório teria 0,0077).
- **Custo total** (fraude que passou + 10 por alerta revisado): **100,0% menor** do que sem nenhum controle.
- **Drift:** PSI do score do modelo entre treino e teste de 0,050 (estável).
<!-- RESULTADOS:FIM -->

<p align="center">
  <img src="reports/figuras/curva_pr.png" width="49%">
  <img src="reports/figuras/curva_custo.png" width="49%">
</p>

## Arquitetura

```mermaid
flowchart LR
    A[CSV do Kaggle] --> B[(BRONZE<br>dado bruto em Parquet)]
    B -->|sql/prata.sql| C[(PRATA<br>limpo e padronizado)]
    C --> Q{Checagens de<br>qualidade}
    Q -->|sql/ouro.sql| D[(OURO<br>variáveis do modelo)]
    D --> E[XGBoost]
    D --> F[Isolation Forest]
    E --> G[Corte pelo custo]
    G --> H[Painel Streamlit]
    E --> I[MLflow]
    D --> J[Drift / PSI]
```

| Camada | O que tem | Onde |
|---|---|---|
| **Bronze** | O CSV do jeito que chegou, convertido para Parquet (menor e mais rápido) | `src/pipeline.py` |
| **Prata** | Nomes em português, tipos garantidos, linhas inválidas removidas e 7 checagens de qualidade | `sql/prata.sql` |
| **Ouro** | Só TRANSFER e CASH_OUT, mais variáveis de negócio, incluindo janelas de tempo por conta de destino | `sql/ouro.sql` |

## Decisões técnicas

- **Arquitetura medalhão.** Cada camada tem uma responsabilidade só. Se o modelo se comportar de forma estranha, dá para voltar uma camada e investigar o dado.
- **Checagens de qualidade que param o pipeline.** Campos vazios, IDs repetidos, saldos negativos ou tipos desconhecidos interrompem a execução antes que um dado errado chegue ao modelo (`reports/qualidade.md`).
- **Janela de tempo sem "espiar o futuro".** As variáveis da conta de destino (quantas transferências recebeu, quanto recebeu) olham só as 24 horas **anteriores** à transação, que é a informação disponível no momento da decisão.
- **Validação no tempo, não por sorteio.** O modelo treina nas primeiras horas, o ponto de corte é escolhido nas seguintes e o resultado é medido nas últimas. É assim que ele seria usado de verdade: aprendendo com o passado para decidir o futuro.
- **PR-AUC em vez de acurácia.** Com cerca de 0,3% de fraudes, um modelo que nunca acusa fraude acerta 99,7%. A PR-AUC mede o que importa: pegar fraude sem gerar alerta demais.
- **Ponto de corte pelo custo.** Cada fraude que passa custa o valor dela; cada alerta custa uma revisão manual. O corte escolhido é o que minimiza a soma dos dois.
- **Supervisionado x não supervisionado.** O XGBoost aprende com fraudes já marcadas. O Isolation Forest procura transações "estranhas" sem saber o que é fraude, o que ajuda a achar golpes novos. A comparação mostra quanto vale ter um histórico rotulado.
- **Comparação com a regra atual.** O PaySim traz a regra do sistema original (bloquear transferências acima de 200 mil). O modelo é comparado com ela, não só com "nenhum controle".
- **Drift com PSI.** O Population Stability Index, padrão em bancos, mede se os dados do período novo mudaram em relação ao treino.
- **MLflow.** Cada treino registra parâmetros, métricas e gráficos, para comparar versões do modelo.

## Limitações

- **O PaySim é sintético.** Ele imita padrões de uma operadora real, mas os resultados são mais otimistas do que seriam em produção.
- **Vazamento de dados identificado e tratado.** A primeira versão do modelo acertou 100% das fraudes sem nenhum alarme falso, o que é bom demais para ser verdade. A causa: os saldos *depois* da transação (e os "erros de saldo" calculados a partir deles) só existem depois que a transação acontece, e no PaySim eles carregam um defeito do simulador que entrega a fraude. O modelo principal usa só o que se sabe **no momento da decisão** (valor, saldo antes, % do saldo usado, hora e histórico da conta de destino). A versão com todas as variáveis fica na tabela apenas como comparação.
- **Mesmo sem vazamento, o PaySim é fácil demais.** No simulador, a fraude quase sempre transfere o saldo inteiro da conta, então o "% do saldo usado" sozinho já denuncia a maioria dos casos. É uma informação legítima (conhecida antes de aprovar a transação) e um padrão real de golpe, mas numa base real os fraudadores variam o comportamento e o resultado seria bem mais modesto.
- **O histórico do cliente de origem não foi usado**, porque no PaySim quase todo cliente aparece uma vez só.

## Como rodar

```bash
git clone https://github.com/EliasASilva/fraud-detection.git
cd fraud-detection
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# coloque o CSV do PaySim em data/raw/ (veja data/LEIA-ME.md)
python -m src.pipeline              # bronze -> prata -> ouro
python -m src.treinar               # modelos, relatório e atualização deste README
streamlit run app/streamlit_app.py  # painel
mlflow ui --backend-store-uri sqlite:///mlflow.db   # histórico de experimentos
```

## Estrutura

```
fraud-detection/
├── data/
│   ├── raw/              # CSV do Kaggle (não versionado)
│   └── lake/             # bronze/, prata/, ouro/ em Parquet + fraude.duckdb (não versionado)
├── sql/
│   ├── prata.sql         # limpeza e padronização
│   └── ouro.sql          # variáveis de negócio e janelas de tempo
├── src/
│   ├── config.py         # caminhos, custos e variáveis
│   ├── pipeline.py       # camadas do lake + checagens de qualidade
│   ├── modelos.py        # XGBoost e Isolation Forest
│   ├── metricas.py       # PR-AUC, curva de custo e ponto de corte
│   ├── drift.py          # PSI
│   ├── rastreio.py       # MLflow
│   ├── graficos.py       # gráficos
│   └── treinar.py        # treino, avaliação e relatório
├── app/streamlit_app.py  # painel de monitoramento
├── models/               # modelos e resumos usados pelo painel
└── reports/              # resultados.md, qualidade.md e figuras
```

## Autor

**Elias Silva**: [LinkedIn](https://www.linkedin.com/in/elias-silva-b45428116/) · [GitHub](https://github.com/EliasASilva)
