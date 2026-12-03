"""
metricas.py
===========
Métricas de fraude. Aqui a acurácia não serve para nada: com 0,3% de fraudes,
um modelo que diz "nunca é fraude" acerta 99,7% e não pega nenhum golpe.

PR-AUC (área sob a curva precisão x recall)
    Resume, numa nota de 0 a 1, o equilíbrio entre:
    - recall:   de todas as fraudes, quantas o modelo pegou?
    - precisão: de todos os alertas, quantos eram fraude de verdade?
    Um modelo aleatório tem PR-AUC igual à taxa de fraude (~0,003). É a métrica
    certa quando o evento é raro.

Custo
    O que interessa ao banco: quanto dinheiro se perde. Cada fraude não pega
    custa o valor dela; cada alerta custa uma revisão (config.CUSTO_POR_ALERTA).
    O ponto de corte é escolhido para MINIMIZAR esse custo total.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from src import config


def curva_custo(y, score, valor, custo_alerta=config.CUSTO_POR_ALERTA) -> pd.DataFrame:
    """
    Ordena as transações da mais suspeita para a menos suspeita e calcula,
    para cada quantidade k de alertas, o custo total se alertássemos as k primeiras.
    """
    y = np.asarray(y)
    valor = np.asarray(valor)
    ordem = np.argsort(-np.asarray(score), kind="stable")
    y_o, v_o, s_o = y[ordem], valor[ordem], np.asarray(score)[ordem]

    valor_fraude_total = (v_o * y_o).sum()
    k = np.arange(1, len(y) + 1)
    fraudes_pegas = np.cumsum(y_o)
    valor_pego = np.cumsum(v_o * y_o)
    custo = (valor_fraude_total - valor_pego) + custo_alerta * k

    return pd.DataFrame({
        "alertas": k,
        "corte": s_o,
        "fraudes_pegas": fraudes_pegas,
        "precisao": fraudes_pegas / k,
        "recall": fraudes_pegas / max(y.sum(), 1),
        "pct_valor_pego": valor_pego / max(valor_fraude_total, 1),
        "custo_total": custo,
    })


def escolher_corte(y, score, valor) -> float:
    """Ponto de corte que minimiza o custo total (escolhido na VALIDAÇÃO)."""
    curva = curva_custo(y, score, valor)
    melhor = curva.loc[curva["custo_total"].idxmin()]
    return float(melhor["corte"])


def avaliar_no_corte(y, score, valor, corte, horas, custo_alerta=config.CUSTO_POR_ALERTA) -> dict:
    """Resultado de negócio ao aplicar um ponto de corte."""
    y = np.asarray(y)
    valor = np.asarray(valor)
    alerta = np.asarray(score) >= corte
    pegas = alerta & (y == 1)
    valor_fraude = (valor * y).sum()
    perdido = valor_fraude - valor[pegas].sum()
    return {
        "alertas": int(alerta.sum()),
        "alertas_por_dia": float(alerta.sum() / max(horas / 24, 1e-9)),
        "fraudes": int(y.sum()),
        "fraudes_pegas": int(pegas.sum()),
        "recall": float(pegas.sum() / max(y.sum(), 1)),
        "precisao": float(pegas.sum() / max(alerta.sum(), 1)),
        "valor_fraude_total": float(valor_fraude),
        "pct_valor_pego": float(valor[pegas].sum() / max(valor_fraude, 1)),
        "custo_total": float(perdido + custo_alerta * alerta.sum()),
    }


def resumo_ranking(y, score) -> dict:
    return {
        "PR-AUC": round(float(average_precision_score(y, score)), 4),
        "ROC-AUC": round(float(roc_auc_score(y, score)), 4),
    }
