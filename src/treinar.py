"""
treinar.py
==========
Treina e avalia os modelos a partir da camada OURO. Rode antes o pipeline:

    python -m src.pipeline
    python -m src.treinar

Etapas:
    1. lê a camada ouro do DuckDB
    2. divide NO TEMPO: treino (passado) / validação / teste (futuro)
    3. treina XGBoost e Isolation Forest
    4. escolhe o ponto de corte que minimiza o custo (na validação)
    5. mede tudo no teste e compara com a regra atual do sistema
    6. calcula o drift (PSI)
    7. registra no MLflow e salva modelos, gráficos e relatório
"""

import json

import joblib
import numpy as np
import pandas as pd

from src import config, graficos
from src.drift import psi, tabela_psi
from src.metricas import avaliar_no_corte, curva_custo, escolher_corte, resumo_ranking
from src.modelos import (TEM_XGBOOST, importancia_xgboost, score_isolation_forest,
                         treinar_isolation_forest, treinar_xgboost)
from src.rastreio import TEM_MLFLOW, rodada


def num(n, casas=0):
    return f"{n:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v, casas=1):
    return f"{v * 100:.{casas}f}%".replace(".", ",")


def carregar_ouro() -> pd.DataFrame:
    import duckdb
    con = duckdb.connect(str(config.ARQUIVO_BANCO), read_only=True)
    df = con.execute("SELECT * FROM ouro_transacoes ORDER BY passo, id").df()
    con.close()
    return df


def dividir_no_tempo(df):
    """Os primeiros 60% das transações (no tempo) treinam, os 20% seguintes validam
    e os 20% finais testam. Cortamos por hora inteira, para uma hora não ficar dividida."""
    corte1 = df["passo"].quantile(config.PCT_TREINO)
    corte2 = df["passo"].quantile(config.PCT_TREINO + config.PCT_VALID)
    treino = df[df["passo"] <= corte1]
    valid = df[(df["passo"] > corte1) & (df["passo"] <= corte2)]
    teste = df[df["passo"] > corte2]
    return treino, valid, teste


def horas(parte):
    return parte["passo"].max() - parte["passo"].min() + 1


def main(df=None):
    config.PASTA_MODELOS.mkdir(exist_ok=True)
    config.PASTA_FIGURAS.mkdir(parents=True, exist_ok=True)
    for antigo in config.PASTA_FIGURAS.glob("*.png"):
        antigo.unlink()

    # 1 e 2 ---------------------------------------------------------------
    print("1/6 Lendo a camada ouro e dividindo no tempo...")
    if df is None:
        df = carregar_ouro()
    treino, valid, teste = dividir_no_tempo(df)
    V, A = config.VARIAVEIS_REALISTAS, config.ALVO
    V_todas = config.VARIAVEIS
    for nome, parte in [("treino", treino), ("validação", valid), ("teste", teste)]:
        print(f"    {nome:<10} horas {parte['passo'].min()}-{parte['passo'].max()} | "
              f"{num(len(parte))} transações | {num(parte[A].sum())} fraudes ({pct(parte[A].mean(), 2)})")

    # 3 -------------------------------------------------------------------
    nome_sup = "XGBoost" if TEM_XGBOOST else "HistGradientBoosting"
    print(f"2/6 Treinando {nome_sup} (supervisionado)...")
    xgb = treinar_xgboost(treino[V], treino[A], valid[V], valid[A])
    nome_todas = f"{nome_sup} com todas as variáveis"
    print(f"    ...e a versão de comparação: {nome_todas}")
    xgb_todas = treinar_xgboost(treino[V_todas], treino[A], valid[V_todas], valid[A])
    print("3/6 Treinando Isolation Forest (não supervisionado)...")
    iso = treinar_isolation_forest(treino[V])

    scores_valid = {nome_sup: xgb.predict_proba(valid[V])[:, 1],
                    "Isolation Forest": score_isolation_forest(iso, valid[V]),
                    nome_todas: xgb_todas.predict_proba(valid[V_todas])[:, 1]}
    scores_teste = {nome_sup: xgb.predict_proba(teste[V])[:, 1],
                    "Isolation Forest": score_isolation_forest(iso, teste[V]),
                    nome_todas: xgb_todas.predict_proba(teste[V_todas])[:, 1]}

    # 4 e 5 ---------------------------------------------------------------
    print("4/6 Escolhendo o ponto de corte pelo custo e avaliando no teste...")
    h_teste = horas(teste)
    resultados, rankings, cortes = {}, {}, {}
    for nome in scores_teste:
        cortes[nome] = escolher_corte(valid[A], scores_valid[nome], valid["valor"])
        resultados[nome] = avaliar_no_corte(teste[A], scores_teste[nome], teste["valor"],
                                            cortes[nome], h_teste)
        rankings[nome] = resumo_ranking(teste[A], scores_teste[nome])

    # Comparações de negócio no mesmo período de teste
    resultados["Regra atual do sistema"] = avaliar_no_corte(
        teste[A], teste["sinalizada_regra_atual"], teste["valor"], 0.5, h_teste)
    resultados["Sem nenhum controle"] = avaliar_no_corte(
        teste[A], np.zeros(len(teste)), teste["valor"], 1.0, h_teste)

    tab = pd.DataFrame(resultados).T
    for nome, r in resultados.items():
        print(f"    {nome:<24} pega {pct(r['pct_valor_pego'])} do valor fraudado | "
              f"{num(r['alertas_por_dia'])} alertas/dia | precisão {pct(r['precisao'])}")

    # 6 -------------------------------------------------------------------
    print("5/6 Calculando drift (PSI) do treino para o teste...")
    drift = tabela_psi(treino[V], teste[V])
    psi_score = psi(xgb.predict_proba(treino[V])[:, 1], scores_teste[nome_sup])
    print(f"    variáveis com drift forte: {(drift['situacao'] == 'forte').sum()} | "
          f"PSI do score do modelo: {psi_score:.3f}")

    # 7 -------------------------------------------------------------------
    print(f"6/6 Salvando{' e registrando no MLflow' if TEM_MLFLOW else ''}...")
    curva = curva_custo(teste[A], scores_teste[nome_sup], teste["valor"])
    importancia = importancia_xgboost(xgb, V)
    figs = [
        graficos.grafico_pr(teste[A], scores_teste, teste[A].mean()),
        graficos.grafico_custo(curva, cortes[nome_sup], resultados["Sem nenhum controle"]["custo_total"]),
        graficos.grafico_psi(drift),
        graficos.grafico_fraude_por_hora(df),
    ]
    if len(importancia):
        figs.append(graficos.grafico_importancia(importancia))

    joblib.dump(xgb, config.PASTA_MODELOS / "xgboost.joblib")
    joblib.dump(iso, config.PASTA_MODELOS / "isolation_forest.joblib")

    # Arquivos pequenos para o painel (não precisa carregar milhões de linhas)
    amostra_curva = curva.iloc[np.unique(np.geomspace(1, len(curva), 400).astype(int) - 1)]
    amostra_curva.to_csv(config.PASTA_MODELOS / "curva_custo_teste.csv", index=False)
    top = teste.assign(score=scores_teste[nome_sup]).nlargest(300, "score")
    top[["id", "passo", "tipo", "valor", "saldo_origem_antes", "saldo_origem_depois",
         "cliente_destino", "destino_qtd_24h", "score", A]].to_csv(
        config.PASTA_MODELOS / "top_alertas_teste.csv", index=False)
    drift.to_csv(config.PASTA_MODELOS / "drift_psi.csv")
    resumo = {
        "modelo": nome_sup, "corte": cortes[nome_sup], "custo_por_alerta": config.CUSTO_POR_ALERTA,
        "horas_teste": int(h_teste), "ranking": rankings, "resultados": resultados,
        "psi_score": psi_score,
    }
    with open(config.PASTA_MODELOS / "resumo.json", "w", encoding="utf-8") as f:
        json.dump(resumo, f, indent=2, ensure_ascii=False, default=float)

    for nome in scores_teste:
        with rodada(nome) as r:
            r.parametros({"modelo": nome, "custo_por_alerta": config.CUSTO_POR_ALERTA,
                          "n_variaveis": len(V), "corte": cortes[nome]})
            r.metricas({**{k.replace("-", "_"): v for k, v in rankings[nome].items()},
                        "recall": resultados[nome]["recall"],
                        "precisao": resultados[nome]["precisao"],
                        "pct_valor_pego": resultados[nome]["pct_valor_pego"],
                        "custo_total": resultados[nome]["custo_total"]})
            for fig in figs:
                r.arquivo(fig)

    escrever_relatorio(df, treino, valid, teste, rankings, tab, drift, psi_score, importancia, nome_sup)
    print("Pronto! Veja reports/resultados.md e reports/figuras/.")


def escrever_relatorio(df, treino, valid, teste, rankings, tab, drift, psi_score, importancia, nome_sup):
    def md(t, **kw):
        try:
            # disable_numparse: mantém "34.300" como texto (senão vira 34,3)
            return t.to_markdown(disable_numparse=True, **kw)
        except ImportError:
            return "```\n" + t.to_string(**kw) + "\n```"

    A = config.ALVO
    divisao = pd.DataFrame({
        "horas": [f"{p['passo'].min()} a {p['passo'].max()}" for p in (treino, valid, teste)],
        "transações": [num(len(p)) for p in (treino, valid, teste)],
        "fraudes": [num(p[A].sum()) for p in (treino, valid, teste)],
        "taxa de fraude": [pct(p[A].mean(), 2) for p in (treino, valid, teste)],
    }, index=["treino", "validação", "teste"])

    rk = pd.DataFrame(rankings).T.map(lambda v: num(v, 3))

    neg = pd.DataFrame({
        "valor fraudado pego": tab["pct_valor_pego"].map(pct),
        "fraudes pegas": [f"{int(a)} de {int(b)}" for a, b in zip(tab["fraudes_pegas"], tab["fraudes"])],
        "alertas por dia": tab["alertas_por_dia"].map(lambda v: num(v)),
        "precisão": tab["precisao"].map(pct),
        "custo total": tab["custo_total"].map(lambda v: num(v)),
    })

    sem = tab.loc["Sem nenhum controle", "custo_total"]
    economia = 1 - tab.loc[nome_sup, "custo_total"] / sem if sem else 0

    drift_fmt = drift.copy()
    drift_fmt["psi"] = drift_fmt["psi"].map(lambda v: num(v, 3))

    texto = f"""# Resultados (gerado automaticamente por src/treinar.py)

Base: {num(len(df))} transações TRANSFER e CASH_OUT, {num(df[A].sum())} fraudes ({pct(df[A].mean(), 2)}).
Custo considerado por alerta revisado: {num(config.CUSTO_POR_ALERTA)}.

## 1. Divisão no tempo

{md(divisao)}

## 2. Qualidade do ranking (período de teste)

{md(rk)}

PR-AUC de um modelo aleatório = taxa de fraude do teste ({pct(teste[A].mean(), 2)}).

## 3. Resultado de negócio (período de teste)

{md(neg)}

O {nome_sup} reduz o custo total em **{pct(economia)}** em relação a não ter nenhum controle.

## 4. Drift (PSI treino -> teste)

PSI do score do modelo: **{num(psi_score, 3)}**

{md(drift_fmt)}

## 5. Importância das variáveis ({nome_sup})

{md(importancia.round(4).to_frame("importancia")) if len(importancia) else "(indisponível)"}
"""
    (config.PASTA_RELATORIOS / "resultados.md").write_text(texto, encoding="utf-8")

    # ---- Atualiza o README sozinho, entre as marcações RESULTADOS ----------
    bloco = f"""Período de teste: horas {teste['passo'].min()} a {teste['passo'].max()} da simulação \
({num(len(teste))} transações, {num(teste[A].sum())} fraudes). Nenhuma delas foi vista no treino.

| | Valor fraudado evitado | Fraudes pegas | Alertas por dia | Precisão |
|---|---|---|---|---|
| **{nome_sup}** | **{pct(tab.loc[nome_sup, 'pct_valor_pego'])}** | {int(tab.loc[nome_sup, 'fraudes_pegas'])} de {int(tab.loc[nome_sup, 'fraudes'])} | {num(tab.loc[nome_sup, 'alertas_por_dia'])} | {pct(tab.loc[nome_sup, 'precisao'])} |
| Isolation Forest | {pct(tab.loc['Isolation Forest', 'pct_valor_pego'])} | {int(tab.loc['Isolation Forest', 'fraudes_pegas'])} de {int(tab.loc['Isolation Forest', 'fraudes'])} | {num(tab.loc['Isolation Forest', 'alertas_por_dia'])} | {pct(tab.loc['Isolation Forest', 'precisao'])} |
| {nome_sup} com todas as variáveis (vazamento) | {pct(tab.loc[nome_sup + ' com todas as variáveis', 'pct_valor_pego'])} | {int(tab.loc[nome_sup + ' com todas as variáveis', 'fraudes_pegas'])} de {int(tab.loc[nome_sup + ' com todas as variáveis', 'fraudes'])} | {num(tab.loc[nome_sup + ' com todas as variáveis', 'alertas_por_dia'])} | {pct(tab.loc[nome_sup + ' com todas as variáveis', 'precisao'])} |
| Regra atual do sistema | {pct(tab.loc['Regra atual do sistema', 'pct_valor_pego'])} | {int(tab.loc['Regra atual do sistema', 'fraudes_pegas'])} de {int(tab.loc['Regra atual do sistema', 'fraudes'])} | {num(tab.loc['Regra atual do sistema', 'alertas_por_dia'])} | {pct(tab.loc['Regra atual do sistema', 'precisao'])} |

- **PR-AUC:** {num(rankings[nome_sup]['PR-AUC'], 3)} no {nome_sup} contra {num(rankings['Isolation Forest']['PR-AUC'], 3)} no Isolation Forest (um modelo aleatório teria {num(teste[A].mean(), 4)}).
- **Custo total** (fraude que passou + {num(config.CUSTO_POR_ALERTA)} por alerta revisado): **{pct(economia)} menor** do que sem nenhum controle.
- **Drift:** PSI do score do modelo entre treino e teste de {num(psi_score, 3)} ({'estável' if psi_score < 0.10 else 'moderado' if psi_score < 0.25 else 'forte'})."""
    readme = config.RAIZ / "README.md"
    if readme.exists():
        conteudo = readme.read_text(encoding="utf-8")
        ini, fim = "<!-- RESULTADOS:INICIO -->", "<!-- RESULTADOS:FIM -->"
        if ini in conteudo and fim in conteudo:
            antes, resto = conteudo.split(ini, 1)
            _, depois = resto.split(fim, 1)
            readme.write_text(f"{antes}{ini}\n{bloco}\n{fim}{depois}", encoding="utf-8")
            print("    README.md atualizado com os resultados")


if __name__ == "__main__":
    main()
