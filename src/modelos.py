"""
modelos.py
==========
Dois jeitos de achar fraude:

1. XGBOOST (supervisionado)
   Aprende com exemplos de fraudes que já aconteceram e foram marcadas.
   Costuma ser muito preciso, mas só reconhece golpes parecidos com os do passado.

2. ISOLATION FOREST (não supervisionado)
   Não usa a marcação de fraude: procura transações "estranhas", que ficam
   isoladas das demais. Serve para golpes novos, que ainda não têm histórico.
   Funciona assim: corta os dados aleatoriamente várias vezes; o que é
   isolado com poucos cortes é raro e, portanto, suspeito.

A pergunta do projeto: quanto se ganha tendo exemplos rotulados de fraude?
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from src import config

try:
    from xgboost import XGBClassifier
    TEM_XGBOOST = True
except ImportError:  # pragma: no cover
    from sklearn.ensemble import HistGradientBoostingClassifier
    TEM_XGBOOST = False


def treinar_xgboost(X_treino, y_treino, X_valid, y_valid):
    """
    Treina com "parada antecipada": adiciona árvores enquanto a PR-AUC na
    validação melhora, e para quando ela estaciona por 100 rodadas.

    Não usamos rebalanceamento (como scale_pos_weight ou SMOTE): o ponto de
    corte já é escolhido pelo custo, e manter a proporção real deixa as
    probabilidades mais fiéis.
    """
    if TEM_XGBOOST:
        modelo = XGBClassifier(
            n_estimators=3000,
            learning_rate=0.05,
            max_depth=6,
            min_child_weight=5,
            subsample=0.8,
            colsample_bytree=0.8,
            tree_method="hist",
            eval_metric="aucpr",
            early_stopping_rounds=100,
            random_state=config.SEMENTE,
            n_jobs=-1,
        )
        modelo.fit(X_treino, y_treino, eval_set=[(X_valid, y_valid)], verbose=False)
    else:
        modelo = HistGradientBoostingClassifier(
            learning_rate=0.05, max_iter=1000, max_depth=6,
            early_stopping=True, n_iter_no_change=50, scoring="average_precision",
            random_state=config.SEMENTE,
        )
        modelo.fit(X_treino, y_treino)
    return modelo


def importancia_xgboost(modelo, colunas) -> pd.Series:
    if hasattr(modelo, "feature_importances_"):
        return pd.Series(modelo.feature_importances_, index=colunas).sort_values(ascending=False)
    return pd.Series(dtype=float)


def _preparar_iforest(X):
    # O Isolation Forest não aceita valores vazios: trocamos por -1
    return X.fillna(-1)


def treinar_isolation_forest(X_treino, n_amostra=200_000):
    """
    Treina numa amostra (o algoritmo não precisa de milhões de linhas para
    aprender o que é "normal"). Repare: o alvo (y) NÃO é usado.
    """
    amostra = X_treino.sample(min(n_amostra, len(X_treino)), random_state=config.SEMENTE)
    modelo = IsolationForest(n_estimators=300, random_state=config.SEMENTE, n_jobs=-1)
    modelo.fit(_preparar_iforest(amostra))
    return modelo


def score_isolation_forest(modelo, X) -> np.ndarray:
    """Quanto MAIOR, mais estranha (suspeita) é a transação."""
    return -modelo.score_samples(_preparar_iforest(X))
