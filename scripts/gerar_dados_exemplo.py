"""
gerar_dados_exemplo.py
======================
Cria um arquivo FALSO com as mesmas colunas e o mesmo comportamento geral do
PaySim, só para testar se o código roda. Os números dele NÃO servem para o
portfólio: os resultados reais vêm do arquivo do Kaggle.

Uso:  python scripts/gerar_dados_exemplo.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(7)
n = 400_000
n_clientes = 300_000
n_destinos = 60_000

passo = np.sort(rng.integers(1, 744, n))
tipo = rng.choice(["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"], n,
                  p=[0.22, 0.35, 0.01, 0.34, 0.08])
valor = np.round(np.exp(rng.normal(10.5, 1.3, n)), 2)
saldo_orig = np.round(np.where(rng.random(n) < 0.35, 0, np.exp(rng.normal(10.8, 1.6, n))), 2)
saldo_dest = np.round(np.where(rng.random(n) < 0.4, 0, np.exp(rng.normal(12, 1.5, n))), 2)

sai = np.isin(tipo, ["CASH_OUT", "PAYMENT", "TRANSFER", "DEBIT"])
novo_orig = np.where(sai, np.maximum(saldo_orig - valor, 0), saldo_orig + valor)
novo_dest = np.where(tipo == "PAYMENT", 0, saldo_dest + valor)

# Fraudes: só em TRANSFER e CASH_OUT, esvaziando a conta da vítima
pode = np.isin(tipo, ["TRANSFER", "CASH_OUT"])
fraude = pode & (rng.random(n) < 0.0035)
valor = np.where(fraude & (saldo_orig > 0), saldo_orig, valor)
novo_orig = np.where(fraude, 0, novo_orig)
# em parte das fraudes, o saldo do destino "não fecha" (como no PaySim)
bug = fraude & (rng.random(n) < 0.5)
novo_dest = np.where(bug, saldo_dest, novo_dest)
# ruído: algumas transações normais também têm saldos que não fecham
ruido = (~fraude) & (rng.random(n) < 0.05)
novo_orig = np.where(ruido, novo_orig * rng.uniform(0.5, 1.5, n), novo_orig)

# contas "laranja": as fraudes vão para poucos destinos
destinos = np.array([f"C{i}" for i in rng.integers(1, n_destinos, n)])
laranjas = np.array([f"C9{i:05d}" for i in range(300)])
destinos = np.where(fraude, rng.choice(laranjas, n), destinos)
destinos = np.where(tipo == "PAYMENT", np.char.add("M", rng.integers(1, 10**6, n).astype(str)), destinos)

df = pd.DataFrame({
    "step": passo, "type": tipo, "amount": np.round(valor, 2),
    "nameOrig": [f"C{i}" for i in rng.integers(1, n_clientes, n)],
    "oldbalanceOrg": saldo_orig, "newbalanceOrig": np.round(novo_orig, 2),
    "nameDest": destinos, "oldbalanceDest": saldo_dest, "newbalanceDest": np.round(novo_dest, 2),
    "isFraud": fraude.astype(int),
    "isFlaggedFraud": ((tipo == "TRANSFER") & (valor > 200_000) & fraude & (rng.random(n) < 0.02)).astype(int),
})

destino = Path(__file__).resolve().parent.parent / "data" / "raw" / "paysim_exemplo.csv"
destino.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(destino, index=False)
print(f"Arquivo de exemplo criado em {destino} ({len(df):,} linhas, {fraude.sum()} fraudes)")
