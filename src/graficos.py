"""
graficos.py
===========
Gráficos do projeto, no mesmo visual do projeto de crédito. Cada função salva
um PNG em reports/figuras/, usado no README.
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import precision_recall_curve

from src import config

AZUL = "#3B5BDB"
LARANJA = "#E8590C"
CINZA = "#868E96"
VERDE = "#2B8A3E"

plt.rcParams.update({
    "figure.dpi": 120, "savefig.bbox": "tight", "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25, "font.size": 10,
})


def _salvar(fig, nome):
    config.PASTA_FIGURAS.mkdir(parents=True, exist_ok=True)
    caminho = config.PASTA_FIGURAS / nome
    fig.savefig(caminho)
    plt.close(fig)
    return caminho


def grafico_pr(y, scores: dict, taxa_fraude):
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for (nome, s), cor in zip(scores.items(), [AZUL, LARANJA, VERDE]):
        p, r, _ = precision_recall_curve(y, s)
        ax.plot(r, p, color=cor, lw=2, label=nome)
    ax.axhline(taxa_fraude, color=CINZA, ls="--", lw=1, label="Aleatório")
    ax.set_xlabel("Recall (fraudes pegas)")
    ax.set_ylabel("Precisão (alertas que eram fraude)")
    ax.set_title("Curva precisão x recall (período de teste)")
    ax.legend(loc="upper right")
    return _salvar(fig, "curva_pr.png")


def grafico_custo(curva, corte_escolhido, custo_sem_modelo):
    """Custo total conforme o número de alertas: o vale da curva é o ponto ótimo."""
    linha = curva.iloc[(curva["corte"] - corte_escolhido).abs().idxmin()]
    c = curva.iloc[: min(len(curva), int(linha["alertas"] * 4) + 100)]  # foca na região útil
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(c["alertas"], c["custo_total"] / 1e6, color=AZUL, lw=2)
    ax.set_xscale("log")  # escala log: mostra bem tanto 10 quanto 10.000 alertas
    ax.scatter([linha["alertas"]], [linha["custo_total"] / 1e6], color=LARANJA, zorder=3,
               label=f"Corte escolhido: {int(linha['alertas']):,} alertas".replace(",", "."))
    ax.axhline(custo_sem_modelo / 1e6, color=CINZA, ls="--", lw=1, label="Sem modelo")
    ax.set_xlabel("Quantidade de alertas no período")
    ax.set_ylabel("Custo total (milhões)")
    ax.set_title("Custo de fraude + custo de revisão")
    ax.legend()
    return _salvar(fig, "curva_custo.png")


def grafico_importancia(importancia):
    t = importancia.sort_values().tail(12)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.barh(t.index, t.values, color=AZUL)
    ax.set_title("Importância das variáveis (XGBoost)")
    return _salvar(fig, "importancia.png")


def grafico_psi(tabela):
    t = tabela.sort_values("psi")
    cores = [VERDE if v < 0.10 else (LARANJA if v < 0.25 else "#C92A2A") for v in t["psi"]]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.barh(t.index, t["psi"], color=cores)
    ax.axvline(0.10, color=CINZA, ls="--", lw=1)
    ax.axvline(0.25, color=CINZA, ls=":", lw=1)
    ax.set_title("Drift: PSI do treino para o período de teste")
    ax.set_xlabel("PSI  (tracejado = 0,10 moderado | pontilhado = 0,25 forte)")
    return _salvar(fig, "drift_psi.png")


def grafico_fraude_por_hora(df):
    t = df.groupby("hora_do_dia")[config.ALVO].mean() * 100
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.bar(t.index, t.values, color=LARANJA)
    ax.set_xlabel("Hora do dia")
    ax.set_ylabel("% de fraude")
    ax.set_title("Taxa de fraude por hora do dia")
    ax.set_xticks(range(0, 24, 2))
    return _salvar(fig, "fraude_por_hora.png")
