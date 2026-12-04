"""
app/streamlit_app.py
====================
Painel de monitoramento de fraude: mostra o resultado do modelo no período de
teste e deixa você simular a capacidade da equipe de análise.

Para rodar, na raiz do projeto (depois de rodar o pipeline e o treino):
    streamlit run app/streamlit_app.py

Mesmo visual do simulador do projeto de crédito.
"""

import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import altair as alt
import pandas as pd
import streamlit as st

from src import config

# =============================================================================
# Paleta
# =============================================================================
CARTAO = "#121933"
BORDA = "#232C4D"
TEXTO = "#E6E8F0"
SUAVE = "#8B93B0"
DESTAQUE = "#8B9CFF"
POSITIVO = "#4ADE80"
NEGATIVO = "#FF8A65"


def html(codigo: str):
    """Mostra HTML (sem recuo nas linhas, senão o Streamlit mostra como código)."""
    limpo = "\n".join(l.strip() for l in codigo.splitlines() if l.strip())
    st.markdown(limpo, unsafe_allow_html=True)


def br(numero, casas=0):
    texto = f"{numero:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v, casas=1):
    return br(v * 100, casas) + "%"


# =============================================================================
# Dados (gerados pelo src/treinar.py)
# =============================================================================
@st.cache_data
def carregar():
    pasta = config.PASTA_MODELOS
    if not (pasta / "resumo.json").exists():
        return None
    resumo = json.loads((pasta / "resumo.json").read_text(encoding="utf-8"))
    curva = pd.read_csv(pasta / "curva_custo_teste.csv")
    top = pd.read_csv(pasta / "top_alertas_teste.csv")
    drift = pd.read_csv(pasta / "drift_psi.csv", index_col=0)
    return resumo, curva, top, drift


st.set_page_config(page_title="Detecção de Fraude | Elias Silva", page_icon="◈", layout="wide")

html(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
html, body, p, label, input, li, .stMarkdown {{ font-family: 'Manrope', sans-serif !important; }}
.block-container {{ padding: 2rem 3rem; max-width: 1700px; }}
.rotulo {{ font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; letter-spacing: 0.14em;
           color: {SUAVE}; text-transform: uppercase; margin: 0.4rem 0 0.6rem 0; }}
.cartao {{ background: {CARTAO}; border: 1px solid {BORDA}; border-radius: 16px; padding: 1.3rem 1.5rem; height: 100%; }}
.numero {{ font-family: 'Space Grotesk', sans-serif; font-size: 2.6rem; font-weight: 600; line-height: 1.05; color: {TEXTO}; }}
.legenda {{ color: {SUAVE}; font-size: 0.85rem; margin-top: 0.4rem; }}
</style>
""")

# Logo: um escudo com um ponto de alerta
LOGO = f"""
<svg width="40" height="40" viewBox="0 0 40 40" xmlns="http://www.w3.org/2000/svg">
<rect width="40" height="40" rx="11" fill="{DESTAQUE}" fill-opacity="0.14"/>
<path d="M20 9l9 3.5v7c0 5.6-3.8 9.6-9 11.5-5.2-1.9-9-5.9-9-11.5v-7L20 9z" stroke="{DESTAQUE}" stroke-width="2.4" fill="none" stroke-linejoin="round"/>
<circle cx="20" cy="20" r="2.6" fill="{NEGATIVO}"/>
</svg>
"""
html(f"""
<div style="display:flex; align-items:center; gap:14px;">
{LOGO}
<div>
<div style="font-family:'Space Grotesk',sans-serif; font-size:1.55rem; font-weight:600; color:{TEXTO}; line-height:1.1;">Detecção de Fraude</div>
<div class="rotulo" style="margin:0.2rem 0 0 0;">Painel de monitoramento · Pipeline medalhão + XGBoost</div>
</div>
</div>
<p style="color:{SUAVE}; max-width:820px; margin:0.8rem 0 1.6rem 0;">
Resultado do modelo no período de teste (as últimas horas da base, que o modelo nunca viu).
Ajuste a capacidade da equipe de análise e veja quanto da fraude é evitada.
</p>
""")

dados = carregar()
if dados is None:
    st.warning("Rode antes: python -m src.pipeline e python -m src.treinar")
    st.stop()
resumo, curva, top, drift = dados
modelo = resumo["modelo"]
r_mod = resumo["resultados"][modelo]
r_regra = resumo["resultados"]["Regra atual do sistema"]
dias = resumo["horas_teste"] / 24

# =============================================================================
# Linha 1: indicadores
# =============================================================================
def cartao(rotulo, valor, legenda, cor=TEXTO):
    return f"""
<div class="cartao">
<div class="rotulo" style="margin-top:0;">{rotulo}</div>
<div class="numero" style="color:{cor};">{valor}</div>
<div class="legenda">{legenda}</div>
</div>"""

c1, c2, c3, c4 = st.columns(4, gap="medium")
with c1:
    html(cartao("Valor fraudado evitado", pct(r_mod["pct_valor_pego"]),
                f"Regra atual do sistema: {pct(r_regra['pct_valor_pego'])}", POSITIVO))
with c2:
    html(cartao("Fraudes pegas", f"{br(r_mod['fraudes_pegas'])} de {br(r_mod['fraudes'])}",
                f"Recall de {pct(r_mod['recall'])}"))
with c3:
    html(cartao("Alertas por dia", br(r_mod["alertas_por_dia"]),
                f"Precisão: {pct(r_mod['precisao'])} dos alertas eram fraude"))
with c4:
    rk = resumo["ranking"][modelo]
    html(cartao("PR-AUC", br(rk["PR-AUC"], 3),
                f"Isolation Forest: {br(resumo['ranking']['Isolation Forest']['PR-AUC'], 3)}", DESTAQUE))

st.write("")

# =============================================================================
# Linha 2: simulação de capacidade | maiores alertas
# =============================================================================
col_sim, col_top = st.columns([1, 1.2], gap="large")

with col_sim:
    html('<div class="rotulo">Simule a capacidade da equipe</div>')
    capacidade = st.number_input("Quantos alertas a equipe consegue revisar por dia?",
                                 min_value=1, max_value=100_000,
                                 value=int(max(1, round(r_mod["alertas_por_dia"]))), step=50)
    alvo = capacidade * dias
    linha = curva.iloc[(curva["alertas"] - alvo).abs().idxmin()]
    html(f"""
<div class="cartao" style="margin-top:0.6rem;">
<div style="display:flex; gap:2.2rem; flex-wrap:wrap;">
<div><div class="rotulo" style="margin:0;">Valor fraudado evitado</div>
<div class="numero" style="font-size:1.8rem; color:{POSITIVO};">{pct(linha['pct_valor_pego'])}</div></div>
<div><div class="rotulo" style="margin:0;">Fraudes pegas</div>
<div class="numero" style="font-size:1.8rem;">{pct(linha['recall'])}</div></div>
<div><div class="rotulo" style="margin:0;">Precisão</div>
<div class="numero" style="font-size:1.8rem;">{pct(linha['precisao'])}</div></div>
</div>
<div class="legenda">Custo total no período: R$ {br(linha['custo_total'])} (fraude que passou + R$ {br(resumo['custo_por_alerta'])} por alerta revisado)</div>
</div>
""")
    dados_curva = curva.assign(alertas_dia=curva["alertas"] / dias,
                               valor_pego=curva["pct_valor_pego"] * 100)
    linha_chart = (
        alt.Chart(dados_curva).mark_line(color=DESTAQUE, strokeWidth=2.5)
        .encode(x=alt.X("alertas_dia:Q", scale=alt.Scale(type="log"), title="Alertas por dia (escala log)",
                          axis=alt.Axis(values=[1, 10, 100, 1000, 10000, 100000],
                                        labelExpr="replace(format(datum.value, ',.0f'), ',', '.')")),
                y=alt.Y("valor_pego:Q", title="% do valor fraudado evitado",
                          axis=alt.Axis(labelExpr="format(datum.value, '.0f') + '%'")),
                tooltip=[alt.Tooltip("alertas_dia:Q", format=",.0f", title="Alertas/dia"),
                         alt.Tooltip("valor_pego:Q", format=".1f", title="% evitado")])
    )
    ponto = alt.Chart(pd.DataFrame({"x": [capacidade], "y": [linha["pct_valor_pego"] * 100]})).mark_point(
        color=NEGATIVO, size=120, filled=True).encode(x="x:Q", y="y:Q")
    grafico = ((linha_chart + ponto).properties(height=260, background="transparent")
               .configure_axis(labelFont="Manrope", titleFont="Manrope", labelColor=SUAVE,
                               titleColor=SUAVE, gridColor=BORDA, domain=False)
               .configure_view(strokeWidth=0))
    st.altair_chart(grafico, width="stretch", theme=None)

with col_top:
    html('<div class="rotulo">Transações mais suspeitas do período</div>')
    tabela = top.head(50).assign(
        Hora=top["passo"], Tipo=top["tipo"].map({"TRANSFER": "Transferência", "CASH_OUT": "Saque"}),
        Valor=top["valor"].map(lambda v: br(v)),
        **{"Zerou a conta": (top["saldo_origem_antes"] > 0) & (top["saldo_origem_depois"] == 0)},
        Score=top["score"].map(lambda v: br(v, 3)),
        **{"Era fraude?": top[config.ALVO].map({1: "Sim", 0: "Não"})},
    )[["Hora", "Tipo", "Valor", "Zerou a conta", "Score", "Era fraude?"]]
    st.dataframe(tabela, hide_index=True, height=430, width="stretch")

# =============================================================================
# Linha 3: drift
# =============================================================================
html('<div class="rotulo" style="margin-top:1.4rem;">Drift das variáveis (PSI treino → teste)</div>')
d = drift.reset_index().rename(columns={drift.index.name or "index": "variavel"})
d["variavel"] = d["variavel"].map(config.DESCRICOES).fillna(d["variavel"])
graf_drift = (
    alt.Chart(d).mark_bar(cornerRadius=4, height=14)
    .encode(x=alt.X("psi:Q", title="PSI  (até 0,10 estável · 0,10–0,25 moderado · acima de 0,25 forte)",
                    axis=alt.Axis(tickCount=8, labelExpr="replace(format(datum.value, '.2f'), '.', ',')")),
            y=alt.Y("variavel:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
            color=alt.condition("datum.psi < 0.10", alt.value(DESTAQUE), alt.value(NEGATIVO)))
    .properties(height=30 * len(d), background="transparent")
    .configure_axis(labelFont="Manrope", titleFont="Manrope", labelColor=SUAVE, titleColor=SUAVE,
                    gridColor=BORDA, domain=False, ticks=False)
    .configure_view(strokeWidth=0)
)
st.altair_chart(graf_drift, width="stretch", theme=None)

html(f"""
<p style="color:{SUAVE}; font-size:0.8rem; margin-top:2rem; text-align:center;">
Projeto de portfólio · Dados: PaySim (Kaggle, dados sintéticos) · Elias Silva
</p>
""")