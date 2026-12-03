"""
drift.py
========
Monitoramento de "drift" (mudança nos dados ao longo do tempo).

Um modelo de fraude envelhece: os clientes mudam de comportamento e os
fraudadores mudam de golpe. Se os dados de hoje ficam muito diferentes dos
dados em que o modelo foi treinado, as previsões perdem qualidade.

Usamos o PSI (Population Stability Index), padrão em bancos:
    1. Dividimos a variável em 10 faixas usando os dados de TREINO.
    2. Comparamos o % de transações em cada faixa no treino x no período novo.
    3. PSI = soma de (%novo - %treino) * ln(%novo / %treino)

Régua de mercado:
    PSI < 0,10  estável
    0,10 a 0,25 mudança moderada (acompanhar)
    > 0,25      mudança forte (investigar e talvez retreinar)
"""

import numpy as np
import pandas as pd


def psi(referencia, atual, faixas=10) -> float:
    ref = pd.Series(referencia).astype(float)
    atu = pd.Series(atual).astype(float)

    # vazios viram uma faixa própria
    pct_vazio_ref, pct_vazio_atu = ref.isna().mean(), atu.isna().mean()
    ref, atu = ref.dropna(), atu.dropna()

    cortes = np.unique(np.quantile(ref, np.linspace(0, 1, faixas + 1)))
    if len(cortes) < 2:  # variável constante
        dist_ref = np.array([1.0])
        dist_atu = np.array([1.0])
    else:
        cortes[0], cortes[-1] = -np.inf, np.inf
        dist_ref = pd.cut(ref, cortes).value_counts(normalize=True, sort=False).to_numpy()
        dist_atu = pd.cut(atu, cortes).value_counts(normalize=True, sort=False).to_numpy()

    dist_ref = np.append(dist_ref * (1 - pct_vazio_ref), pct_vazio_ref)
    dist_atu = np.append(dist_atu * (1 - pct_vazio_atu), pct_vazio_atu)
    dist_ref = np.clip(dist_ref, 1e-4, None)
    dist_atu = np.clip(dist_atu, 1e-4, None)
    return float(np.sum((dist_atu - dist_ref) * np.log(dist_atu / dist_ref)))


def tabela_psi(X_ref: pd.DataFrame, X_atual: pd.DataFrame) -> pd.DataFrame:
    valores = {c: psi(X_ref[c], X_atual[c]) for c in X_ref.columns}
    tab = pd.Series(valores, name="psi").sort_values(ascending=False).to_frame()
    tab["situacao"] = pd.cut(tab["psi"], [-np.inf, 0.10, 0.25, np.inf],
                             labels=["estável", "moderado", "forte"])
    return tab
