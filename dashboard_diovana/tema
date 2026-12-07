"""Tema visual do painel DEMEI (mesmo estilo da apresentação).

Uso no app.py:
    from tema import CORES, aplicar_tema
    aplicar_tema()

Paleta: verde-floresta institucional do projeto original, com visual novo
(cartões de vidro, Manrope, animações leves). Âmbar só para a estação
selecionada no mapa e para avisos.
"""
from __future__ import annotations

import streamlit as st

CORES = {
    "verde": "#31572c",
    "verde_escuro": "#244323",
    "verde_hover": "#173317",
    "tinta": "#263226",
    "ambar": "#d97706",
    "faixa": "rgba(212,163,115,.22)",
}

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800&display=swap');
:root {
  --o: #31572c; --od: #244323; --oh: #173317;
  --ink: #263226; --muted: #505b4b;
  --page: #f4f3eb;
  --glass: rgba(255,255,255,.72); --rim: rgba(38,50,38,.16);
  --shadow: 0 10px 30px rgba(120,80,50,.12);
  --focus: #155eef; --ease: cubic-bezier(.16,1,.3,1);
}
html, body, [class*="css"], button, input, textarea, select {
  font-family: Manrope, Arial, "Segoe UI", sans-serif; font-size: 17px;
}
.stApp {
  color: var(--ink);
  background: var(--page);
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"] { display: none; }
[data-testid="stToolbar"] { pointer-events: none; }
[data-testid="stExpandSidebarButton"], [data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] { color: var(--ink) !important; opacity: 1 !important; pointer-events: auto; }
a[href="#stMain"] { color: var(--ink) !important; background: #fff !important; border: 1px solid var(--rim); border-radius: 8px; padding: .25rem .6rem; }
[data-testid="stSidebar"] { background: rgba(255,255,255,.6); border-right: 1px solid var(--rim); backdrop-filter: blur(14px); }
[data-testid="stSidebar"] .block-container { padding-top: 1.3rem; }
.block-container { max-width: 1500px; padding-top: 1.4rem; padding-bottom: 2.5rem; }

h1, h2, h3 { color: var(--ink); letter-spacing: -.03em; }
h1 { font-size: 2.6rem !important; font-weight: 800 !important; line-height: 1.08 !important; letter-spacing: -.035em !important; }
h2 { font-size: 1.5rem !important; font-weight: 800 !important; }
h3 { font-size: 1.25rem !important; font-weight: 700 !important; }
p, label, [data-testid="stMarkdownContainer"] { color: var(--ink); }
[data-testid="stCaptionContainer"] { color: var(--muted) !important; font-size: .96rem; line-height: 1.45; }
[data-testid="stWidgetLabel"] p { color: var(--ink) !important; font-size: 1rem; font-weight: 700; }

/* Cabeçalho */
.hero-kicker { color: var(--od); font-size: .85rem; font-weight: 800; letter-spacing: .12em; margin: 0 0 .35rem; font-family: "Geist Mono", ui-monospace, monospace; }
.hero-subtitle { color: var(--muted); font-size: 1.1rem; line-height: 1.5; margin: .4rem 0 .6rem; }
.status-ok { display: inline-block; color: var(--ink); background: #e8f3e6; border: 1px solid #9fc79a; border-radius: 999px; padding: .35rem .8rem; font-size: .92rem; font-weight: 700; }
.status-ok::before { content: "● "; color: #2f7d32; }
.status-off { display: inline-block; color: #7a1d1d; background: #fff0ef; border: 1px solid #d7a09c; border-radius: 999px; padding: .35rem .8rem; font-size: .92rem; font-weight: 700; }

/* Cartões de vidro */
[data-testid="stVerticalBlockBorderWrapper"] > div {
  background: var(--glass); border: 1px solid rgba(49,87,44,.35); border-radius: 22px;
  padding: 1.1rem 1.2rem; box-shadow: var(--shadow), 0 0 40px rgba(49,87,44,.12);
  backdrop-filter: blur(14px);
}
[data-testid="stForm"] { border: 0; padding: 0; }
.kpi-card { background: var(--glass); border: 1px solid var(--rim); border-radius: 18px; padding: .75rem .95rem; margin-bottom: .6rem; box-shadow: var(--shadow); backdrop-filter: blur(14px); }
.kpi-label { color: var(--muted); font-size: .78rem; font-weight: 800; text-transform: uppercase; letter-spacing: .08em; font-family: "Geist Mono", ui-monospace, monospace; }
.kpi-value { color: var(--ink); font-size: 1.45rem; font-weight: 800; margin-top: .15rem; letter-spacing: -.02em; }
[data-testid="stMetricValue"] { font-weight: 800 !important; font-size: 2.6rem !important; letter-spacing: -.03em; color: var(--ink) !important; }
[data-testid="stMetricLabel"] p { color: var(--muted) !important; font-weight: 600; }
.trend-pill { display: inline-block; background: rgba(49,87,44,.1); color: var(--oh); border: 1px solid rgba(36,67,35,.35); border-radius: 999px; padding: .3rem .75rem; font-size: .9rem; font-weight: 700; margin: .35rem 0 .65rem; }

/* Expanders, campos e abas */
[data-testid="stExpander"] { border: 1px solid var(--rim) !important; border-radius: 18px !important; background: var(--glass) !important; backdrop-filter: blur(14px); }
[data-testid="stExpander"] summary { background-color: transparent !important; color: var(--ink) !important; border-radius: 16px; }
[data-testid="stExpander"] summary:hover { background-color: rgba(49,87,44,.08) !important; }
[data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color: var(--od) !important; }
[data-testid="stDateInput"] input, [data-baseweb="select"] > div, [data-testid="stTextInput"] input {
  background-color: rgba(255,255,255,.9) !important; color: var(--ink) !important; border-radius: 14px !important;
}
[data-baseweb="tab-list"] { gap: .5rem; border-bottom: 1px solid var(--rim); }
[data-baseweb="tab"] { background: transparent !important; color: var(--muted) !important; font-weight: 700; padding: .5rem 1rem; }
[aria-selected="true"][data-baseweb="tab"] { color: var(--od) !important; border-bottom: 3px solid var(--o) !important; }

/* Botões */
div.stButton > button:not([kind="primary"]), div.stFormSubmitButton > button:not([kind="primary"]), .stDownloadButton button {
  background: rgba(255,255,255,.9) !important; border: 1px solid rgba(36,67,35,.55) !important; color: var(--ink) !important;
  min-height: 2.65rem; font-size: .98rem; font-weight: 700; border-radius: 14px; transition: all .4s var(--ease);
}
div.stButton > button:not([kind="primary"]):hover, div.stFormSubmitButton > button:not([kind="primary"]):hover, .stDownloadButton button:hover {
  background: rgba(49,87,44,.1) !important; border-color: var(--od) !important; color: var(--oh) !important;
}
div.stButton > button p, div.stFormSubmitButton > button p, .stDownloadButton button p { color: inherit !important; }
div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] {
  background: var(--od) !important; border-color: var(--od) !important; color: #fff !important; min-height: 2.75rem; font-size: 1rem; font-weight: 800; border-radius: 14px;
}
div.stButton > button[kind="primary"] p, div.stFormSubmitButton > button[kind="primary"] p { color: #fff !important; }
div.stButton > button[kind="primary"]:hover, div.stFormSubmitButton > button[kind="primary"]:hover { background: var(--oh) !important; border-color: var(--oh) !important; }

/* Alertas (aviso de dado antigo em amarelo, distinto do laranja de destaque) */
[data-testid="stAlertContainer"] { background: #fff !important; border: 1px solid var(--rim) !important; border-radius: 16px !important; color: var(--ink) !important; }
[data-testid="stAlertContainer"] [data-testid^="stAlertContent"] { background: transparent !important; color: inherit !important; }
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] svg { color: inherit !important; fill: currentColor !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { background: #e8f3e6 !important; border-color: #9fc79a !important; color: #1f4a22 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { background: #fff6d6 !important; border-color: #d9b94a !important; color: #5c4400 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { background: #fff0ef !important; border-color: #d7a09c !important; color: #652b2b !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background: #edf4fa !important; border-color: #adc4d2 !important; color: #243b4a !important; }

/* Foco visível (acessibilidade) */
button:focus-visible, a:focus-visible, input:focus-visible, [role="combobox"]:focus-visible, [tabindex="0"]:focus-visible {
  outline: 3px solid var(--focus) !important; outline-offset: 2px !important;
}
hr { border-color: var(--rim); margin: 1.2rem 0; }
footer { visibility: hidden; }

/* Entrada animada (desligada para quem prefere menos movimento) */
@keyframes rise { from { opacity: 0; transform: translateY(24px) scale(.96); } to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: no-preference) {
  .hero-kicker, .hero-subtitle, .kpi-card, [data-testid="stVerticalBlockBorderWrapper"] > div { animation: rise .6s var(--ease) both; }
}
@media (max-width: 700px) {
  h1 { font-size: 2.05rem !important; }
  h2 { font-size: 1.35rem !important; }
  .block-container { padding-left: 1rem; padding-right: 1rem; }
}
</style>
"""


def aplicar_tema() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
