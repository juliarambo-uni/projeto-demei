"""Tema visual do painel DEMEI (alinhado com demei-painel-previa.html)."""
from __future__ import annotations

import streamlit as st

CORES = {
    "verde": "#31572c",
    "verde_escuro": "#244323",
    "verde_hover": "#173317",
    "tinta": "#263226",
    "ambar": "#d97706",
    "faixa": "rgba(212,163,115,.22)",
    "grade": "#E7E1DA",
}

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800&family=Geist+Mono:wght@500;700&display=swap');

:root {
  --o: #31572c;
  --od: #244323;
  --oh: #173317;
  --ink: #263226;
  --muted: #505b4b;
  --page: #f4f3eb;
  --glass: rgba(255,255,255,.72);
  --rim: rgba(38,50,38,.16);
  --shadow: 0 10px 30px rgba(120,80,50,.12);
  --focus: #155eef;
  --ease: cubic-bezier(.16,1,.3,1);
}

html, body, [class*="css"], button, input, textarea, select {
  font-family: Manrope, Arial, "Segoe UI", sans-serif;
  font-size: 17px;
}

.stApp {
  color: var(--ink);
  background: var(--page);
}

[data-testid="stHeader"] { background: transparent; }
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"] { display: none; }
[data-testid="stToolbar"] { pointer-events: none; }
[data-testid="stExpandSidebarButton"],
[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] {
  color: var(--ink) !important;
  opacity: 1 !important;
  pointer-events: auto;
}

a[href="#stMain"] {
  color: var(--ink) !important;
  background: #fff !important;
  border: 1px solid var(--rim);
  border-radius: 8px;
  padding: .25rem .6rem;
}

[data-testid="stSidebar"] {
  background: rgba(255,255,255,.72);
  border-right: 1px solid var(--rim);
  backdrop-filter: blur(14px);
}
[data-testid="stSidebar"] .block-container { padding-top: 1.3rem; }

/* Largura máxima de 1200px igual ao .wrap da prévia */
.block-container {
  max-width: 1200px;
  padding-top: 1.75rem;
  padding-bottom: 3.75rem;
}

h1, h2, h3 { color: var(--ink); letter-spacing: -.03em; }
h1 { font-size: clamp(1.9rem, 4.4vw, 2.75rem) !important; font-weight: 800 !important; line-height: 1.08 !important; letter-spacing: -.035em !important; padding-top: 0 !important; }
h2 { font-size: 1.5rem !important; font-weight: 800 !important; padding-top: 0 !important; }
h3 { font-size: 1.25rem !important; font-weight: 700 !important; }
p, label, [data-testid="stMarkdownContainer"] { color: var(--ink); }
[data-testid="stCaptionContainer"] { color: var(--muted) !important; font-size: .95rem; line-height: 1.45; }
[data-testid="stWidgetLabel"] p { color: var(--ink) !important; font-size: 1rem; font-weight: 700; }

/* Cabeçalho */
.hero-kicker {
  color: var(--od);
  font-size: .82rem;
  font-weight: 700;
  letter-spacing: .12em;
  margin: 0 0 .25rem;
  font-family: "Geist Mono", ui-monospace, monospace;
}
.hero-subtitle { color: var(--muted); font-size: 1.08rem; line-height: 1.5; margin: .25rem 0 .4rem; }
.status-ok {
  display: inline-block;
  color: var(--ink);
  background: #e8f3e6;
  border: 1px solid #9fc79a;
  border-radius: 999px;
  padding: .38rem .95rem;
  font-size: .92rem;
  font-weight: 700;
  white-space: nowrap;
}
.status-ok::before { content: "● "; color: #2f7d32; }
.status-off {
  display: inline-block;
  color: #7a1d1d;
  background: #fff0ef;
  border: 1px solid #d7a09c;
  border-radius: 999px;
  padding: .38rem .95rem;
  font-size: .92rem;
  font-weight: 700;
  white-space: nowrap;
}

/* Cartão lateral (.side) sem borda dupla */
[data-testid="stVerticalBlockBorderWrapper"] {
  border: 0 !important;
  background: transparent !important;
  box-shadow: none !important;
}
[data-testid="stVerticalBlockBorderWrapper"] > div {
  background: var(--glass) !important;
  border: 1px solid rgba(49,87,44,.35) !important;
  border-radius: 22px !important;
  box-shadow: var(--shadow), 0 0 40px rgba(49,87,44,.12) !important;
  backdrop-filter: blur(14px);
  padding: 1.25rem 1.3rem !important;
}
[data-testid="stVerticalBlockBorderWrapper"] h2 {
  margin-top: 0 !important;
}

/* Cartão do gráfico (.glass mais suave, igual à prévia) */
[data-testid="stTabs"] [data-testid="stVerticalBlockBorderWrapper"] > div {
  border: 1px solid var(--rim) !important;
  border-radius: 18px !important;
  box-shadow: var(--shadow) !important;
  padding: .5rem !important;
}

[data-testid="stForm"] { border: 0; padding: 0; }

.kpi-card {
  background: var(--glass);
  border: 1px solid var(--rim);
  border-radius: 18px;
  padding: .75rem 1rem;
  margin-bottom: .65rem;
  box-shadow: var(--shadow);
  backdrop-filter: blur(14px);
}
.kpi-label {
  color: var(--muted);
  font-size: .75rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: .08em;
  font-family: "Geist Mono", ui-monospace, monospace;
}
.kpi-value { color: var(--ink); font-size: 1.45rem; font-weight: 800; margin-top: .15rem; letter-spacing: -.02em; }

/* Destaque da medida mais recente (.big) */
.latest-sub { color: var(--muted); font-size: .95rem; margin: .35rem 0 .15rem; }
.latest-big { font-size: 2.75rem; font-weight: 800; letter-spacing: -.03em; line-height: 1.1; color: var(--ink); margin: .1rem 0 .35rem; }
.latest-meta { color: var(--ink); font-size: 1rem; line-height: 1.55; margin: .35rem 0; }
.trend-pill {
  display: inline-block;
  background: rgba(49,87,44,.1);
  color: var(--oh);
  border: 1px solid rgba(36,67,35,.35);
  border-radius: 999px;
  padding: .3rem .75rem;
  font-size: .88rem;
  font-weight: 700;
  margin: .35rem 0 .65rem;
}

/* Expanders, campos, abas e tabelas */
[data-testid="stExpander"] {
  border: 1px solid var(--rim) !important;
  border-radius: 16px !important;
  background: rgba(255,255,255,.65) !important;
  backdrop-filter: blur(14px);
}
[data-testid="stExpander"] summary { background-color: transparent !important; color: var(--ink) !important; border-radius: 14px; font-weight: 600; }
[data-testid="stExpander"] summary:hover { background-color: rgba(49,87,44,.08) !important; color: var(--od) !important; }
[data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color: var(--od) !important; }

[data-testid="stDateInput"] > div > div,
[data-baseweb="select"] > div,
[data-testid="stTextInput"] > div > div {
  background-color: rgba(255,255,255,.9) !important;
  color: var(--ink) !important;
  border: 1px solid var(--rim) !important;
  border-radius: 14px !important;
}

[data-baseweb="tab-list"] { gap: .5rem; border-bottom: 1px solid var(--rim); }
[data-baseweb="tab"] { background: transparent !important; color: var(--muted) !important; font-weight: 700; padding: .5rem 1rem; }
[aria-selected="true"][data-baseweb="tab"] { color: var(--od) !important; }
[data-baseweb="tab-highlight"] { background-color: var(--o) !important; height: 3px !important; }

[data-testid="stDataFrame"] {
  border: 1px solid var(--rim);
  border-radius: 16px;
  overflow: hidden;
  background: rgba(255,255,255,.72);
}

iframe[src*="streamlit_folium"] {
  border-radius: 20px !important;
  border: 1px solid var(--rim) !important;
  box-shadow: var(--shadow) !important;
}

/* Botões */
div.stButton > button:not([kind="primary"]),
div.stFormSubmitButton > button:not([kind="primary"]),
.stDownloadButton button {
  background: rgba(255,255,255,.9) !important;
  border: 1px solid rgba(36,67,35,.55) !important;
  color: var(--ink) !important;
  min-height: 2.65rem;
  padding: .45rem 1.35rem !important;
  font-size: .96rem;
  font-weight: 700;
  border-radius: 14px;
  transition: all .4s var(--ease);
}
div.stButton > button:not([kind="primary"]):hover,
div.stFormSubmitButton > button:not([kind="primary"]):hover,
.stDownloadButton button:hover {
  background: rgba(49,87,44,.1) !important;
  border-color: var(--od) !important;
  color: var(--oh) !important;
}
div.stButton > button p, div.stFormSubmitButton > button p, .stDownloadButton button p { color: inherit !important; }

div.stButton > button[kind="primary"],
div.stFormSubmitButton > button[kind="primary"] {
  background: var(--od) !important;
  border-color: var(--od) !important;
  color: #fff !important;
  min-height: 2.75rem;
  font-size: 1rem;
  font-weight: 800;
  border-radius: 14px;
}
div.stButton > button[kind="primary"] p, div.stFormSubmitButton > button[kind="primary"] p { color: #fff !important; }
div.stButton > button[kind="primary"]:hover, div.stFormSubmitButton > button[kind="primary"]:hover {
  background: var(--oh) !important;
  border-color: var(--oh) !important;
}

/* Alertas */
[data-testid="stAlertContainer"] {
  background: #fff !important;
  border: 1px solid var(--rim) !important;
  border-radius: 16px !important;
  color: var(--ink) !important;
}
[data-testid="stAlertContainer"] [data-testid^="stAlertContent"] { background: transparent !important; color: inherit !important; }
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] svg { color: inherit !important; fill: currentColor !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { background: #e8f3e6 !important; border-color: #9fc79a !important; color: #1f4a22 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { background: #fff6d6 !important; border-color: #d9b94a !important; color: #5c4400 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { background: #fff0ef !important; border-color: #d7a09c !important; color: #652b2b !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background: #edf4fa !important; border-color: #adc4d2 !important; color: #243b4a !important; }

/* Foco visível (acessibilidade) */
button:focus-visible, a:focus-visible, input:focus-visible, [role="combobox"]:focus-visible, [tabindex="0"]:focus-visible {
  outline: 3px solid var(--focus) !important;
  outline-offset: 2px !important;
}
hr { border-color: var(--rim); margin: .45rem 0 !important; }
footer { visibility: hidden; }

/* Entrada animada igual à prévia */
@keyframes rise {
  from { opacity: 0; transform: translateY(24px) scale(.96); }
  to { opacity: 1; transform: none; }
}
@media (prefers-reduced-motion: no-preference) {
  .hero-kicker, .hero-subtitle, .kpi-card, [data-testid="stVerticalBlockBorderWrapper"] > div {
    animation: rise .6s var(--ease) both;
  }
  [data-testid="column"]:nth-child(2) .kpi-card { animation-delay: .08s; }
  [data-testid="column"]:nth-child(3) .kpi-card { animation-delay: .16s; }
}

@media (max-width: 800px) {
  h1 { font-size: 2rem !important; }
  h2 { font-size: 1.35rem !important; }
  .block-container { padding-left: 1rem; padding-right: 1rem; }
}
</style>
"""


def aplicar_tema() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
