"""
config.py
=========
Configurações do projeto num lugar só: pastas, nomes de arquivos e os
parâmetros de negócio (quanto custa uma fraude, quanto custa um alarme falso).
"""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Pastas
# ---------------------------------------------------------------------------
PASTA_DADOS = RAIZ / "data"
PASTA_BRUTO = PASTA_DADOS / "raw"          # onde você coloca o CSV do Kaggle
PASTA_LAKE = PASTA_DADOS / "lake"          # o "data lake" com as 3 camadas
BRONZE = PASTA_LAKE / "bronze"
PRATA = PASTA_LAKE / "prata"
OURO = PASTA_LAKE / "ouro"
PASTA_SQL = RAIZ / "sql"
PASTA_MODELOS = RAIZ / "models"
PASTA_RELATORIOS = RAIZ / "reports"
PASTA_FIGURAS = PASTA_RELATORIOS / "figuras"

# Banco DuckDB: um arquivo único que guarda as tabelas das 3 camadas
ARQUIVO_BANCO = PASTA_LAKE / "fraude.duckdb"

# O nome do CSV do Kaggle é bem estranho; aceitamos qualquer .csv dentro de raw/
PADRAO_CSV = "*.csv"

# ---------------------------------------------------------------------------
# Divisão no tempo
# ---------------------------------------------------------------------------
# Em fraude, NUNCA se sorteia treino e teste: o modelo precisa ser testado no
# "futuro", como na vida real. Cada "step" do PaySim é 1 hora de simulação.
# Ordenamos as transações no tempo e cortamos:
PCT_TREINO = 0.60   # as primeiras 60% das transações
PCT_VALID = 0.20    # as 20% seguintes (para escolher o ponto de corte)
#                     as 20% finais são o teste

SEMENTE = 42

# ---------------------------------------------------------------------------
# Custos de negócio
# ---------------------------------------------------------------------------
# Cada fraude que passa custa o valor da transação (o banco reembolsa o cliente).
# Cada alerta custa uma revisão manual e o incômodo de bloquear um cliente bom.
CUSTO_POR_ALERTA = 10.0

# ---------------------------------------------------------------------------
# Variáveis do modelo (criadas na camada ouro, em sql/ouro.sql)
# ---------------------------------------------------------------------------
VARIAVEIS = [
    "eh_transferencia",
    "valor",
    "saldo_origem_antes",
    "saldo_origem_depois",
    "saldo_destino_antes",
    "saldo_destino_depois",
    "erro_saldo_origem",
    "erro_saldo_destino",
    "esvaziou_conta",
    "pct_saldo_usado",
    "hora_do_dia",
    "destino_qtd_24h",
    "destino_valor_24h",
]

# Versão REALISTA: só o que se sabe no MOMENTO da transação, antes de aprová-la.
# Saldos "depois" e erros de saldo só existem depois que a transação acontece,
# e no PaySim eles têm um defeito do simulador que entrega a fraude.
VARIAVEIS_REALISTAS = [
    "eh_transferencia",
    "valor",
    "saldo_origem_antes",
    "saldo_destino_antes",
    "pct_saldo_usado",
    "hora_do_dia",
    "destino_qtd_24h",
    "destino_valor_24h",
]

ALVO = "eh_fraude"

DESCRICOES = {
    "eh_transferencia": "Transferência (1) ou saque (0)",
    "valor": "Valor da transação",
    "saldo_origem_antes": "Saldo do cliente antes",
    "saldo_origem_depois": "Saldo do cliente depois",
    "saldo_destino_antes": "Saldo do destino antes",
    "saldo_destino_depois": "Saldo do destino depois",
    "erro_saldo_origem": "Diferença inexplicada no saldo do cliente",
    "erro_saldo_destino": "Diferença inexplicada no saldo do destino",
    "esvaziou_conta": "Transação zerou a conta do cliente",
    "pct_saldo_usado": "% do saldo usado na transação",
    "hora_do_dia": "Hora do dia",
    "destino_qtd_24h": "Transações recebidas pelo destino em 24h",
    "destino_valor_24h": "Valor recebido pelo destino em 24h",
}
