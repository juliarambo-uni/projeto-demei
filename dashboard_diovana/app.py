from __future__ import annotations



import html

import os

from datetime import date, timedelta

from typing import Any



import folium

import pandas as pd

import plotly.graph_objects as go

import streamlit as st

from streamlit_autorefresh import st_autorefresh

from streamlit_folium import st_folium



from chart_utils import available_series_columns, month_axis_settings

from weather_api import (

WeatherApiError,

coverage_date_bounds,

csv_bytes,

get_json,

load_latest,

load_time_series,

measurement_freshness,

normalize_coverage,

normalize_stations,

normalize_variables,

safe_filename,

validate_base_url,

wind_direction_cardinal,

)



st.set_page_config(

page_title="DEMEI · Observatório do Tempo",

page_icon="🌿",

layout="wide",

initial_sidebar_state="collapsed",

)



# Ajustes de acessibilidade (WCAG / leitores de tela) para componentes nativos do Streamlit e Leaflet.

st.html(

"""

<script>

(() => {

const localizeMapControls = (mapFrame) => {

const mapDocument = mapFrame.contentDocument;

if (!mapDocument?.documentElement || !mapDocument.head) return;

mapDocument.documentElement.lang = "pt-BR";

const zoomIn = mapDocument.querySelector(".leaflet-control-zoom-in");

const zoomOut = mapDocument.querySelector(".leaflet-control-zoom-out");

if (zoomIn) {

zoomIn.setAttribute("aria-label", "Aumentar o zoom do mapa");

zoomIn.setAttribute("title", "Aumentar o zoom do mapa");

}

if (zoomOut) {

zoomOut.setAttribute("aria-label", "Diminuir o zoom do mapa");

zoomOut.setAttribute("title", "Diminuir o zoom do mapa");

}

if (!mapDocument.getElementById("demei-map-focus-style")) {

const focusStyle = mapDocument.createElement("style");

focusStyle.id = "demei-map-focus-style";

focusStyle.textContent =

".leaflet-control-zoom a:focus-visible { outline: 3px solid #155eef !important; outline-offset: 2px !important; }";

mapDocument.head.appendChild(focusStyle);

}

};



const applyAccessibilityLabels = () => {

document.documentElement.lang = "pt-BR";



const skipLink = document.querySelector('[data-testid="stSkipToContent"]');

if (skipLink) {

skipLink.textContent = "Pular para o conteúdo principal";

skipLink.setAttribute("aria-label", "Pular para o conteúdo principal");

}



document.querySelectorAll('a[aria-label="Link to heading"]').forEach((link) => {

link.setAttribute("aria-label", "Link para este título");

});



document.querySelectorAll('[data-testid="stDateInput"]').forEach((widget) => {

const group = widget.querySelector('[role="group"]');

const label = group?.getAttribute("aria-label") || "data";

const parts = { day: "Dia", month: "Mês", year: "Ano" };

widget.querySelectorAll('[role="spinbutton"]').forEach((field) => {

const part = field.getAttribute("aria-label")?.split(",")[0].trim().toLowerCase();

if (parts[part]) field.setAttribute("aria-label", `${parts[part]} de ${label.toLowerCase()}`);

});

const dateField = widget.querySelector('input[type="date"]');

if (dateField) dateField.setAttribute("aria-label", `${label}, dia, mês e ano`);

const calendarButton = widget.querySelector('[data-testid="stDateInputCalendarButton"]');

if (calendarButton) {

const accessibleName = `Abrir calendário — ${label.toLowerCase()}`;

calendarButton.setAttribute("aria-label", accessibleName);

calendarButton.setAttribute("title", accessibleName);

}

});



document.querySelectorAll('button[aria-label="Open"]').forEach((button) => {

button.setAttribute("aria-label", "Abrir opções");

});



const sidebarButton = document.querySelector('[data-testid="stExpandSidebarButton"]');

if (sidebarButton) {

const isExpanded = sidebarButton.getAttribute("aria-expanded") === "true";

sidebarButton.setAttribute("aria-label", isExpanded ? "Recolher menu lateral" : "Abrir menu lateral");

}



const refreshFrame = document.querySelector('iframe[title="streamlit_autorefresh.st_autorefresh"]');

if (refreshFrame) refreshFrame.setAttribute("aria-hidden", "true");



document.querySelectorAll('[data-testid="stTableStyledTable"]').forEach((table) => {

const scrollRegion = table.parentElement;

if (!scrollRegion || scrollRegion.scrollWidth <= scrollRegion.clientWidth + 2) return;

const headers = Array.from(table.querySelectorAll("thead th"))

.map((header) => header.innerText.trim())

.filter(Boolean);

const tableName = headers.length ? `Tabela com as colunas: ${headers.join(", ")}` : "Tabela de dados";

scrollRegion.setAttribute("role", "region");

scrollRegion.setAttribute("tabindex", "0");

scrollRegion.setAttribute(

"aria-label",

`${tableName}. Use as setas esquerda e direita para percorrer as colunas.`,

);

});



const mapFrame = document.querySelector('iframe[src*="streamlit_folium.st_folium"]');

if (mapFrame) {

mapFrame.title = "Mapa interativo das estações meteorológicas de Ijuí";

if (!mapFrame.dataset.demeiAccessibility) {

mapFrame.dataset.demeiAccessibility = "true";

mapFrame.addEventListener("load", () => localizeMapControls(mapFrame));

}

localizeMapControls(mapFrame);

}

};



applyAccessibilityLabels();

})();

</script>

""",

unsafe_allow_javascript=True,

)



st.markdown(

"""

<style>

:root {

--forest: #31572c;

--forest-dark: #244323;

--ink: #263226;

--muted: #505b4b;

--paper: #fffef9;

--page: #f4f3eb;

--border: #c8cdbf;

--focus: #155eef;

}

html, body, [class*="css"] { font-family: Arial, "Segoe UI", sans-serif; font-size: 17px; }

.stApp { background: var(--page); color: var(--ink); }

[data-testid="stHeader"] { background: rgba(244,243,235,.96); }

[data-testid="stAppDeployButton"], [data-testid="stMainMenu"] { display: none; }

[data-testid="stToolbar"] { pointer-events: none; }

[data-testid="stExpandSidebarButton"] { color: #244323 !important; opacity: 1 !important; pointer-events: auto; }

[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] { color: #244323 !important; opacity: 1 !important; }

a[href="#stMain"] { color: #244323 !important; background: var(--paper) !important; border: 1px solid #68745f; border-radius: 4px; padding: .25rem .5rem; }

[data-testid="stSidebar"] { background: #f8f7f0; border-right: 1px solid var(--border); }

[data-testid="stSidebar"] .block-container { padding-top: 1.3rem; }

.block-container { max-width: 1500px; padding-top: 1.4rem; padding-bottom: 2.5rem; }

h1, h2, h3 { color: #223322; letter-spacing: -.02em; }

h1 { color: #1d321d !important; font-size: 2.5rem !important; font-weight: 750 !important; line-height: 1.12 !important; letter-spacing: -.025em !important; }

h1 em { color: var(--forest); }

h2 { font-size: 1.5rem !important; font-weight: 700 !important; }

h3 { font-size: 1.25rem !important; font-weight: 700 !important; }

p, label, [data-testid="stMarkdownContainer"] { color: var(--ink); }

[data-testid="stCaptionContainer"] { color: var(--muted) !important; font-size: .96rem; line-height: 1.45; }

[data-testid="stWidgetLabel"] p { color: var(--ink) !important; font-size: 1rem; font-weight: 600; }



/* Garante contraste claro em expanders, seletores, campos de data e abas */

[data-testid="stExpander"] { border: 1px solid var(--border) !important; border-radius: 12px !important; background: var(--paper) !important; }

[data-testid="stExpander"] summary { background-color: var(--paper) !important; color: var(--ink) !important; border-radius: 10px; }

[data-testid="stExpander"] summary:hover { background-color: #edf3e7 !important; }

[data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color: var(--forest-dark) !important; }

[data-testid="stDateInput"] input,

[data-baseweb="select"] > div,

[data-testid="stTextInput"] input {

background-color: var(--paper) !important;

color: var(--ink) !important;

}

[data-testid="stVerticalBlockBorderWrapper"] > div {

background: var(--paper);

border: 1px solid var(--border);

border-radius: 16px;

padding: 1.1rem 1.2rem;

}

[data-testid="stForm"] { border: 0; padding: 0; }



/* Abas limpas */

[data-baseweb="tab-list"] { gap: .5rem; border-bottom: 1px solid var(--border); }

[data-baseweb="tab"] { background: transparent !important; color: var(--muted) !important; font-weight: 600; padding: .5rem 1rem; }

[aria-selected="true"][data-baseweb="tab"] { color: var(--forest-dark) !important; border-bottom: 3px solid var(--forest-dark) !important; }



/* Tipografia e cartões */

.hero-kicker { color: var(--muted); font-size: .88rem; font-weight: 700; letter-spacing: .08em; margin: 0 0 .35rem; }

.hero-subtitle { color: #414c3d; font-size: 1.1rem; line-height: 1.5; margin-top: .4rem; margin-bottom: .6rem; }

.status-ok { display: inline-block; color: #244323; background: #edf3e7; border: 1px solid #aebfa3; border-radius: 999px; padding: .35rem .8rem; font-size: .92rem; font-weight: 700; }

.status-off { display: inline-block; color: #663c18; background: #fff4df; border: 1px solid #d6b77d; border-radius: 999px; padding: .35rem .8rem; font-size: .92rem; font-weight: 700; }

.kpi-card { background: #f8f7f0; border: 1px solid var(--border); border-radius: 12px; padding: .65rem .85rem; margin-bottom: .6rem; }

.kpi-label { color: var(--muted); font-size: .82rem; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }

.kpi-value { color: var(--forest-dark); font-size: 1.35rem; font-weight: 700; margin-top: .15rem; }

.trend-pill { display: inline-block; background: #edf3e7; color: #244323; border: 1px solid #c3d3b8; border-radius: 8px; padding: .3rem .65rem; font-size: .9rem; font-weight: 600; margin: .35rem 0 .65rem; }



/* Botões */

div.stButton > button:not([kind="primary"]), div.stFormSubmitButton > button:not([kind="primary"]), .stDownloadButton button {

background: var(--paper) !important; border: 1px solid #68745f !important; color: #244323 !important; min-height: 2.65rem; font-size: .98rem;

}

div.stButton > button:not([kind="primary"]):hover, div.stFormSubmitButton > button:not([kind="primary"]):hover, .stDownloadButton button:hover {

background: #edf3e7 !important; border-color: #244323 !important; color: #173317 !important;

}

div.stButton > button p, div.stFormSubmitButton > button p, .stDownloadButton button p { color: inherit !important; }

div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] {

background: #244323 !important; border-color: #244323 !important; color: #fff !important; min-height: 2.75rem; font-size: 1rem;

}

div.stButton > button[kind="primary"] p, div.stFormSubmitButton > button[kind="primary"] p { color: #fff !important; }

div.stButton > button[kind="primary"]:hover, div.stFormSubmitButton > button[kind="primary"]:hover {

background: #173317 !important; border-color: #173317 !important; color: #fff !important;

}



/* Alertas */

[data-testid="stAlertContainer"] { background: var(--paper) !important; border: 1px solid var(--border) !important; border-radius: 12px !important; color: var(--ink) !important; }

[data-testid="stAlertContainer"] [data-testid^="stAlertContent"] { background: transparent !important; color: inherit !important; }

[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] svg { color: inherit !important; fill: currentColor !important; }

[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { background: #edf3e7 !important; border-color: #aebfa3 !important; color: #244323 !important; }

[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { background: #fff4df !important; border-color: #d6b77d !important; color: #663c18 !important; }

[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { background: #fff0ef !important; border-color: #d7a09c !important; color: #652b2b !important; }

[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background: #edf4fa !important; border-color: #adc4d2 !important; color: #243b4a !important; }



button:focus-visible, a:focus-visible, input:focus-visible, [role="combobox"]:focus-visible, [tabindex="0"]:focus-visible {

outline: 3px solid var(--focus) !important;

outline-offset: 2px !important;

}

hr { border-color: var(--border); margin: 1.2rem 0; }

footer { visibility: hidden; }

@media (max-width: 700px) {

h1 { font-size: 2.05rem !important; }

h2 { font-size: 1.35rem !important; }

.block-container { padding-left: 1rem; padding-right: 1rem; }

}

</style>

""",

unsafe_allow_html=True,

)





@st.cache_data(ttl=180, show_spinner=False)

def cached_json(base_url: str, path: str, params: dict[str, Any] | None = None) -> Any:

return get_json(base_url, path, params)





@st.cache_data(ttl=180, show_spinner=False)

def cached_series(

base_url: str,

station: str,

variable: str,

start: date,

end: date,

interval: str,

) -> tuple[pd.DataFrame, str, int | None]:

return load_time_series(base_url, station, variable, start, end, interval)





@st.cache_data(ttl=120, show_spinner=False)

def cached_latest(base_url: str, station: str, variable: str) -> dict[str, Any] | None:

return load_latest(base_url, station, variable)





def clear_api_cache() -> None:

st.cache_data.clear()





def get_admin_password() -> str:

env_pass = os.getenv("ADMIN_PASSWORD", "").strip()

if env_pass:

return env_pass

try:

return str(st.secrets.get("ADMIN_PASSWORD", "")).strip()

except Exception:

return ""





def apply_period_preset() -> None:

preset = st.session_state.get("period_preset")

today = date.today()

if preset == "Últimas 24h":

st.session_state["start_date"] = today - timedelta(days=1)

st.session_state["end_date"] = today

st.session_state["interval_select"] = "hora"

elif preset == "Últimos 7 dias":

st.session_state["start_date"] = today - timedelta(days=7)

st.session_state["end_date"] = today

st.session_state["interval_select"] = "dia"

elif preset == "Últimos 30 dias":

st.session_state["start_date"] = today - timedelta(days=30)

st.session_state["end_date"] = today

st.session_state["interval_select"] = "dia"





def mark_custom_preset() -> None:

st.session_state["period_preset"] = "Personalizado"





def jump_to_available_period(target_start: date, target_end: date) -> None:

st.session_state["start_date"] = target_start

st.session_state["end_date"] = target_end

st.session_state["period_preset"] = "Personalizado"

st.session_state["interval_select"] = "hora" if (target_end - target_start).days <= 2 else "dia"





def display_date(value: Any) -> str:

parsed = pd.to_datetime(value, errors="coerce")

if pd.isna(parsed):

return "—" if value in (None, "") else str(value)

return parsed.strftime("%d/%m/%Y %H:%M")





def display_number(value: Any, decimals: int = 1) -> str:

if value is None or pd.isna(value):

return "—"

return f"{float(value):,.{decimals}f}".replace(",", "§").replace(".", ",").replace("§", ".")





def variable_choices(station: dict[str, Any], variables: list[dict[str, str]]) -> list[dict[str, str]]:

names = station.get("variaveis") or []

if not names:

return variables

by_name = {item["name"].casefold(): item for item in variables}

choices = []

for name in names:

key = str(name)

choices.append(by_name.get(key.casefold(), {"name": key, "label": key, "unit": ""}))

return choices





def friendly_variable_label(item: dict[str, str]) -> str:

labels = {

"temperatura": "Temperatura do ar",

"umidade_relativa": "Umidade do ar",

"precipitacao": "Chuva",

"irradiancia": "Intensidade da luz solar",

"velocidade_vento": "Velocidade do vento",

"direcao_vento": "Direção do vento",

}

return labels.get(item["name"].casefold(), item["label"])





def friendly_variable_icon(variable_name: str) -> str:

icons = {

"temperatura": "🌡️",

"umidade_relativa": "💧",

"precipitacao": "🌧️",

"irradiancia": "☀️",

"velocidade_vento": "💨",

"direcao_vento": "🧭",

}

return icons.get(variable_name.casefold(), "📊")





def friendly_variable_description(item: dict[str, str]) -> str:

descriptions = {

"temperatura": "Temperatura do ar medida à sombra, a cerca de 2 metros do solo.",

"umidade_relativa": "Percentual de vapor d'água no ar em relação ao máximo suportado.",

"precipitacao": "Volume de chuva acumulado no período (1 mm equivale a 1 litro por m²).",

"irradiancia": "Energia da radiação solar incidente; dias de céu limpo costumam passar de 800 W/m².",

"velocidade_vento": "Rapidez do deslocamento do ar; acima de 10 m/s (36 km/h) indica vento forte.",

"direcao_vento": "Origem do vento em graus (0°/360° = Norte, 90° = Leste, 180° = Sul, 270° = Oeste).",

}

return descriptions.get(item["name"].casefold(), "Medida meteorológica registrada pela estação.")





def friendly_measure_type(value: Any) -> str:

labels = {

"medido": "Observação registrada pela estação",

"observado": "Observação registrada pela estação",

"estimado": "Estimativa meteorológica",

}

return labels.get(str(value or "").casefold(), str(value or "Não informado"))





def normalize_plot_frame(frame: pd.DataFrame) -> pd.DataFrame:

output = frame.copy()

if output.empty:

return output

if "timestamp" in output.columns:

output["timestamp"] = pd.to_datetime(output["timestamp"], errors="coerce")

output = output.dropna(subset=["timestamp"]).sort_values("timestamp")

return output





def make_series_chart(frame: pd.DataFrame, title: str, unit: str, variable_name: str = "") -> go.Figure:

frame = normalize_plot_frame(frame)

figure = go.Figure()

if frame.empty:

return figure



var_key = variable_name.casefold()

escaped_unit = html.escape(unit)



# Chuva é melhor compreendida em barras de volume acumulado

if var_key == "precipitacao":

has_sum = "soma" in frame.columns and frame["soma"].notna().any()

has_mean = "media" in frame.columns and frame["media"].notna().any()

y_col = "soma" if has_sum else ("media" if has_mean else "valor")

label_name = "Chuva acumulada" if has_sum else "Chuva"

if y_col in frame.columns:

figure.add_trace(

go.Bar(

x=frame["timestamp"],

y=frame[y_col],

name=label_name,

marker_color="#2b6cb0",

hovertemplate=(

"%{x|%d/%m/%Y %H:%M}<br>"

+ f"{label_name}: %{{y:.2f}} {escaped_unit}<extra></extra>"

),

)

)

else:

if {"minimo", "maximo"}.issubset(frame.columns):

if frame["minimo"].notna().any() and frame["maximo"].notna().any():

figure.add_trace(

go.Scatter(

x=frame["timestamp"],

y=frame["maximo"],

mode="lines",

line={"width": 0},

hovertemplate=f"Máxima: %{{y:.2f}} {escaped_unit}<extra></extra>",

showlegend=False,

name="Máximo",

)

)

figure.add_trace(

go.Scatter(

x=frame["timestamp"],

y=frame["minimo"],

mode="lines",

line={"width": 0},

fill="tonexty",

fillcolor="rgba(212,163,115,.22)",

hovertemplate=f"Mínima: %{{y:.2f}} {escaped_unit}<extra></extra>",

showlegend=True,

name="Faixa mín.–máx.",

)

)



has_aggregate_mean = "media" in frame.columns and frame["media"].notna().any()

value_name = "media" if has_aggregate_mean else "valor"

if value_name in frame.columns:

series_label = "Média" if value_name == "media" else "Valor"

if var_key == "direcao_vento":

cardinals = [wind_direction_cardinal(v) for v in frame[value_name]]

figure.add_trace(

go.Scatter(

x=frame["timestamp"],

y=frame[value_name],

mode="lines+markers" if len(frame) < 40 else "lines",

name=series_label,

customdata=cardinals,

line={"color": "#31572c", "width": 2.6, "shape": "spline"},

marker={"color": "#31572c", "size": 5},

hovertemplate=(

"%{x|%d/%m/%Y %H:%M}<br>"

+ f"{series_label}: %{{y:.1f}}{escaped_unit} (%{{customdata}})<extra></extra>"

),

)

)

else:

figure.add_trace(

go.Scatter(

x=frame["timestamp"],

y=frame[value_name],

mode="lines+markers" if len(frame) < 40 else "lines",

name=series_label,

line={"color": "#31572c", "width": 2.6, "shape": "spline"},

marker={"color": "#31572c", "size": 5},

hovertemplate=(

"%{x|%d/%m/%Y %H:%M}<br>"

+ f"{series_label}: %{{y:.2f}} {escaped_unit}<extra></extra>"

),

)

)



figure.update_layout(

title={"text": title, "font": {"size": 17, "color": "#34412f"}},

height=370,

margin={"l": 65, "r": 20, "t": 60, "b": 35},

paper_bgcolor="#fffef9",

plot_bgcolor="#fffef9",

font={"family": "Arial, sans-serif", "color": "#46513f", "size": 14},

hovermode="x unified",

legend={"orientation": "h", "y": 1.13, "x": 1, "xanchor": "right"},

xaxis={"title": None, "showgrid": False, "zeroline": False, "tickfont": {"size": 13}},

yaxis={

"title": {"text": f"Valor ({unit})" if unit else "Valor", "standoff": 12},

"gridcolor": "#dfe3d8",

"zeroline": False,

"automargin": True,

"tickfont": {"size": 13},

},

)

figure.update_xaxes(**month_axis_settings(frame["timestamp"]))

return figure





def make_station_map(stations: list[dict[str, Any]], selected_code: str | None = None) -> folium.Map | None:

located = [

station

for station in stations

if isinstance(station.get("latitude"), (int, float))

and isinstance(station.get("longitude"), (int, float))

and -90 <= station["latitude"] <= 90

and -180 <= station["longitude"] <= 180

]

if not located:

return None

center = [

sum(station["latitude"] for station in located) / len(located),

sum(station["longitude"] for station in located) / len(located),

]

map_object = folium.Map(

location=center,

zoom_start=11 if len(located) > 1 else 13,

tiles="OpenStreetMap",

control_scale=True,

prefer_canvas=True,

)

for station in located:

is_selected = selected_code is not None and station["estacao"] == selected_code

name = html.escape(str(station.get("nome", station["estacao"])))

source = html.escape(str(station.get("fonte") or "Não informada"))

altitude = station.get("altitude")

altitude_text = f"<br>Altitude: {display_number(altitude, 0)} m" if altitude is not None else ""

badge = "<br><em>Estação selecionada no painel</em>" if is_selected else ""

popup = folium.Popup(

f"<strong>{name}</strong>{badge}<br>Origem dos dados: {source}{altitude_text}",

max_width=290,

show=is_selected,

)

folium.CircleMarker(

location=[station["latitude"], station["longitude"]],

radius=11 if is_selected else 8,

color="#244323" if is_selected else "#fffef9",

weight=3 if is_selected else 2,

fill=True,

fill_color="#d97706" if is_selected else "#31572c",

fill_opacity=0.95,

tooltip=f"{name} (selecionada)" if is_selected else name,

popup=popup,

).add_to(map_object)

if len(located) > 1:

bounds = [[item["latitude"], item["longitude"]] for item in located]

map_object.fit_bounds(bounds, padding=(30, 30), max_zoom=13)

return map_object





def export_frame(frame: pd.DataFrame, stations: list[dict[str, Any]], variables: list[dict[str, str]]) -> pd.DataFrame:

output = frame.copy()

station_lookup = {item["estacao"]: item["nome"] for item in stations}

variable_lookup = {item["name"]: item["label"] for item in variables}

if "estacao" in output.columns:

output["estacao_nome"] = output["estacao"].map(station_lookup).fillna(output["estacao"])

if "variavel" in output.columns:

output["variavel_nome"] = output["variavel"].map(variable_lookup).fillna(output["variavel"])

rename = {

"timestamp": "data_hora",

"valor": "valor_ou_media",

"media": "media",

"minimo": "minimo",

"maximo": "maximo",

"soma": "soma",

"quantidade": "quantidade_registros",

"unidade": "unidade",

"fonte": "fonte",

"tipo_dado": "tipo_dado",

"estacao": "codigo_estacao",

"variavel": "codigo_variavel",

"estacao_nome": "estacao_nome",

"variavel_nome": "variavel_nome",

}

return output.rename(columns=rename)





# --- Barra lateral institucional ---

with st.sidebar:

st.markdown("### 🌦️ DEMEI")

st.caption("Observatório do tempo · Ijuí / RS")

st.write("Acompanhamento público das condições meteorológicas locais.")

st.divider()

configured_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", ""))

admin_password_required = get_admin_password()

with st.expander("Configurações da equipe", expanded=False):

st.caption("Área restrita à equipe técnica que mantém o painel.")

with st.form("api_connection_form", clear_on_submit=False):

entered_url = st.text_input(

"Endereço da fonte de dados",

value=configured_url,

placeholder="http://host.docker.internal:8000",

help="Informe o endereço principal da fonte, sem acrescentar /docs.",

)

entered_pass = ""

if admin_password_required:

entered_pass = st.text_input("Senha da equipe", type="password")

connect = st.form_submit_button("Conectar", type="primary", use_container_width=True)

if connect:

if admin_password_required and entered_pass != admin_password_required:

st.error("Senha da equipe incorreta.")

else:

try:

clean_url = validate_base_url(entered_url)

st.session_state["api_base_url"] = clean_url

st.session_state.pop("station_select", None)

st.session_state.pop("variable_select", None)

clear_api_cache()

st.rerun()

except ValueError as exc:

st.error(str(exc))



api_base_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", "")).strip()



st.markdown('<p class="hero-kicker">OBSERVATÓRIO DO TEMPO · IJUÍ / RS</p>', unsafe_allow_html=True)

st.title("Consulte as condições do tempo")

st.markdown(

'<p class="hero-subtitle">Escolha uma estação, uma medida e um período para acompanhar o clima em Ijuí.</p>',

unsafe_allow_html=True,

)



if not api_base_url:

st.info("Este painel ainda não está conectado aos dados. Peça à equipe responsável para concluir a configuração.")

st.stop()



health_error: str | None = None

try:

cached_json(api_base_url, "/saude")

except WeatherApiError as exc:

health_error = str(exc)



health_col, update_col, automatic_refresh_col = st.columns([4.2, 1.3, 2.5], vertical_alignment="center")

with health_col:

if health_error:

st.markdown('<span class="status-off">Conexão indisponível</span>', unsafe_allow_html=True)

else:

st.markdown('<span class="status-ok">Dados conectados</span>', unsafe_allow_html=True)

with update_col:

if st.button("Atualizar", key="header_refresh", use_container_width=True):

clear_api_cache()

st.rerun()

with automatic_refresh_col:

automatic_refresh = st.toggle(

"Atualização automática",

value=True,

key="automatic_refresh_toggle",

)

if automatic_refresh:

st_autorefresh(interval=300_000, key="dashboard_autorefresh")



stations: list[dict[str, Any]] = []

variables: list[dict[str, str]] = []

coverage = pd.DataFrame()

station_error: str | None = None

variable_error: str | None = None

coverage_error: str | None = None



try:

stations = normalize_stations(cached_json(api_base_url, "/estacoes", {"apenas_ativas": True}))

except WeatherApiError as exc:

station_error = str(exc)

try:

variables = normalize_variables(cached_json(api_base_url, "/variaveis"))

except WeatherApiError as exc:

variable_error = str(exc)

try:

coverage = normalize_coverage(cached_json(api_base_url, "/cobertura"))

except WeatherApiError as exc:

coverage_error = str(exc)



if health_error:

st.error("Não foi possível atualizar os dados agora. Confira sua conexão ou tente novamente.")

if station_error:

st.error("Não foi possível carregar a lista de estações.")

if variable_error:

st.error("Não foi possível carregar a lista de medidas.")

if health_error or station_error or variable_error or coverage_error:

with st.expander("Detalhes para a equipe de suporte"):

for label, detail in (

("Conexão", health_error),

("Estações", station_error),

("Medidas", variable_error),

("Datas disponíveis", coverage_error),

):

if detail:

st.write(f"**{label}:** {detail}")



já te encaminho a outra metade do código

Recebi a primeira metade (configuração da página, acessibilidade/CSS, funções auxiliares, barra lateral e carregamento inicial de estações, variáveis e cobertura).

Pode mandar a segunda parte — e, se quiser, já me diga o que você precisa (revisão, correção de bug, melhoria de performance, acessibilidade ou alguma funcionalidade nova).

st.divider()

st.header("Escolha o que deseja consultar")

if not stations:

if not station_error:

st.info("Não há estações disponíveis no momento. Tente atualizar mais tarde.")

st.stop()



station_name_counts = pd.Series([item["nome"] for item in stations]).value_counts()

station_labels = {}

for item in stations:

label = item["nome"]

if station_name_counts.get(label, 0) > 1 and item.get("fonte"):

label = f"{label} · {item['fonte']}"

station_labels[item["estacao"]] = label

station_keys = list(station_labels)

current_station_code = st.session_state.get("station_select")

if current_station_code not in station_keys:

current_station_code = station_keys[0]

st.session_state["station_select"] = current_station_code



station_col, variable_col, interval_col = st.columns([1.25, 1.35, 1])

with station_col:

selected_station_code = st.selectbox(

"Estação",

options=station_keys,

format_func=lambda code: station_labels.get(code, code),

key="station_select",

)

selected_station = next(item for item in stations if item["estacao"] == selected_station_code)

options = variable_choices(selected_station, variables)

if not options:

st.info("Ainda não há medidas disponíveis para esta estação.")

st.stop()

option_names = [item["name"] for item in options]

current_variable = st.session_state.get("variable_select")

if current_variable not in option_names:

current_variable = option_names[0]

st.session_state["variable_select"] = current_variable

with variable_col:

selected_variable = st.selectbox(

"Medida",

options=option_names,

format_func=lambda name: next(

(

f"{friendly_variable_label(item)} ({item['unit']})"

if item["unit"]

else friendly_variable_label(item)

)

for item in options

if item["name"] == name

),

key="variable_select",

)

selected_variable_info = next(item for item in options if item["name"] == selected_variable)

selected_variable_label = friendly_variable_label(selected_variable_info)

selected_variable_icon = friendly_variable_icon(selected_variable)



interval_names = {"hora": "Por hora", "dia": "Por dia", "mes": "Por mês"}

if "interval_select" not in st.session_state:

st.session_state["interval_select"] = "dia"

with interval_col:

selected_interval = st.selectbox(

"Ver dados por",

options=list(interval_names),

format_func=lambda value: interval_names[value],

key="interval_select",

)



# Atalhos rápidos de período

if "period_preset" not in st.session_state:

st.session_state["period_preset"] = "Últimos 7 dias"

st.radio(

"Período rápido",

options=["Últimas 24h", "Últimos 7 dias", "Últimos 30 dias", "Personalizado"],

horizontal=True,

key="period_preset",

on_change=apply_period_preset,

)



default_end = date.today()

default_start = default_end - timedelta(days=7)

if "start_date" not in st.session_state:

st.session_state["start_date"] = default_start

if "end_date" not in st.session_state:

st.session_state["end_date"] = default_end



start_date_col, end_date_col, period_help = st.columns([1, 1, 1.2], vertical_alignment="bottom")

with start_date_col:

start_date = st.date_input(

"Data inicial",

max_value=default_end,

format="DD/MM/YYYY",

key="start_date",

on_change=mark_custom_preset,

)

with end_date_col:

end_date = st.date_input(

"Data final",

max_value=default_end,

format="DD/MM/YYYY",

key="end_date",

on_change=mark_custom_preset,

)

with period_help:

st.caption("Os horários seguem o fuso local de Ijuí (UTC-3).")



if start_date > end_date:

st.error("A data final precisa ser igual ou posterior à data inicial.")

st.stop()



series_error: str | None = None

try:

with st.spinner("Buscando as medições…"):

series, strategy, raw_total = cached_series(

api_base_url,

selected_station_code,

selected_variable,

start_date,

end_date,

selected_interval,

)

except WeatherApiError as exc:

series = pd.DataFrame()

strategy = ""

raw_total = None

series_error = str(exc)

st.error("Não foi possível carregar as medições. Tente atualizar ou escolha outro período.")



latest: dict[str, Any] | None = None

latest_error: str | None = None

try:

latest = cached_latest(api_base_url, selected_station_code, selected_variable)

except WeatherApiError as exc:

latest_error = str(exc)



unit = (

str(latest.get("unidade") or selected_variable_info["unit"] or "")

if latest

else str(selected_variable_info["unit"] or "")

)

if series_error or latest_error:

with st.expander("Detalhes para a equipe de suporte"):

if series_error:

st.write(f"**Histórico:** {series_error}")

if latest_error:

st.write(f"**Medida mais recente:** {latest_error}")



st.divider()

left_chart, right_latest = st.columns([1.75, 1], gap="large")



with left_chart:

st.header(f"{selected_variable_icon} Histórico da medida")

st.caption(

f"{station_labels[selected_station_code]} · {selected_variable_label} · "

f"{interval_names[selected_interval].lower()} "

f"({start_date.strftime('%d/%m/%Y')} a {end_date.strftime('%d/%m/%Y')})"

)



if series.empty:

st.info("Não encontramos medições para estas opções e datas.")

bound_start, bound_end = coverage_date_bounds(coverage, selected_station_code, selected_variable)

if bound_end is not None:

suggested_start = max(bound_start or (bound_end - timedelta(days=7)), bound_end - timedelta(days=7))

st.button(

f"Ir para últimas medições disponíveis ({suggested_start.strftime('%d/%m/%Y')} a {bound_end.strftime('%d/%m/%Y')})",

key="jump_latest_coverage",

on_click=jump_to_available_period,

args=(suggested_start, bound_end),

)

else:

# Indicadores resumidos do período consultado

is_rain = selected_variable.casefold() == "precipitacao"

kpi_1, kpi_2, kpi_3 = st.columns(3)

if is_rain:

sum_col = "soma" if "soma" in series.columns and series["soma"].notna().any() else (

"media" if "media" in series.columns and series["media"].notna().any() else "valor"

)

vals = series[sum_col].dropna() if sum_col in series.columns else pd.Series(dtype=float)

with kpi_1:

st.markdown(

f'<div class="kpi-card"><div class="kpi-label">Total no período</div>'

f'<div class="kpi-value">{display_number(vals.sum() if not vals.empty else None, 1)} {html.escape(unit)}</div></div>',

unsafe_allow_html=True,

)

with kpi_2:

st.markdown(

f'<div class="kpi-card"><div class="kpi-label">Média ({interval_names[selected_interval].lower()})</div>'

f'<div class="kpi-value">{display_number(vals.mean() if not vals.empty else None, 2)} {html.escape(unit)}</div></div>',

unsafe_allow_html=True,

)

with kpi_3:

st.markdown(

f'<div class="kpi-card"><div class="kpi-label">Maior volume</div>'

f'<div class="kpi-value">{display_number(vals.max() if not vals.empty else None, 1)} {html.escape(unit)}</div></div>',

unsafe_allow_html=True,

)

else:

min_col = "minimo" if "minimo" in series.columns and series["minimo"].notna().any() else (

"media" if "media" in series.columns and series["media"].notna().any() else "valor"

)

mean_col = "media" if "media" in series.columns and series["media"].notna().any() else "valor"

max_col = "maximo" if "maximo" in series.columns and series["maximo"].notna().any() else (

"media" if "media" in series.columns and series["media"].notna().any() else "valor"

)

min_val = series[min_col].dropna().min() if min_col in series.columns and not series[min_col].dropna().empty else None

mean_val = series[mean_col].dropna().mean() if mean_col in series.columns and not series[mean_col].dropna().empty else None

max_val = series[max_col].dropna().max() if max_col in series.columns and not series[max_col].dropna().empty else None

with kpi_1:

st.markdown(

f'<div class="kpi-card"><div class="kpi-label">Mínima no período</div>'

f'<div class="kpi-value">{display_number(min_val, 1)} {html.escape(unit)}</div></div>',

unsafe_allow_html=True,

)

with kpi_2:

st.markdown(

f'<div class="kpi-card"><div class="kpi-label">Média no período</div>'

f'<div class="kpi-value">{display_number(mean_val, 1)} {html.escape(unit)}</div></div>',

unsafe_allow_html=True,

)

with kpi_3:

st.markdown(

f'<div class="kpi-card"><div class="kpi-label">Máxima no período</div>'

f'<div class="kpi-value">{display_number(max_val, 1)} {html.escape(unit)}</div></div>',

unsafe_allow_html=True,

)



tab_chart, tab_table = st.tabs(["📈 Gráfico", "📋 Tabela e Exportação (.CSV)"])



with tab_chart:

st.plotly_chart(

make_series_chart(

series,

f"{selected_variable_label} · {interval_names[selected_interval].lower()}",

unit,

selected_variable,

),

use_container_width=True,

theme=None,

key="weather_series_chart",

config={"displayModeBar": False},

alt=(

f"Gráfico do histórico de {selected_variable_label.lower()} "

f"na estação {station_labels[selected_station_code]}, "

f"{interval_names[selected_interval].lower()}, "

f"de {start_date.strftime('%d/%m/%Y')} a {end_date.strftime('%d/%m/%Y')}."

),

)

if raw_total is not None and raw_total > 5_000:

st.caption("Para este período, os valores são apresentados de forma resumida.")



with tab_table:

if strategy.startswith("Medições pontuais"):

preferred_columns = ("timestamp", "valor")

else:

preferred_columns = ("timestamp", "media", "minimo", "maximo")

selectable_columns = available_series_columns(series.columns)

default_columns = [column for column in preferred_columns if column in selectable_columns]

column_labels = {

"timestamp": "Data e hora",

"valor": "Medida",

"media": "Média",

"minimo": "Mínimo",

"maximo": "Máximo",

"soma": "Total",

"quantidade": "Quantidade de medições",

"unidade": "Unidade",

"fonte": "Origem dos dados",

"tipo_dado": "Como o dado foi obtido",

}

selected_columns = st.multiselect(

"Informações exibidas na tabela e no arquivo",

options=selectable_columns,

default=default_columns,

format_func=lambda column: column_labels.get(column, column),

key="series_table_columns",

help="Escolha quais colunas deseja visualizar e incluir no download.",

)

if not selected_columns:

selected_columns = default_columns or selectable_columns[:2]



selected_rows = series[selected_columns].copy()

selected_rows["estacao"] = selected_station_code

selected_rows["variavel"] = selected_variable

table = export_frame(selected_rows, stations, variables)

if "data_hora" in table:

table["data_hora"] = pd.to_datetime(table["data_hora"], errors="coerce").dt.strftime("%d/%m/%Y %H:%M")

table.rename(

columns={

"data_hora": "Data e hora",

"valor_ou_media": "Valor",

"media": "Média",

"minimo": "Mínimo",

"maximo": "Máximo",

"soma": "Soma",

"quantidade_registros": "Quantidade de registros",

"unidade": "Unidade",

"fonte": "Origem dos dados",

"tipo_dado": "Como o dado foi obtido",

"codigo_estacao": "Identificador da estação",

"estacao_nome": "Estação",

"codigo_variavel": "Identificador da medida",

"variavel_nome": "Variável",

},

inplace=True,

)



csv_name = (

f"serie_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}_"

f"{start_date}_{end_date}.csv"

)

st.download_button(

f"Baixar tabela completa (.CSV · {len(table):,} registros)".replace(",", "."),

data=csv_bytes(table),

file_name=csv_name,

mime="text/csv",

key="download_series_csv",

use_container_width=True,

)



visible_table = table.drop(

columns=["Identificador da estação", "Identificador da medida"],

errors="ignore",

).head(150).copy()

if "Variável" in visible_table:

visible_table["Variável"] = selected_variable_label

for column in ("Valor", "Média", "Mínimo", "Máximo", "Soma"):

if column in visible_table:

visible_table[column] = visible_table[column].map(

lambda value: display_number(value, 2) if pd.notna(value) else "—"

)

if "Quantidade de registros" in visible_table:

visible_table["Quantidade de registros"] = visible_table["Quantidade de registros"].map(

lambda value: display_number(value, 0) if pd.notna(value) else "—"

)

st.dataframe(visible_table, use_container_width=True, hide_index=True)

if len(table) > len(visible_table):

st.caption(

f"Exibindo os primeiros {len(visible_table)} registros. "

"Use o botão acima para baixar a série completa."

)



with right_latest:

with st.container(border=True):

st.header(f"{selected_variable_icon} Medida mais recente")

if latest_error:

st.error("Não foi possível consultar a medida mais recente.")

elif latest is None:

st.info("Ainda não há uma medida disponível para esta estação e escolha.")

else:

latest_value = latest.get("valor")

metric_unit = latest.get("unidade") or unit

if latest_value is None:

st.metric(selected_variable_label, "Sem valor")

else:

formatted_latest = display_number(latest_value, 2)

if selected_variable.casefold() == "direcao_vento":

cardinal = wind_direction_cardinal(latest_value)

if cardinal:

formatted_latest = f"{formatted_latest} ({cardinal})"

st.metric(

f"{selected_variable_label} · {metric_unit}".strip(" ·"),

formatted_latest,

)



# Comparação rápida com a média do período consultado (exceto chuva e direção)

if (

not series.empty

and selected_variable.casefold() not in {"precipitacao", "direcao_vento"}

):

ref_col = "media" if "media" in series.columns and series["media"].notna().any() else "valor"

if ref_col in series.columns and not series[ref_col].dropna().empty:

period_mean = float(series[ref_col].dropna().mean())

diff = float(latest_value) - period_mean

if abs(diff) >= 0.05:

direction_word = "acima" if diff > 0 else "abaixo"

arrow = "▲" if diff > 0 else "▼"

st.markdown(

f'<div class="trend-pill">{arrow} {display_number(abs(diff), 1)} {html.escape(metric_unit)} '

f'{direction_word} da média do período</div>',

unsafe_allow_html=True,

)



st.write(f"**Estação:** {selected_station['nome']}")

st.write(f"**Registrada em:** {display_date(latest.get('timestamp'))}")

freshness, is_fresh = measurement_freshness(latest.get("timestamp"))

if is_fresh is True:

st.success(freshness)

elif is_fresh is False:

st.warning(f"{freshness}. Confira a data antes de usar este valor.")

else:

st.info(freshness)

with st.expander("Detalhes desta medida"):

st.write(f"**Origem dos dados:** {latest.get('fonte') or 'Não informada'}")

st.write(f"**Como foi obtida:** {friendly_measure_type(latest.get('tipo_dado'))}")

latest_frame = pd.DataFrame([latest])

st.download_button(

"Baixar medida (.CSV)",

data=csv_bytes(latest_frame),

file_name=f"medida_mais_recente_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}.csv",

mime="text/csv",

key="download_latest_csv",

use_container_width=True,

)



st.divider()

st.header("Estações meteorológicas")

st.caption("A estação selecionada no painel aparece destacada em âmbar no mapa abaixo.")

st.write("Estações no mapa: " + "; ".join(str(item["nome"]) for item in stations))

station_map = make_station_map(stations, selected_station_code)

if station_map is None:

st.info("Ainda não há localização disponível para mostrar no mapa.")

else:

st_folium(

station_map,

height=390,

use_container_width=True,

returned_objects=[],

key="station_map",

)

with st.expander("Ver coordenadas e baixar localizações"):

raw_coordinates = [

{

"Estação": item["nome"],

"Latitude": item["latitude"],

"Longitude": item["longitude"],

"Altitude (m)": item["altitude"],

}

for item in stations

]

display_coordinates = [

{

"Estação": item["nome"],

"Latitude": f"{item['latitude']:.4f}".replace(".", ",") if item.get("latitude") is not None else "—",

"Longitude": f"{item['longitude']:.4f}".replace(".", ",") if item.get("longitude") is not None else "—",

"Altitude (m)": display_number(item["altitude"], 0),

}

for item in stations

]

st.dataframe(pd.DataFrame(display_coordinates), use_container_width=True, hide_index=True)

st.download_button(

"Baixar localizações (.CSV)",

data=csv_bytes(pd.DataFrame(raw_coordinates)),

file_name="estacoes_meteorologicas_ijui.csv",

mime="text/csv",

key="download_stations_csv",

)



st.divider()

with st.expander("Sobre as medidas e o histórico de dados"):

st.header("Medidas e histórico disponíveis")

st.subheader("O que cada medida significa")

if variables:

variable_frame = pd.DataFrame(

[

{

"Medida": friendly_variable_label(item),

"Unidade": item["unit"] or "Não informada",

"Significado": friendly_variable_description(item),

}

for item in variables

]

).drop_duplicates(subset=["Medida"])

st.dataframe(variable_frame, use_container_width=True, hide_index=True)

else:

st.info("A lista de medidas não está disponível no momento.")



st.subheader("Datas disponíveis por estação")

if coverage_error:

st.warning("Não foi possível carregar as datas disponíveis neste momento.")

elif coverage.empty:

st.info("Ainda não há informações sobre as datas disponíveis.")

else:

station_lookup = {item["estacao"]: item["nome"] for item in stations}

variable_lookup = {

item["name"]: friendly_variable_label(item)

for item in variables

}

visible_coverage = coverage.drop(columns=["_original"], errors="ignore").copy()

visible_coverage["estacao"] = visible_coverage["estacao"].map(station_lookup).fillna(visible_coverage["estacao"])

visible_coverage["variavel"] = visible_coverage["variavel"].map(variable_lookup).fillna(visible_coverage["variavel"])

visible_coverage.rename(

columns={

"estacao": "Estação",

"variavel": "Medida",

"inicio": "Primeira data",

"fim": "Data mais recente",

"registros": "Número de medições",

},

inplace=True,

)

base_columns = [

column

for column in ("Estação", "Medida", "Primeira data", "Data mais recente", "Número de medições")

if column in visible_coverage

]

extra_api_columns = [column for column in visible_coverage.columns if str(column).startswith("API: ")]

visible_coverage = visible_coverage[base_columns + extra_api_columns]



for column in ("Primeira data", "Data mais recente"):

if column in visible_coverage:

parsed = pd.to_datetime(visible_coverage[column], errors="coerce")

fallback = (

visible_coverage[column]

.fillna("—")

.astype(str)

.str.strip()

.replace({"": "—", "None": "—", "nan": "—", "NaT": "—"})

)

visible_coverage[column] = parsed.dt.strftime("%d/%m/%Y").fillna(fallback)

st.dataframe(visible_coverage, use_container_width=True, hide_index=True)

st.download_button(

"Baixar histórico (.CSV)",

data=csv_bytes(visible_coverage),

file_name="historico_dados_meteorologicos.csv",

mime="text/csv",

key="download_coverage_csv",

)



st.divider()

st.caption("Dados meteorológicos de Ijuí, Rio Grande do Sul. As informações são mostradas conforme recebidas das fontes de medição.")

Código completo analisado. A estrutura geral está bem organizada — boa separação entre camada de API (weather_api), utilitários de gráfico (chart_utils), tratamento de falhas por endpoint, suporte a leitores de tela e adaptação visual para chuva (barras) versus variáveis contínuas (linha com faixa mínima–máxima).

Pontos de atenção encontrados no código
Escopo e ciclo de vida do script de acessibilidade (st.html)

Em versões do Streamlit em que st.html(..., unsafe_allow_javascript=True) executa dentro de um iframe, document aponta para o documento interno do próprio iframe, e não para window.parent.document (onde ficam [data-testid="stDateInput"], [data-testid="stExpandSidebarButton"] e o iframe do Folium).

Além disso, como o Streamlit re-renderiza componentes a cada interação (troca de aba, estação ou data), a execução única de applyAccessibilityLabels() perde os elementos recriados. Usar const rootDoc = window.parent?.document || document combinado com um MutationObserver com debounce garante que os atributos ARIA persistam em qualquer atualização da página.

Média aritmética e interpolação spline em direcao_vento

Ângulos de vento são circulares (
0
∘
0 
∘
  e 
360
∘
360 
∘
  representam o Norte). Calcular series[mean_col].dropna().mean() nos cards de KPI e usar shape="spline" no Plotly faz com que oscilações entre 
355
∘
355 
∘
  e 
5
∘
5 
∘
  gerem média próxima a 
180
∘
180 
∘
  (Sul) e cruzem o gráfico verticalmente.

Para direcao_vento, o ideal é usar shape="linear" no gráfico e calcular a média vetorial (via atan2(mean(sin(rad)), mean(cos(rad)))) ou ocultar o KPI de média no período.

Compatibilidade do argumento alt em st.plotly_chart

O parâmetro alt= em st.plotly_chart só existe nas versões mais recentes do Streamlit (1.41+). Em ambientes com versão anterior, essa chamada lança TypeError: unexpected keyword argument 'alt'. Se houver risco de variação de ambiente, vale validar a assinatura com inspect.signature(st.plotly_chart) antes de passá-lo.

Limite de memória no cache de séries temporais

@st.cache_data(ttl=180, show_spinner=False) em cached_series não define max_entries. Como o usuário pode consultar combinações livres de datas personalizadas, definir max_entries=128 evita crescimento desnecessário de memória em sessões prolongadas.

Comparação de senha administrativa

Em entered_pass != admin_password_required, trocar por not hmac.compare_digest(entered_pass, admin_password_required) evita comparação suscetível a timing attack.

dentro desse código que te mandei, preciso que altere o código correspondente para estes dois que estou te enviando em anexo

O app.py foi atualizado para integrar o módulo tema.py e manter a compatibilidade total com chart_utils.py.

O que foi alterado no app.py
Importação e aplicação do tema (tema.py): adicionado from tema import CORES, aplicar_tema, substituindo todo o bloco <style>...</style> embutido pela chamada aplicar_tema() logo após st.set_page_config(...).   
tema.py

Uso da paleta centralizada (CORES): cores do gráfico (make_series_chart) e dos marcadores do mapa (make_station_map) agora referenciam CORES["verde"], CORES["verde_escuro"], CORES["ambar"], CORES["faixa"] e CORES["tinta"], além de alinhar a tipografia do Plotly com a fonte Manrope do tema.   
tema.py

Integração com chart_utils.py: mantidas e validadas as chamadas a month_axis_settings(frame["timestamp"]) na formatação do eixo X do gráfico e available_series_columns(series.columns) na seleção de colunas da tabela e exportação .CSV.   
chart_utils.py

Código completo atualizado (app.py)
Python
from __future__ import annotations

import html
import os
from datetime import date, timedelta
from typing import Any

import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh
from streamlit_folium import st_folium

from chart_utils import available_series_columns, month_axis_settings
from tema import CORES, aplicar_tema
from weather_api import (
    WeatherApiError,
    coverage_date_bounds,
    csv_bytes,
    get_json,
    load_latest,
    load_time_series,
    measurement_freshness,
    normalize_coverage,
    normalize_stations,
    normalize_variables,
    safe_filename,
    validate_base_url,
    wind_direction_cardinal,
)

st.set_page_config(
    page_title="DEMEI · Observatório do Tempo",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

aplicar_tema()

# Ajustes de acessibilidade (WCAG / leitores de tela) para componentes nativos do Streamlit e Leaflet.
st.html(
    """
    <script>
    (() => {
      const localizeMapControls = (mapFrame) => {
        const mapDocument = mapFrame.contentDocument;
        if (!mapDocument?.documentElement || !mapDocument.head) return;
        mapDocument.documentElement.lang = "pt-BR";
        const zoomIn = mapDocument.querySelector(".leaflet-control-zoom-in");
        const zoomOut = mapDocument.querySelector(".leaflet-control-zoom-out");
        if (zoomIn) {
          zoomIn.setAttribute("aria-label", "Aumentar o zoom do mapa");
          zoomIn.setAttribute("title", "Aumentar o zoom do mapa");
        }
        if (zoomOut) {
          zoomOut.setAttribute("aria-label", "Diminuir o zoom do mapa");
          zoomOut.setAttribute("title", "Diminuir o zoom do mapa");
        }
        if (!mapDocument.getElementById("demei-map-focus-style")) {
          const focusStyle = mapDocument.createElement("style");
          focusStyle.id = "demei-map-focus-style";
          focusStyle.textContent =
            ".leaflet-control-zoom a:focus-visible { outline: 3px solid #155eef !important; outline-offset: 2px !important; }";
          mapDocument.head.appendChild(focusStyle);
        }
      };

      const applyAccessibilityLabels = () => {
        document.documentElement.lang = "pt-BR";

        const skipLink = document.querySelector('[data-testid="stSkipToContent"]');
        if (skipLink) {
          skipLink.textContent = "Pular para o conteúdo principal";
          skipLink.setAttribute("aria-label", "Pular para o conteúdo principal");
        }

        document.querySelectorAll('a[aria-label="Link to heading"]').forEach((link) => {
          link.setAttribute("aria-label", "Link para este título");
        });

        document.querySelectorAll('[data-testid="stDateInput"]').forEach((widget) => {
          const group = widget.querySelector('[role="group"]');
          const label = group?.getAttribute("aria-label") || "data";
          const parts = { day: "Dia", month: "Mês", year: "Ano" };
          widget.querySelectorAll('[role="spinbutton"]').forEach((field) => {
            const part = field.getAttribute("aria-label")?.split(",")[0].trim().toLowerCase();
            if (parts[part]) field.setAttribute("aria-label", `${parts[part]} de ${label.toLowerCase()}`);
          });
          const dateField = widget.querySelector('input[type="date"]');
          if (dateField) dateField.setAttribute("aria-label", `${label}, dia, mês e ano`);
          const calendarButton = widget.querySelector('[data-testid="stDateInputCalendarButton"]');
          if (calendarButton) {
            const accessibleName = `Abrir calendário — ${label.toLowerCase()}`;
            calendarButton.setAttribute("aria-label", accessibleName);
            calendarButton.setAttribute("title", accessibleName);
          }
        });

        document.querySelectorAll('button[aria-label="Open"]').forEach((button) => {
          button.setAttribute("aria-label", "Abrir opções");
        });

        const sidebarButton = document.querySelector('[data-testid="stExpandSidebarButton"]');
        if (sidebarButton) {
          const isExpanded = sidebarButton.getAttribute("aria-expanded") === "true";
          sidebarButton.setAttribute("aria-label", isExpanded ? "Recolher menu lateral" : "Abrir menu lateral");
        }

        const refreshFrame = document.querySelector('iframe[title="streamlit_autorefresh.st_autorefresh"]');
        if (refreshFrame) refreshFrame.setAttribute("aria-hidden", "true");

        document.querySelectorAll('[data-testid="stTableStyledTable"]').forEach((table) => {
          const scrollRegion = table.parentElement;
          if (!scrollRegion || scrollRegion.scrollWidth <= scrollRegion.clientWidth + 2) return;
          const headers = Array.from(table.querySelectorAll("thead th"))
            .map((header) => header.innerText.trim())
            .filter(Boolean);
          const tableName = headers.length ? `Tabela com as colunas: ${headers.join(", ")}` : "Tabela de dados";
          scrollRegion.setAttribute("role", "region");
          scrollRegion.setAttribute("tabindex", "0");
          scrollRegion.setAttribute(
            "aria-label",
            `${tableName}. Use as setas esquerda e direita para percorrer as colunas.`,
          );
        });

        const mapFrame = document.querySelector('iframe[src*="streamlit_folium.st_folium"]');
        if (mapFrame) {
          mapFrame.title = "Mapa interativo das estações meteorológicas de Ijuí";
          if (!mapFrame.dataset.demeiAccessibility) {
            mapFrame.dataset.demeiAccessibility = "true";
            mapFrame.addEventListener("load", () => localizeMapControls(mapFrame));
          }
          localizeMapControls(mapFrame);
        }
      };

      applyAccessibilityLabels();
    })();
    </script>
    """,
    unsafe_allow_javascript=True,
)


@st.cache_data(ttl=180, show_spinner=False)
def cached_json(base_url: str, path: str, params: dict[str, Any] | None = None) -> Any:
    return get_json(base_url, path, params)


@st.cache_data(ttl=180, show_spinner=False)
def cached_series(
    base_url: str,
    station: str,
    variable: str,
    start: date,
    end: date,
    interval: str,
) -> tuple[pd.DataFrame, str, int | None]:
    return load_time_series(base_url, station, variable, start, end, interval)


@st.cache_data(ttl=120, show_spinner=False)
def cached_latest(base_url: str, station: str, variable: str) -> dict[str, Any] | None:
    return load_latest(base_url, station, variable)


def clear_api_cache() -> None:
    st.cache_data.clear()


def get_admin_password() -> str:
    env_pass = os.getenv("ADMIN_PASSWORD", "").strip()
    if env_pass:
        return env_pass
    try:
        return str(st.secrets.get("ADMIN_PASSWORD", "")).strip()
    except Exception:
        return ""


def apply_period_preset() -> None:
    preset = st.session_state.get("period_preset")
    today = date.today()
    if preset == "Últimas 24h":
        st.session_state["start_date"] = today - timedelta(days=1)
        st.session_state["end_date"] = today
        st.session_state["interval_select"] = "hora"
    elif preset == "Últimos 7 dias":
        st.session_state["start_date"] = today - timedelta(days=7)
        st.session_state["end_date"] = today
        st.session_state["interval_select"] = "dia"
    elif preset == "Últimos 30 dias":
        st.session_state["start_date"] = today - timedelta(days=30)
        st.session_state["end_date"] = today
        st.session_state["interval_select"] = "dia"


def mark_custom_preset() -> None:
    st.session_state["period_preset"] = "Personalizado"


def jump_to_available_period(target_start: date, target_end: date) -> None:
    st.session_state["start_date"] = target_start
    st.session_state["end_date"] = target_end
    st.session_state["period_preset"] = "Personalizado"
    st.session_state["interval_select"] = "hora" if (target_end - target_start).days <= 2 else "dia"


def display_date(value: Any) -> str:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return "—" if value in (None, "") else str(value)
    return parsed.strftime("%d/%m/%Y %H:%M")


def display_number(value: Any, decimals: int = 1) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{float(value):,.{decimals}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def variable_choices(station: dict[str, Any], variables: list[dict[str, str]]) -> list[dict[str, str]]:
    names = station.get("variaveis") or []
    if not names:
        return variables
    by_name = {item["name"].casefold(): item for item in variables}
    choices = []
    for name in names:
        key = str(name)
        choices.append(by_name.get(key.casefold(), {"name": key, "label": key, "unit": ""}))
    return choices


def friendly_variable_label(item: dict[str, str]) -> str:
    labels = {
        "temperatura": "Temperatura do ar",
        "umidade_relativa": "Umidade do ar",
        "precipitacao": "Chuva",
        "irradiancia": "Intensidade da luz solar",
        "velocidade_vento": "Velocidade do vento",
        "direcao_vento": "Direção do vento",
    }
    return labels.get(item["name"].casefold(), item["label"])


def friendly_variable_icon(variable_name: str) -> str:
    icons = {
        "temperatura": "🌡️",
        "umidade_relativa": "💧",
        "precipitacao": "🌧️",
        "irradiancia": "☀️",
        "velocidade_vento": "💨",
        "direcao_vento": "🧭",
    }
    return icons.get(variable_name.casefold(), "📊")


def friendly_variable_description(item: dict[str, str]) -> str:
    descriptions = {
        "temperatura": "Temperatura do ar medida à sombra, a cerca de 2 metros do solo.",
        "umidade_relativa": "Percentual de vapor d'água no ar em relação ao máximo suportado.",
        "precipitacao": "Volume de chuva acumulado no período (1 mm equivale a 1 litro por m²).",
        "irradiancia": "Energia da radiação solar incidente; dias de céu limpo costumam passar de 800 W/m².",
        "velocidade_vento": "Rapidez do deslocamento do ar; acima de 10 m/s (36 km/h) indica vento forte.",
        "direcao_vento": "Origem do vento em graus (0°/360° = Norte, 90° = Leste, 180° = Sul, 270° = Oeste).",
    }
    return descriptions.get(item["name"].casefold(), "Medida meteorológica registrada pela estação.")


def friendly_measure_type(value: Any) -> str:
    labels = {
        "medido": "Observação registrada pela estação",
        "observado": "Observação registrada pela estação",
        "estimado": "Estimativa meteorológica",
    }
    return labels.get(str(value or "").casefold(), str(value or "Não informado"))


def normalize_plot_frame(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    if output.empty:
        return output
    if "timestamp" in output.columns:
        output["timestamp"] = pd.to_datetime(output["timestamp"], errors="coerce")
        output = output.dropna(subset=["timestamp"]).sort_values("timestamp")
    return output


def make_series_chart(frame: pd.DataFrame, title: str, unit: str, variable_name: str = "") -> go.Figure:
    frame = normalize_plot_frame(frame)
    figure = go.Figure()
    if frame.empty:
        return figure

    var_key = variable_name.casefold()
    escaped_unit = html.escape(unit)

    # Chuva é melhor compreendida em barras de volume acumulado
    if var_key == "precipitacao":
        has_sum = "soma" in frame.columns and frame["soma"].notna().any()
        has_mean = "media" in frame.columns and frame["media"].notna().any()
        y_col = "soma" if has_sum else ("media" if has_mean else "valor")
        label_name = "Chuva acumulada" if has_sum else "Chuva"
        if y_col in frame.columns:
            figure.add_trace(
                go.Bar(
                    x=frame["timestamp"],
                    y=frame[y_col],
                    name=label_name,
                    marker_color="#2b6cb0",
                    hovertemplate=(
                        "%{x|%d/%m/%Y %H:%M}<br>"
                        + f"{label_name}: %{{y:.2f}} {escaped_unit}<extra></extra>"
                    ),
                )
            )
    else:
        if {"minimo", "maximo"}.issubset(frame.columns):
            if frame["minimo"].notna().any() and frame["maximo"].notna().any():
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame["maximo"],
                        mode="lines",
                        line={"width": 0},
                        hovertemplate=f"Máxima: %{{y:.2f}} {escaped_unit}<extra></extra>",
                        showlegend=False,
                        name="Máximo",
                    )
                )
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame["minimo"],
                        mode="lines",
                        line={"width": 0},
                        fill="tonexty",
                        fillcolor=CORES["faixa"],
                        hovertemplate=f"Mínima: %{{y:.2f}} {escaped_unit}<extra></extra>",
                        showlegend=True,
                        name="Faixa mín.–máx.",
                    )
                )

        has_aggregate_mean = "media" in frame.columns and frame["media"].notna().any()
        value_name = "media" if has_aggregate_mean else "valor"
        if value_name in frame.columns:
            series_label = "Média" if value_name == "media" else "Valor"
            if var_key == "direcao_vento":
                cardinals = [wind_direction_cardinal(v) for v in frame[value_name]]
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame[value_name],
                        mode="lines+markers" if len(frame) < 40 else "lines",
                        name=series_label,
                        customdata=cardinals,
                        line={"color": CORES["verde"], "width": 2.6, "shape": "spline"},
                        marker={"color": CORES["verde"], "size": 5},
                        hovertemplate=(
                            "%{x|%d/%m/%Y %H:%M}<br>"
                            + f"{series_label}: %{{y:.1f}}{escaped_unit} (%{{customdata}})<extra></extra>"
                        ),
                    )
                )
            else:
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame[value_name],
                        mode="lines+markers" if len(frame) < 40 else "lines",
                        name=series_label,
                        line={"color": CORES["verde"], "width": 2.6, "shape": "spline"},
                        marker={"color": CORES["verde"], "size": 5},
                        hovertemplate=(
                            "%{x|%d/%m/%Y %H:%M}<br>"
                            + f"{series_label}: %{{y:.2f}} {escaped_unit}<extra></extra>"
                        ),
                    )
                )

    figure.update_layout(
        title={"text": title, "font": {"size": 17, "color": CORES["tinta"]}},
        height=370,
        margin={"l": 65, "r": 20, "t": 60, "b": 35},
        paper_bgcolor="#fffef9",
        plot_bgcolor="#fffef9",
        font={"family": "Manrope, Arial, sans-serif", "color": CORES["tinta"], "size": 14},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.13, "x": 1, "xanchor": "right"},
        xaxis={"title": None, "showgrid": False, "zeroline": False, "tickfont": {"size": 13}},
        yaxis={
            "title": {"text": f"Valor ({unit})" if unit else "Valor", "standoff": 12},
            "gridcolor": "#dfe3d8",
            "zeroline": False,
            "automargin": True,
            "tickfont": {"size": 13},
        },
    )
    figure.update_xaxes(**month_axis_settings(frame["timestamp"]))
    return figure


def make_station_map(stations: list[dict[str, Any]], selected_code: str | None = None) -> folium.Map | None:
    located = [
        station
        for station in stations
        if isinstance(station.get("latitude"), (int, float))
        and isinstance(station.get("longitude"), (int, float))
        and -90 <= station["latitude"] <= 90
        and -180 <= station["longitude"] <= 180
    ]
    if not located:
        return None
    center = [
        sum(station["latitude"] for station in located) / len(located),
        sum(station["longitude"] for station in located) / len(located),
    ]
    map_object = folium.Map(
        location=center,
        zoom_start=11 if len(located) > 1 else 13,
        tiles="OpenStreetMap",
        control_scale=True,
        prefer_canvas=True,
    )
    for station in located:
        is_selected = selected_code is not None and station["estacao"] == selected_code
        name = html.escape(str(station.get("nome", station["estacao"])))
        source = html.escape(str(station.get("fonte") or "Não informada"))
        altitude = station.get("altitude")
        altitude_text = f"<br>Altitude: {display_number(altitude, 0)} m" if altitude is not None else ""
        badge = "<br><em>Estação selecionada no painel</em>" if is_selected else ""
        popup = folium.Popup(
            f"<strong>{name}</strong>{badge}<br>Origem dos dados: {source}{altitude_text}",
            max_width=290,
            show=is_selected,
        )
        folium.CircleMarker(
            location=[station["latitude"], station["longitude"]],
            radius=11 if is_selected else 8,
            color=CORES["verde_escuro"] if is_selected else "#fffef9",
            weight=3 if is_selected else 2,
            fill=True,
            fill_color=CORES["ambar"] if is_selected else CORES["verde"],
            fill_opacity=0.95,
            tooltip=f"{name} (selecionada)" if is_selected else name,
            popup=popup,
        ).add_to(map_object)
    if len(located) > 1:
        bounds = [[item["latitude"], item["longitude"]] for item in located]
        map_object.fit_bounds(bounds, padding=(30, 30), max_zoom=13)
    return map_object


def export_frame(frame: pd.DataFrame, stations: list[dict[str, Any]], variables: list[dict[str, str]]) -> pd.DataFrame:
    output = frame.copy()
    station_lookup = {item["estacao"]: item["nome"] for item in stations}
    variable_lookup = {item["name"]: item["label"] for item in variables}
    if "estacao" in output.columns:
        output["estacao_nome"] = output["estacao"].map(station_lookup).fillna(output["estacao"])
    if "variavel" in output.columns:
        output["variavel_nome"] = output["variavel"].map(variable_lookup).fillna(output["variavel"])
    rename = {
        "timestamp": "data_hora",
        "valor": "valor_ou_media",
        "media": "media",
        "minimo": "minimo",
        "maximo": "maximo",
        "soma": "soma",
        "quantidade": "quantidade_registros",
        "unidade": "unidade",
        "fonte": "fonte",
        "tipo_dado": "tipo_dado",
        "estacao": "codigo_estacao",
        "variavel": "codigo_variavel",
        "estacao_nome": "estacao_nome",
        "variavel_nome": "variavel_nome",
    }
    return output.rename(columns=rename)


# --- Barra lateral institucional ---
with st.sidebar:
    st.markdown("### 🌦️ DEMEI")
    st.caption("Observatório do tempo · Ijuí / RS")
    st.write("Acompanhamento público das condições meteorológicas locais.")
    st.divider()
    configured_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", ""))
    admin_password_required = get_admin_password()
    with st.expander("Configurações da equipe", expanded=False):
        st.caption("Área restrita à equipe técnica que mantém o painel.")
        with st.form("api_connection_form", clear_on_submit=False):
            entered_url = st.text_input(
                "Endereço da fonte de dados",
                value=configured_url,
                placeholder="http://host.docker.internal:8000",
                help="Informe o endereço principal da fonte, sem acrescentar /docs.",
            )
            entered_pass = ""
            if admin_password_required:
                entered_pass = st.text_input("Senha da equipe", type="password")
            connect = st.form_submit_button("Conectar", type="primary", use_container_width=True)
        if connect:
            if admin_password_required and entered_pass != admin_password_required:
                st.error("Senha da equipe incorreta.")
            else:
                try:
                    clean_url = validate_base_url(entered_url)
                    st.session_state["api_base_url"] = clean_url
                    st.session_state.pop("station_select", None)
                    st.session_state.pop("variable_select", None)
                    clear_api_cache()
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

api_base_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", "")).strip()

st.markdown('<p class="hero-kicker">OBSERVATÓRIO DO TEMPO · IJUÍ / RS</p>', unsafe_allow_html=True)
st.title("Consulte as condições do tempo")
st.markdown(
    '<p class="hero-subtitle">Escolha uma estação, uma medida e um período para acompanhar o clima em Ijuí.</p>',
    unsafe_allow_html=True,
)

if not api_base_url:
    st.info("Este painel ainda não está conectado aos dados. Peça à equipe responsável para concluir a configuração.")
    st.stop()

health_error: str | None = None
try:
    cached_json(api_base_url, "/saude")
except WeatherApiError as exc:
    health_error = str(exc)

health_col, update_col, automatic_refresh_col = st.columns([4.2, 1.3, 2.5], vertical_alignment="center")
with health_col:
    if health_error:
        st.markdown('<span class="status-off">Conexão indisponível</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="status-ok">Dados conectados</span>', unsafe_allow_html=True)
with update_col:
    if st.button("Atualizar", key="header_refresh", use_container_width=True):
        clear_api_cache()
        st.rerun()
with automatic_refresh_col:
    automatic_refresh = st.toggle(
        "Atualização automática",
        value=True,
        key="automatic_refresh_toggle",
    )
if automatic_refresh:
    st_autorefresh(interval=300_000, key="dashboard_autorefresh")

stations: list[dict[str, Any]] = []
variables: list[dict[str, str]] = []
coverage = pd.DataFrame()
station_error: str | None = None
variable_error: str | None = None
coverage_error: str | None = None

try:
    stations = normalize_stations(cached_json(api_base_url, "/estacoes", {"apenas_ativas": True}))
except WeatherApiError as exc:
    station_error = str(exc)
try:
    variables = normalize_variables(cached_json(api_base_url, "/variaveis"))
except WeatherApiError as exc:
    variable_error = str(exc)
try:
    coverage = normalize_coverage(cached_json(api_base_url, "/cobertura"))
except WeatherApiError as exc:
    coverage_error = str(exc)

if health_error:
    st.error("Não foi possível atualizar os dados agora. Confira sua conexão ou tente novamente.")
if station_error:
    st.error("Não foi possível carregar a lista de estações.")
if variable_error:
    st.error("Não foi possível carregar a lista de medidas.")
if health_error or station_error or variable_error or coverage_error:
    with st.expander("Detalhes para a equipe de suporte"):
        for label, detail in (
            ("Conexão", health_error),
            ("Estações", station_error),
            ("Medidas", variable_error),
            ("Datas disponíveis", coverage_error),
        ):
            if detail:
                st.write(f"**{label}:** {detail}")

st.divider()
st.header("Escolha o que deseja consultar")
if not stations:
    if not station_error:
        st.info("Não há estações disponíveis no momento. Tente atualizar mais tarde.")
    st.stop()

station_name_counts = pd.Series([item["nome"] for item in stations]).value_counts()
station_labels = {}
for item in stations:
    label = item["nome"]
    if station_name_counts.get(label, 0) > 1 and item.get("fonte"):
        label = f"{label} · {item['fonte']}"
    station_labels[item["estacao"]] = label
station_keys = list(station_labels)
current_station_code = st.session_state.get("station_select")
if current_station_code not in station_keys:
    current_station_code = station_keys[0]
    st.session_state["station_select"] = current_station_code

station_col, variable_col, interval_col = st.columns([1.25, 1.35, 1])
with station_col:
    selected_station_code = st.selectbox(
        "Estação",
        options=station_keys,
        format_func=lambda code: station_labels.get(code, code),
        key="station_select",
    )
selected_station = next(item for item in stations if item["estacao"] == selected_station_code)
options = variable_choices(selected_station, variables)
if not options:
    st.info("Ainda não há medidas disponíveis para esta estação.")
    st.stop()
option_names = [item["name"] for item in options]
current_variable = st.session_state.get("variable_select")
if current_variable not in option_names:
    current_variable = option_names[0]
    st.session_state["variable_select"] = current_variable
with variable_col:
    selected_variable = st.selectbox(
        "Medida",
        options=option_names,
        format_func=lambda name: next(
            (
                f"{friendly_variable_label(item)} ({item['unit']})"
                if item["unit"]
                else friendly_variable_label(item)
            )
            for item in options
            if item["name"] == name
        ),
        key="variable_select",
    )
selected_variable_info = next(item for item in options if item["name"] == selected_variable)
selected_variable_label = friendly_variable_label(selected_variable_info)
selected_variable_icon = friendly_variable_icon(selected_variable)

interval_names = {"hora": "Por hora", "dia": "Por dia", "mes": "Por mês"}
if "interval_select" not in st.session_state:
    st.session_state["interval_select"] = "dia"
with interval_col:
    selected_interval = st.selectbox(
        "Ver dados por",
        options=list(interval_names),
        format_func=lambda value: interval_names[value],
        key="interval_select",
    )

# Atalhos rápidos de período
if "period_preset" not in st.session_state:
    st.session_state["period_preset"] = "Últimos 7 dias"
st.radio(
    "Período rápido",
    options=["Últimas 24h", "Últimos 7 dias", "Últimos 30 dias", "Personalizado"],
    horizontal=True,
    key="period_preset",
    on_change=apply_period_preset,
)

default_end = date.today()
default_start = default_end - timedelta(days=7)
if "start_date" not in st.session_state:
    st.session_state["start_date"] = default_start
if "end_date" not in st.session_state:
    st.session_state["end_date"] = default_end

start_date_col, end_date_col, period_help = st.columns([1, 1, 1.2], vertical_alignment="bottom")
with start_date_col:
    start_date = st.date_input(
        "Data inicial",
        max_value=default_end,
        format="DD/MM/YYYY",
        key="start_date",
        on_change=mark_custom_preset,
    )
with end_date_col:
    end_date = st.date_input(
        "Data final",
        max_value=default_end,
        format="DD/MM/YYYY",
        key="end_date",
        on_change=mark_custom_preset,
    )
with period_help:
    st.caption("Os horários seguem o fuso local de Ijuí (UTC-3).")

if start_date > end_date:
    st.error("A data final precisa ser igual ou posterior à data inicial.")
    st.stop()

series_error: str | None = None
try:
    with st.spinner("Buscando as medições…"):
        series, strategy, raw_total = cached_series(
            api_base_url,
            selected_station_code,
            selected_variable,
            start_date,
            end_date,
            selected_interval,
        )
except WeatherApiError as exc:
    series = pd.DataFrame()
    strategy = ""
    raw_total = None
    series_error = str(exc)
    st.error("Não foi possível carregar as medições. Tente atualizar ou escolha outro período.")

latest: dict[str, Any] | None = None
latest_error: str | None = None
try:
    latest = cached_latest(api_base_url, selected_station_code, selected_variable)
except WeatherApiError as exc:
    latest_error = str(exc)

unit = (
    str(latest.get("unidade") or selected_variable_info["unit"] or "")
    if latest
    else str(selected_variable_info["unit"] or "")
)
if series_error or latest_error:
    with st.expander("Detalhes para a equipe de suporte"):
        if series_error:
            st.write(f"**Histórico:** {series_error}")
        if latest_error:
            st.write(f"**Medida mais recente:** {latest_error}")

st.divider()
left_chart, right_latest = st.columns([1.75, 1], gap="large")

with left_chart:
    st.header(f"{selected_variable_icon} Histórico da medida")
    st.caption(
        f"{station_labels[selected_station_code]} · {selected_variable_label} · "
        f"{interval_names[selected_interval].lower()} "
        f"({start_date.strftime('%d/%m/%Y')} a {end_date.strftime('%d/%m/%Y')})"
    )

    if series.empty:
        st.info("Não encontramos medições para estas opções e datas.")
        bound_start, bound_end = coverage_date_bounds(coverage, selected_station_code, selected_variable)
        if bound_end is not None:
            suggested_start = max(bound_start or (bound_end - timedelta(days=7)), bound_end - timedelta(days=7))
            st.button(
                f"Ir para últimas medições disponíveis ({suggested_start.strftime('%d/%m/%Y')} a {bound_end.strftime('%d/%m/%Y')})",
                key="jump_latest_coverage",
                on_click=jump_to_available_period,
                args=(suggested_start, bound_end),
            )
    else:
        # Indicadores resumidos do período consultado
        is_rain = selected_variable.casefold() == "precipitacao"
        kpi_1, kpi_2, kpi_3 = st.columns(3)
        if is_rain:
            sum_col = "soma" if "soma" in series.columns and series["soma"].notna().any() else (
                "media" if "media" in series.columns and series["media"].notna().any() else "valor"
            )
            vals = series[sum_col].dropna() if sum_col in series.columns else pd.Series(dtype=float)
            with kpi_1:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Total no período</div>'
                    f'<div class="kpi-value">{display_number(vals.sum() if not vals.empty else None, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
            with kpi_2:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Média ({interval_names[selected_interval].lower()})</div>'
                    f'<div class="kpi-value">{display_number(vals.mean() if not vals.empty else None, 2)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
            with kpi_3:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Maior volume</div>'
                    f'<div class="kpi-value">{display_number(vals.max() if not vals.empty else None, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
        else:
            min_col = "minimo" if "minimo" in series.columns and series["minimo"].notna().any() else (
                "media" if "media" in series.columns and series["media"].notna().any() else "valor"
            )
            mean_col = "media" if "media" in series.columns and series["media"].notna().any() else "valor"
            max_col = "maximo" if "maximo" in series.columns and series["maximo"].notna().any() else (
                "media" if "media" in series.columns and series["media"].notna().any() else "valor"
            )
            min_val = series[min_col].dropna().min() if min_col in series.columns and not series[min_col].dropna().empty else None
            mean_val = series[mean_col].dropna().mean() if mean_col in series.columns and not series[mean_col].dropna().empty else None
            max_val = series[max_col].dropna().max() if max_col in series.columns and not series[max_col].dropna().empty else None
            with kpi_1:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Mínima no período</div>'
                    f'<div class="kpi-value">{display_number(min_val, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
            with kpi_2:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Média no período</div>'
                    f'<div class="kpi-value">{display_number(mean_val, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
            with kpi_3:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Máxima no período</div>'
                    f'<div class="kpi-value">{display_number(max_val, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )

        tab_chart, tab_table = st.tabs(["📈 Gráfico", "📋 Tabela e Exportação (.CSV)"])

        with tab_chart:
            st.plotly_chart(
                make_series_chart(
                    series,
                    f"{selected_variable_label} · {interval_names[selected_interval].lower()}",
                    unit,
                    selected_variable,
                ),
                use_container_width=True,
                theme=None,
                key="weather_series_chart",
                config={"displayModeBar": False},
                alt=(
                    f"Gráfico do histórico de {selected_variable_label.lower()} "
                    f"na estação {station_labels[selected_station_code]}, "
                    f"{interval_names[selected_interval].lower()}, "
                    f"de {start_date.strftime('%d/%m/%Y')} a {end_date.strftime('%d/%m/%Y')}."
                ),
            )
            if raw_total is not None and raw_total > 5_000:
                st.caption("Para este período, os valores são apresentados de forma resumida.")

        with tab_table:
            if strategy.startswith("Medições pontuais"):
                preferred_columns = ("timestamp", "valor")
            else:
                preferred_columns = ("timestamp", "media", "minimo", "maximo")
            selectable_columns = available_series_columns(series.columns)
            default_columns = [column for column in preferred_columns if column in selectable_columns]
            column_labels = {
                "timestamp": "Data e hora",
                "valor": "Medida",
                "media": "Média",
                "minimo": "Mínimo",
                "maximo": "Máximo",
                "soma": "Total",
                "quantidade": "Quantidade de medições",
                "unidade": "Unidade",
                "fonte": "Origem dos dados",
                "tipo_dado": "Como o dado foi obtido",
            }
            selected_columns = st.multiselect(
                "Informações exibidas na tabela e no arquivo",
                options=selectable_columns,
                default=default_columns,
                format_func=lambda column: column_labels.get(column, column),
                key="series_table_columns",
                help="Escolha quais colunas deseja visualizar e incluir no download.",
            )
            if not selected_columns:
                selected_columns = default_columns or selectable_columns[:2]

            selected_rows = series[selected_columns].copy()
            selected_rows["estacao"] = selected_station_code
            selected_rows["variavel"] = selected_variable
            table = export_frame(selected_rows, stations, variables)
            if "data_hora" in table:
                table["data_hora"] = pd.to_datetime(table["data_hora"], errors="coerce").dt.strftime("%d/%m/%Y %H:%M")
            table.rename(
                columns={
                    "data_hora": "Data e hora",
                    "valor_ou_media": "Valor",
                    "media": "Média",
                    "minimo": "Mínimo",
                    "maximo": "Máximo",
                    "soma": "Soma",
                    "quantidade_registros": "Quantidade de registros",
                    "unidade": "Unidade",
                    "fonte": "Origem dos dados",
                    "tipo_dado": "Como o dado foi obtido",
                    "codigo_estacao": "Identificador da estação",
                    "estacao_nome": "Estação",
                    "codigo_variavel": "Identificador da medida",
                    "variavel_nome": "Variável",
                },
                inplace=True,
            )

            csv_name = (
                f"serie_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}_"
                f"{start_date}_{end_date}.csv"
            )
            st.download_button(
                f"Baixar tabela completa (.CSV · {len(table):,} registros)".replace(",", "."),
                data=csv_bytes(table),
                file_name=csv_name,
                mime="text/csv",
                key="download_series_csv",
                use_container_width=True,
            )

            visible_table = table.drop(
                columns=["Identificador da estação", "Identificador da medida"],
                errors="ignore",
            ).head(150).copy()
            if "Variável" in visible_table:
                visible_table["Variável"] = selected_variable_label
            for column in ("Valor", "Média", "Mínimo", "Máximo", "Soma"):
                if column in visible_table:
                    visible_table[column] = visible_table[column].map(
                        lambda value: display_number(value, 2) if pd.notna(value) else "—"
                    )
            if "Quantidade de registros" in visible_table:
                visible_table["Quantidade de registros"] = visible_table["Quantidade de registros"].map(
                    lambda value: display_number(value, 0) if pd.notna(value) else "—"
                )
            st.dataframe(visible_table, use_container_width=True, hide_index=True)
            if len(table) > len(visible_table):
                st.caption(
                    f"Exibindo os primeiros {len(visible_table)} registros. "
                    "Use o botão acima para baixar a série completa."
                )

with right_latest:
    with st.container(border=True):
        st.header(f"{selected_variable_icon} Medida mais recente")
        if latest_error:
            st.error("Não foi possível consultar a medida mais recente.")
        elif latest is None:
            st.info("Ainda não há uma medida disponível para esta estação e escolha.")
        else:
            latest_value = latest.get("valor")
            metric_unit = latest.get("unidade") or unit
            if latest_value is None:
                st.metric(selected_variable_label, "Sem valor")
            else:
                formatted_latest = display_number(latest_value, 2)
                if selected_variable.casefold() == "direcao_vento":
                    cardinal = wind_direction_cardinal(latest_value)
                    if cardinal:
                        formatted_latest = f"{formatted_latest} ({cardinal})"
                st.metric(
                    f"{selected_variable_label} · {metric_unit}".strip(" ·"),
                    formatted_latest,
                )

                # Comparação rápida com a média do período consultado (exceto chuva e direção)
                if (
                    not series.empty
                    and selected_variable.casefold() not in {"precipitacao", "direcao_vento"}
                ):
                    ref_col = "media" if "media" in series.columns and series["media"].notna().any() else "valor"
                    if ref_col in series.columns and not series[ref_col].dropna().empty:
                        period_mean = float(series[ref_col].dropna().mean())
                        diff = float(latest_value) - period_mean
                        if abs(diff) >= 0.05:
                            direction_word = "acima" if diff > 0 else "abaixo"
                            arrow = "▲" if diff > 0 else "▼"
                            st.markdown(
                                f'<div class="trend-pill">{arrow} {display_number(abs(diff), 1)} {html.escape(metric_unit)} '
                                f'{direction_word} da média do período</div>',
                                unsafe_allow_html=True,
                            )

            st.write(f"**Estação:** {selected_station['nome']}")
            st.write(f"**Registrada em:** {display_date(latest.get('timestamp'))}")
            freshness, is_fresh = measurement_freshness(latest.get("timestamp"))
            if is_fresh is True:
                st.success(freshness)
            elif is_fresh is False:
                st.warning(f"{freshness}. Confira a data antes de usar este valor.")
            else:
                st.info(freshness)
            with st.expander("Detalhes desta medida"):
                st.write(f"**Origem dos dados:** {latest.get('fonte') or 'Não informada'}")
                st.write(f"**Como foi obtida:** {friendly_measure_type(latest.get('tipo_dado'))}")
                latest_frame = pd.DataFrame([latest])
                st.download_button(
                    "Baixar medida (.CSV)",
                    data=csv_bytes(latest_frame),
                    file_name=f"medida_mais_recente_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}.csv",
                    mime="text/csv",
                    key="download_latest_csv",
                    use_container_width=True,
                )

st.divider()
st.header("Estações meteorológicas")
st.caption("A estação selecionada no painel aparece destacada em âmbar no mapa abaixo.")
st.write("Estações no mapa: " + "; ".join(str(item["nome"]) for item in stations))
station_map = make_station_map(stations, selected_station_code)
if station_map is None:
    st.info("Ainda não há localização disponível para mostrar no mapa.")
else:
    st_folium(
        station_map,
        height=390,
        use_container_width=True,
        returned_objects=[],
        key="station_map",
    )
    with st.expander("Ver coordenadas e baixar localizações"):
        raw_coordinates = [
            {
                "Estação": item["nome"],
                "Latitude": item["latitude"],
                "Longitude": item["longitude"],
                "Altitude (m)": item["altitude"],
            }
            for item in stations
        ]
        display_coordinates = [
            {
                "Estação": item["nome"],
                "Latitude": f"{item['latitude']:.4f}".replace(".", ",") if item.get("latitude") is not None else "—",
                "Longitude": f"{item['longitude']:.4f}".replace(".", ",") if item.get("longitude") is not None else "—",
                "Altitude (m)": display_number(item["altitude"], 0),
            }
            for item in stations
        ]
        st.dataframe(pd.DataFrame(display_coordinates), use_container_width=True, hide_index=True)
        st.download_button(
            "Baixar localizações (.CSV)",
            data=csv_bytes(pd.DataFrame(raw_coordinates)),
            file_name="estacoes_meteorologicas_ijui.csv",
            mime="text/csv",
            key="download_stations_csv",
        )

st.divider()
with st.expander("Sobre as medidas e o histórico de dados"):
    st.header("Medidas e histórico disponíveis")
    st.subheader("O que cada medida significa")
    if variables:
        variable_frame = pd.DataFrame(
            [
                {
                    "Medida": friendly_variable_label(item),
                    "Unidade": item["unit"] or "Não informada",
                    "Significado": friendly_variable_description(item),
                }
                for item in variables
            ]
        ).drop_duplicates(subset=["Medida"])
        st.dataframe(variable_frame, use_container_width=True, hide_index=True)
    else:
        st.info("A lista de medidas não está disponível no momento.")

    st.subheader("Datas disponíveis por estação")
    if coverage_error:
        st.warning("Não foi possível carregar as datas disponíveis neste momento.")
    elif coverage.empty:
        st.info("Ainda não há informações sobre as datas disponíveis.")
    else:
        station_lookup = {item["estacao"]: item["nome"] for item in stations}
        variable_lookup = {
            item["name"]: friendly_variable_label(item)
            for item in variables
        }
        visible_coverage = coverage.drop(columns=["_original"], errors="ignore").copy()
        visible_coverage["estacao"] = visible_coverage["estacao"].map(station_lookup).fillna(visible_coverage["estacao"])
        visible_coverage["variavel"] = visible_coverage["variavel"].map(variable_lookup).fillna(visible_coverage["variavel"])
        visible_coverage.rename(
            columns={
                "estacao": "Estação",
                "variavel": "Medida",
                "inicio": "Primeira data",
                "fim": "Data mais recente",
                "registros": "Número de medições",
            },
            inplace=True,
        )
        base_columns = [
            column
            for column in ("Estação", "Medida", "Primeira data", "Data mais recente", "Número de medições")
            if column in visible_coverage
        ]
        extra_api_columns = [column for column in visible_coverage.columns if str(column).startswith("API: ")]
        visible_coverage = visible_coverage[base_columns + extra_api_columns]

        for column in ("Primeira data", "Data mais recente"):
            if column in visible_coverage:
                parsed = pd.to_datetime(visible_coverage[column], errors="coerce")
                fallback = (
                    visible_coverage[column]
                    .fillna("—")
                    .astype(str)
                    .str.strip()
                    .replace({"": "—", "None": "—", "nan": "—", "NaT": "—"})
                )
                visible_coverage[column] = parsed.dt.strftime("%d/%m/%Y").fillna(fallback)
        st.dataframe(visible_coverage, use_container_width=True, hide_index=True)
        st.download_button(
            "Baixar histórico (.CSV)",
            data=csv_bytes(visible_coverage),
            file_name="historico_dados_meteorologicos.csv",
            mime="text/csv",
            key="download_coverage_csv",
        )

st.divider()
st.caption("Dados meteorológicos de Ijuí, Rio Grande do Sul. As informações são mostradas conforme recebidas das fontes de medição.")
deu esse erro

O erro ocorreu porque, ao copiar e colar o código, houve uma quebra de linha no meio da string na linha 344 do app.py (name="Faixa ficou separado de mín.–máx.",). Em Python, textos entre aspas simples ou duplas precisam começar e terminar na mesma linha.   
image_af4b7c.png

Para corrigir:

Abra o arquivo dashboard_diovana/app.py na linha 344.   
image_af4b7c.png

Deixe o parâmetro name inteiro na mesma linha:

Python
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame["minimo"],
                        mode="lines",
                        line={"width": 0},
                        fill="tonexty",
                        fillcolor=CORES["faixa"],
                        hovertemplate=f"Mínima: %{{y:.2f}} {escaped_unit}<extra></extra>",
                        showlegend=True,
                        name="Faixa mín.–máx.",
                    )
                )
Verifique se o editor não quebrou nenhuma outra linha longa com aspas ao colar e faça o commit/push para atualizar o app no Streamlit Cloud.


image_af4b7c.png
O erro ModuleNotFoundError indica que o Streamlit Cloud não encontrou o ficheiro tema.py na pasta onde o app.py está a ser executado (/mount/src/projeto-demei/dashboard_diovana/). Como a importação anterior (chart_utils) passou sem falhas, o tema.py ainda não está nessa mesma pasta no repositório do GitHub.   
image_af4f99.png
+ 2

Para resolver, siga estes passos:

Coloque o tema.py na pasta correta: Certifique-se de que o ficheiro está dentro de dashboard_diovana/, exatamente ao lado de app.py e chart_utils.py:   
tema.py
+ 2

Plaintext
projeto-demei/
└── dashboard_diovana/
    ├── app.py
    ├── chart_utils.py
    └── tema.py
Confirme o nome do ficheiro: O servidor do Streamlit Cloud corre em Linux e distingue maiúsculas de minúsculas. O nome tem de ser exatamente tema.py (tudo em minúsculas e sem extensão .txt oculta).

Envie o ficheiro para o GitHub: Adicione o tema.py ao repositório, faça commit e push para o ramo (branch) ligado ao Streamlit Cloud. Assim que o ficheiro aparecer na pasta dashboard_diovana/ no GitHub, a aplicação recarrega automaticamente.

Caso o tema.py tenha sido colocado propositadamente na raiz do repositório (projeto-demei/tema.py) para ser partilhado por várias pastas, adicione estas linhas antes do from tema import CORES, aplicar_tema no topo do app.py:   
tema.py
+ 1

Python
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
no repositório esta assim

O arquivo tema.py ainda não foi enviado para essa pasta do repositório (onde estão app.py, chart_utils.py e weather_api.py), por isso o Streamlit Cloud não consegue importá-lo.   
image_af533e.png

Para criar o arquivo diretamente pelo GitHub nessa pasta:

Nessa mesma tela do repositório, clique no botão Add file (acima da lista de arquivos, à direita) e selecione Create new file.

No campo de nome do arquivo (Name your file...), digite exatamente tema.py.

Cole todo o código do tema.py na área de edição.

Clique em Commit changes... (botão verde no canto superior direito) e confirme o commit.

Assim que o tema.py aparecer na lista ao lado de app.py e chart_utils.py, o Streamlit Cloud recarregará o painel automaticamente. Aproveite para confirmar também se o chart_utils.py dessa pasta já está com a versão atualizada que você anexou.

será que o tema é esse

[theme]

base = "light"

primaryColor = "#31572c"

backgroundColor = "#f4f3eb"

secondaryBackgroundColor = "#fffef9"

textColor = "#263226"

font = "sans serif"



[server]

headless = true

port = 8501

address = "0.0.0.0"



[browser]

gatherUsageStats = false

Não — esse conteúdo que você encontrou é o arquivo de configuração nativo .streamlit/config.toml (que fica dentro da pasta .streamlit do repositório), e não o tema.py que o app.py está tentando importar.   
image_af4f99.png
+ 1

Os dois arquivos têm funções diferentes e trabalham juntos:

.streamlit/config.toml (o que você colou agora): Define apenas a paleta base nativa do Streamlit e as configurações do servidor (port = 8501, headless = true). Não apague nem altere esse arquivo — mantenha-o exatamente como está dentro da pasta .streamlit.

tema.py (o arquivo Python que você anexou antes): Contém o dicionário CORES e a função aplicar_tema() com o visual personalizado (fonte Manrope, cartões translúcidos, bordas arredondadas e animações).   
tema.py
+ 1

Para o painel carregar sem erro, crie o tema.py na pasta principal (ao lado de app.py e chart_utils.py, fora da pasta .streamlit):

Volte para a pasta principal do repositório onde estão listados app.py, chart_utils.py e weather_api.py.

Clique em Add file e selecione Create new file.

Digite o nome tema.py, cole o código Python do tema que você enviou anteriormente e clique em Commit changes....   
tema.py
+ 1

Pode me mandar novamente o código completo do tema.py para eu colar no GitHub?

Salve o conteúdo abaixo como tema.py na mesma pasta onde está o app.py (dashboard_diovana/tema.py) e faça o commit no GitHub:   
tema.py

Python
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
ok, salvei

Perfeito! Como o arquivo foi salvo direto no GitHub, o Streamlit Cloud identifica a alteração e reinicia o painel automaticamente em alguns segundos.

Se a tela não atualizar sozinha, recarregue a página no navegador (F5) ou clique em Manage app (no canto inferior direito) → Reboot app.

O painel abriu normalmente com o visual novo ou apareceu mais algum aviso?

O erro ModuleNotFoundError continua a aparecer porque o servidor do Streamlit Cloud ainda não consegue localizar o ficheiro tema.py dentro da pasta /mount/src/projeto-demei/dashboard_diovana/ durante a execução do app.py.   
image_af5ac4.png

Verifique estes três pontos por ordem:

Confirme a pasta e o ramo (branch) no GitHub   
image_af533e.png
+ 1

Abra a pasta dashboard_diovana no repositório e confirme se o tema.py aparece exatamente ao lado de app.py e chart_utils.py.

Verifique no seletor de branch (no topo esquerdo do GitHub, geralmente main) se o commit não foi guardado num ramo novo ou num Pull Request. O Streamlit Cloud só atualiza quando o ficheiro está no ramo principal ligado à aplicação.

Force o reinício da aplicação no Streamlit Cloud   
image_af5ac4.png

No canto inferior direito do ecrã do Streamlit, clique em Manage app.

Abra o menu de três pontos (⋮) e selecione Reboot app para obrigar o servidor a ler novamente os ficheiros do GitHub.

Confirme o nome exato do ficheiro

Na lista do GitHub, certifique-se de que o nome é exatamente tema.py (tudo em minúsculas, sem espaços no início ou no fim e sem extensões extra como tema.py.txt).

eu coloquei aqui

Na imagem vê-se o motivo do erro: o ficheiro foi guardado apenas como tema, sem a extensão .py, e o Python só reconhece módulos que terminam em .py.   
image_af5b5d.png

Para corrigir diretamente no GitHub:

Na pasta dashboard_diovana, clique no ficheiro tema.

Clique no ícone do lápis (Edit this file) no canto superior direito.

No campo com o nome do ficheiro no topo, altere de tema para tema.py.

Clique em Commit changes... e confirme a alteração.   
image_af5b5d.png

Assim que o ficheiro passar a chamar-se tema.py, o Streamlit Cloud reinicia automaticamente e o painel carrega com o novo tema.

não está ficando igual a esta

Para o painel ficar idêntico à prévia HTML (demei-painel-previa (1).html), além de garantir que o ficheiro no GitHub esteja renomeado de tema para tema.py, existem 6 diferenças visuais e estruturais entre a prévia e os ficheiros atuais (tema.py e app.py):   
image_af5b5d.png
+ 2

Largura da página: a prévia usa max-width: 1200px, enquanto o tema.py estava com 1500px (deixando o painel muito esticado).   
demei-painel-previa (1).html
+ 1

Fonte Geist Mono: a prévia carrega Manrope e Geist Mono (usada no subtítulo superior e nos rótulos dos KPIs), mas o tema.py importava apenas Manrope.   
tema.py
+ 1

Cartão e estilo do gráfico: na prévia, o gráfico fica dentro de um cartão translúcido (.glass), com fundo transparente, linha verde-escura (#244323), marcadores visíveis e linhas de grade em #E7E1DA. No app.py, o Plotly usava fundo opaco (#fffef9) sem cartão.   
demei-painel-previa (1).html
+ 1

Card da direita (Medida mais recente): a prévia exibe o número grande (.big de 44px) com espaçamento compacto, enquanto o st.metric nativo do Streamlit cria margens muito largas.   
demei-painel-previa (1).html

Seção Medidas e histórico disponíveis: na prévia, a tabela de datas disponíveis aparece aberta diretamente no fim da página; no app.py, estava escondida dentro de um st.expander.   
demei-painel-previa (1).html

Abas, mapa e bordas: o indicador vermelho padrão das abas do Streamlit, as bordas arredondadas do mapa (20px) e os atrasos escalonados da animação (animation-delay) precisavam de regras explícitas no CSS.   
tema.py
+ 1

Passo 1: Atualize o tema.py (e confirme o nome tema.py no GitHub)
Substitua todo o conteúdo do arquivo tema.py por este:   
tema.py
+ 1

Python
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
h1 { font-size: clamp(1.9rem, 4.4vw, 2.75rem) !important; font-weight: 800 !important; line-height: 1.08 !important; letter-spacing: -.035em !important; }
h2 { font-size: 1.5rem !important; font-weight: 800 !important; }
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
  margin: 0 0 .35rem;
  font-family: "Geist Mono", ui-monospace, monospace;
}
.hero-subtitle { color: var(--muted); font-size: 1.08rem; line-height: 1.5; margin: .35rem 0 .6rem; }
.status-ok {
  display: inline-block;
  color: var(--ink);
  background: #e8f3e6;
  border: 1px solid #9fc79a;
  border-radius: 999px;
  padding: .35rem .9rem;
  font-size: .92rem;
  font-weight: 700;
}
.status-ok::before { content: "● "; color: #2f7d32; }
.status-off {
  display: inline-block;
  color: #7a1d1d;
  background: #fff0ef;
  border: 1px solid #d7a09c;
  border-radius: 999px;
  padding: .35rem .9rem;
  font-size: .92rem;
  font-weight: 700;
}

/* Cartões de vidro (.glass e .side) */
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stVerticalBlockBorderWrapper"] > div {
  background: var(--glass) !important;
  border: 1px solid rgba(49,87,44,.35) !important;
  border-radius: 22px !important;
  box-shadow: var(--shadow), 0 0 40px rgba(49,87,44,.12) !important;
  backdrop-filter: blur(14px);
}
[data-testid="stVerticalBlockBorderWrapper"] > div { padding: 1.2rem 1.25rem; }
[data-testid="stForm"] { border: 0; padding: 0; }

.glass-chart-box {
  background: var(--glass);
  border: 1px solid var(--rim);
  border-radius: 18px;
  box-shadow: var(--shadow);
  backdrop-filter: blur(14px);
  padding: .5rem;
}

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

/* Destaque da medida mais recente igual ao .big da prévia */
.latest-sub { color: var(--muted); font-size: .95rem; margin: .5rem 0 .15rem; }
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
hr { border-color: var(--rim); margin: 1.5rem 0; }
footer { visibility: hidden; }

/* Entrada animada igual à prévia */
@keyframes rise {
  from { opacity: 0; transform: translateY(24px) scale(.96); }
  to { opacity: 1; transform: none; }
}
@media (prefers-reduced-motion: no-preference) {
  .hero-kicker, .hero-subtitle, .kpi-card, .glass-chart-box, [data-testid="stVerticalBlockBorderWrapper"] {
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
Passo 2: Atualize o app.py
Substitua o conteúdo do app.py pela versão abaixo (que ajusta o gráfico transparente dentro do cartão de vidro, o card da medida mais recente com número grande .latest-big, o mapa com legenda limpa e a tabela de histórico aberta na base da página):   
demei-painel-previa (1).html

Python
from __future__ import annotations

import html
import os
from datetime import date, timedelta
from typing import Any

import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_autorefresh import st_autorefresh
from streamlit_folium import st_folium

from chart_utils import available_series_columns, month_axis_settings
from tema import CORES, aplicar_tema
from weather_api import (
    WeatherApiError,
    coverage_date_bounds,
    csv_bytes,
    get_json,
    load_latest,
    load_time_series,
    measurement_freshness,
    normalize_coverage,
    normalize_stations,
    normalize_variables,
    safe_filename,
    validate_base_url,
    wind_direction_cardinal,
)

st.set_page_config(
    page_title="DEMEI · Observatório do Tempo",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

aplicar_tema()

# Ajustes de acessibilidade (WCAG / leitores de tela) para componentes nativos do Streamlit e Leaflet.
st.html(
    """
    <script>
    (() => {
      const localizeMapControls = (mapFrame) => {
        const mapDocument = mapFrame.contentDocument;
        if (!mapDocument?.documentElement || !mapDocument.head) return;
        mapDocument.documentElement.lang = "pt-BR";
        const zoomIn = mapDocument.querySelector(".leaflet-control-zoom-in");
        const zoomOut = mapDocument.querySelector(".leaflet-control-zoom-out");
        if (zoomIn) {
          zoomIn.setAttribute("aria-label", "Aumentar o zoom do mapa");
          zoomIn.setAttribute("title", "Aumentar o zoom do mapa");
        }
        if (zoomOut) {
          zoomOut.setAttribute("aria-label", "Diminuir o zoom do mapa");
          zoomOut.setAttribute("title", "Diminuir o zoom do mapa");
        }
        if (!mapDocument.getElementById("demei-map-focus-style")) {
          const focusStyle = mapDocument.createElement("style");
          focusStyle.id = "demei-map-focus-style";
          focusStyle.textContent =
            ".leaflet-control-zoom a:focus-visible { outline: 3px solid #155eef !important; outline-offset: 2px !important; }";
          mapDocument.head.appendChild(focusStyle);
        }
      };

      const applyAccessibilityLabels = () => {
        document.documentElement.lang = "pt-BR";

        const skipLink = document.querySelector('[data-testid="stSkipToContent"]');
        if (skipLink) {
          skipLink.textContent = "Pular para o conteúdo principal";
          skipLink.setAttribute("aria-label", "Pular para o conteúdo principal");
        }

        document.querySelectorAll('a[aria-label="Link to heading"]').forEach((link) => {
          link.setAttribute("aria-label", "Link para este título");
        });

        document.querySelectorAll('[data-testid="stDateInput"]').forEach((widget) => {
          const group = widget.querySelector('[role="group"]');
          const label = group?.getAttribute("aria-label") || "data";
          const parts = { day: "Dia", month: "Mês", year: "Ano" };
          widget.querySelectorAll('[role="spinbutton"]').forEach((field) => {
            const part = field.getAttribute("aria-label")?.split(",")[0].trim().toLowerCase();
            if (parts[part]) field.setAttribute("aria-label", `${parts[part]} de ${label.toLowerCase()}`);
          });
          const dateField = widget.querySelector('input[type="date"]');
          if (dateField) dateField.setAttribute("aria-label", `${label}, dia, mês e ano`);
          const calendarButton = widget.querySelector('[data-testid="stDateInputCalendarButton"]');
          if (calendarButton) {
            const accessibleName = `Abrir calendário — ${label.toLowerCase()}`;
            calendarButton.setAttribute("aria-label", accessibleName);
            calendarButton.setAttribute("title", accessibleName);
          }
        });

        document.querySelectorAll('button[aria-label="Open"]').forEach((button) => {
          button.setAttribute("aria-label", "Abrir opções");
        });

        const sidebarButton = document.querySelector('[data-testid="stExpandSidebarButton"]');
        if (sidebarButton) {
          const isExpanded = sidebarButton.getAttribute("aria-expanded") === "true";
          sidebarButton.setAttribute("aria-label", isExpanded ? "Recolher menu lateral" : "Abrir menu lateral");
        }

        const refreshFrame = document.querySelector('iframe[title="streamlit_autorefresh.st_autorefresh"]');
        if (refreshFrame) refreshFrame.setAttribute("aria-hidden", "true");

        document.querySelectorAll('[data-testid="stTableStyledTable"]').forEach((table) => {
          const scrollRegion = table.parentElement;
          if (!scrollRegion || scrollRegion.scrollWidth <= scrollRegion.clientWidth + 2) return;
          const headers = Array.from(table.querySelectorAll("thead th"))
            .map((header) => header.innerText.trim())
            .filter(Boolean);
          const tableName = headers.length ? `Tabela com as colunas: ${headers.join(", ")}` : "Tabela de dados";
          scrollRegion.setAttribute("role", "region");
          scrollRegion.setAttribute("tabindex", "0");
          scrollRegion.setAttribute(
            "aria-label",
            `${tableName}. Use as setas esquerda e direita para percorrer as colunas.`,
          );
        });

        const mapFrame = document.querySelector('iframe[src*="streamlit_folium.st_folium"]');
        if (mapFrame) {
          mapFrame.title = "Mapa interativo das estações meteorológicas de Ijuí";
          if (!mapFrame.dataset.demeiAccessibility) {
            mapFrame.dataset.demeiAccessibility = "true";
            mapFrame.addEventListener("load", () => localizeMapControls(mapFrame));
          }
          localizeMapControls(mapFrame);
        }
      };

      applyAccessibilityLabels();
    })();
    </script>
    """,
    unsafe_allow_javascript=True,
)


@st.cache_data(ttl=180, show_spinner=False)
def cached_json(base_url: str, path: str, params: dict[str, Any] | None = None) -> Any:
    return get_json(base_url, path, params)


@st.cache_data(ttl=180, show_spinner=False)
def cached_series(
    base_url: str,
    station: str,
    variable: str,
    start: date,
    end: date,
    interval: str,
) -> tuple[pd.DataFrame, str, int | None]:
    return load_time_series(base_url, station, variable, start, end, interval)


@st.cache_data(ttl=120, show_spinner=False)
def cached_latest(base_url: str, station: str, variable: str) -> dict[str, Any] | None:
    return load_latest(base_url, station, variable)


def clear_api_cache() -> None:
    st.cache_data.clear()


def get_admin_password() -> str:
    env_pass = os.getenv("ADMIN_PASSWORD", "").strip()
    if env_pass:
        return env_pass
    try:
        return str(st.secrets.get("ADMIN_PASSWORD", "")).strip()
    except Exception:
        return ""


def apply_period_preset() -> None:
    preset = st.session_state.get("period_preset")
    today = date.today()
    if preset == "Últimas 24h":
        st.session_state["start_date"] = today - timedelta(days=1)
        st.session_state["end_date"] = today
        st.session_state["interval_select"] = "hora"
    elif preset == "Últimos 7 dias":
        st.session_state["start_date"] = today - timedelta(days=7)
        st.session_state["end_date"] = today
        st.session_state["interval_select"] = "dia"
    elif preset == "Últimos 30 dias":
        st.session_state["start_date"] = today - timedelta(days=30)
        st.session_state["end_date"] = today
        st.session_state["interval_select"] = "dia"


def mark_custom_preset() -> None:
    st.session_state["period_preset"] = "Personalizado"


def jump_to_available_period(target_start: date, target_end: date) -> None:
    st.session_state["start_date"] = target_start
    st.session_state["end_date"] = target_end
    st.session_state["period_preset"] = "Personalizado"
    st.session_state["interval_select"] = "hora" if (target_end - target_start).days <= 2 else "dia"


def display_date(value: Any) -> str:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return "—" if value in (None, "") else str(value)
    return parsed.strftime("%d/%m/%Y %H:%M")


def display_number(value: Any, decimals: int = 1) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{float(value):,.{decimals}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def variable_choices(station: dict[str, Any], variables: list[dict[str, str]]) -> list[dict[str, str]]:
    names = station.get("variaveis") or []
    if not names:
        return variables
    by_name = {item["name"].casefold(): item for item in variables}
    choices = []
    for name in names:
        key = str(name)
        choices.append(by_name.get(key.casefold(), {"name": key, "label": key, "unit": ""}))
    return choices


def friendly_variable_label(item: dict[str, str]) -> str:
    labels = {
        "temperatura": "Temperatura do ar",
        "umidade_relativa": "Umidade do ar",
        "precipitacao": "Chuva",
        "irradiancia": "Intensidade da luz solar",
        "velocidade_vento": "Velocidade do vento",
        "direcao_vento": "Direção do vento",
    }
    return labels.get(item["name"].casefold(), item["label"])


def friendly_variable_icon(variable_name: str) -> str:
    icons = {
        "temperatura": "🌡️",
        "umidade_relativa": "💧",
        "precipitacao": "🌧️",
        "irradiancia": "☀️",
        "velocidade_vento": "💨",
        "direcao_vento": "🧭",
    }
    return icons.get(variable_name.casefold(), "📊")


def friendly_variable_description(item: dict[str, str]) -> str:
    descriptions = {
        "temperatura": "Temperatura do ar medida à sombra, a cerca de 2 metros do solo.",
        "umidade_relativa": "Percentual de vapor d'água no ar em relação ao máximo suportado.",
        "precipitacao": "Volume de chuva acumulado no período (1 mm equivale a 1 litro por m²).",
        "irradiancia": "Energia da radiação solar incidente; dias de céu limpo costumam passar de 800 W/m².",
        "velocidade_vento": "Rapidez do deslocamento do ar; acima de 10 m/s (36 km/h) indica vento forte.",
        "direcao_vento": "Origem do vento em graus (0°/360° = Norte, 90° = Leste, 180° = Sul, 270° = Oeste).",
    }
    return descriptions.get(item["name"].casefold(), "Medida meteorológica registrada pela estação.")


def friendly_measure_type(value: Any) -> str:
    labels = {
        "medido": "Observação registrada pela estação",
        "observado": "Observação registrada pela estação",
        "estimado": "Estimativa meteorológica",
    }
    return labels.get(str(value or "").casefold(), str(value or "Não informado"))


def normalize_plot_frame(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    if output.empty:
        return output
    if "timestamp" in output.columns:
        output["timestamp"] = pd.to_datetime(output["timestamp"], errors="coerce")
        output = output.dropna(subset=["timestamp"]).sort_values("timestamp")
    return output


def make_series_chart(frame: pd.DataFrame, title: str, unit: str, variable_name: str = "") -> go.Figure:
    frame = normalize_plot_frame(frame)
    figure = go.Figure()
    if frame.empty:
        return figure

    var_key = variable_name.casefold()
    escaped_unit = html.escape(unit)
    line_color = CORES["verde_escuro"]

    if var_key == "precipitacao":
        has_sum = "soma" in frame.columns and frame["soma"].notna().any()
        has_mean = "media" in frame.columns and frame["media"].notna().any()
        y_col = "soma" if has_sum else ("media" if has_mean else "valor")
        label_name = "Chuva acumulada" if has_sum else "Chuva"
        if y_col in frame.columns:
            figure.add_trace(
                go.Bar(
                    x=frame["timestamp"],
                    y=frame[y_col],
                    name=label_name,
                    marker_color="#2b6cb0",
                    hovertemplate=(
                        "%{x|%d/%m/%Y %H:%M}<br>"
                        + f"{label_name}: %{{y:.2f}} {escaped_unit}<extra></extra>"
                    ),
                )
            )
    else:
        if {"minimo", "maximo"}.issubset(frame.columns):
            if frame["minimo"].notna().any() and frame["maximo"].notna().any():
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame["maximo"],
                        mode="lines",
                        line={"width": 0},
                        hovertemplate=f"Máxima: %{{y:.2f}} {escaped_unit}<extra></extra>",
                        showlegend=False,
                        name="Máximo",
                    )
                )
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame["minimo"],
                        mode="lines",
                        line={"width": 0},
                        fill="tonexty",
                        fillcolor=CORES["faixa"],
                        hovertemplate=f"Mínima: %{{y:.2f}} {escaped_unit}<extra></extra>",
                        showlegend=True,
                        name="Faixa mín.–máx.",
                    )
                )

        has_aggregate_mean = "media" in frame.columns and frame["media"].notna().any()
        value_name = "media" if has_aggregate_mean else "valor"
        if value_name in frame.columns:
            series_label = "Média" if value_name == "media" else "Valor"
            trace_mode = "lines+markers" if len(frame) <= 60 else "lines"
            if var_key == "direcao_vento":
                cardinals = [wind_direction_cardinal(v) for v in frame[value_name]]
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame[value_name],
                        mode=trace_mode,
                        name=series_label,
                        customdata=cardinals,
                        line={"color": line_color, "width": 2.8, "shape": "linear"},
                        marker={"color": line_color, "size": 7},
                        hovertemplate=(
                            "%{x|%d/%m/%Y %H:%M}<br>"
                            + f"{series_label}: %{{y:.1f}}{escaped_unit} (%{{customdata}})<extra></extra>"
                        ),
                    )
                )
            else:
                figure.add_trace(
                    go.Scatter(
                        x=frame["timestamp"],
                        y=frame[value_name],
                        mode=trace_mode,
                        name=series_label,
                        line={"color": line_color, "width": 2.8, "shape": "spline"},
                        marker={"color": line_color, "size": 7},
                        hovertemplate=(
                            "%{x|%d/%m/%Y %H:%M}<br>"
                            + f"{series_label}: %{{y:.2f}} {escaped_unit}<extra></extra>"
                        ),
                    )
                )

    figure.update_layout(
        title={"text": f"<b>{html.escape(title)}</b>", "font": {"size": 16, "color": CORES["tinta"]}},
        height=355,
        margin={"l": 62, "r": 20, "t": 54, "b": 36},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Manrope, Arial, sans-serif", "color": CORES["tinta"], "size": 13},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.13, "x": 1, "xanchor": "right"},
        xaxis={"title": None, "showgrid": False, "zeroline": False, "tickfont": {"size": 13}},
        yaxis={
            "title": {"text": f"Valor ({unit})" if unit else "Valor", "standoff": 12},
            "gridcolor": CORES["grade"],
            "zeroline": False,
            "automargin": True,
            "tickfont": {"size": 13},
        },
    )
    figure.update_xaxes(**month_axis_settings(frame["timestamp"]))
    return figure


def make_station_map(stations: list[dict[str, Any]], selected_code: str | None = None) -> folium.Map | None:
    located = [
        station
        for station in stations
        if isinstance(station.get("latitude"), (int, float))
        and isinstance(station.get("longitude"), (int, float))
        and -90 <= station["latitude"] <= 90
        and -180 <= station["longitude"] <= 180
    ]
    if not located:
        return None
    center = [
        sum(station["latitude"] for station in located) / len(located),
        sum(station["longitude"] for station in located) / len(located),
    ]
    map_object = folium.Map(
        location=center,
        zoom_start=11 if len(located) > 1 else 13,
        tiles="OpenStreetMap",
        control_scale=True,
        prefer_canvas=True,
    )
    for station in located:
        is_selected = selected_code is not None and station["estacao"] == selected_code
        name = html.escape(str(station.get("nome", station["estacao"])))
        source = html.escape(str(station.get("fonte") or "Não informada"))
        altitude = station.get("altitude")
        altitude_text = f"<br>Altitude: {display_number(altitude, 0)} m" if altitude is not None else ""
        badge = "<br><em>Estação selecionada no painel</em>" if is_selected else ""
        popup = folium.Popup(
            f"<strong>{name}</strong>{badge}<br>Origem dos dados: {source}{altitude_text}",
            max_width=290,
            show=is_selected,
        )
        folium.CircleMarker(
            location=[station["latitude"], station["longitude"]],
            radius=12 if is_selected else 9,
            color=CORES["verde_escuro"] if is_selected else "#ffffff",
            weight=3 if is_selected else 2.5,
            fill=True,
            fill_color=CORES["ambar"] if is_selected else CORES["verde"],
            fill_opacity=0.95,
            tooltip=f"{name} (selecionada)" if is_selected else name,
            popup=popup,
        ).add_to(map_object)
    if len(located) > 1:
        bounds = [[item["latitude"], item["longitude"]] for item in located]
        map_object.fit_bounds(bounds, padding=(30, 30), max_zoom=13)
    return map_object


def export_frame(frame: pd.DataFrame, stations: list[dict[str, Any]], variables: list[dict[str, str]]) -> pd.DataFrame:
    output = frame.copy()
    station_lookup = {item["estacao"]: item["nome"] for item in stations}
    variable_lookup = {item["name"]: item["label"] for item in variables}
    if "estacao" in output.columns:
        output["estacao_nome"] = output["estacao"].map(station_lookup).fillna(output["estacao"])
    if "variavel" in output.columns:
        output["variavel_nome"] = output["variavel"].map(variable_lookup).fillna(output["variavel"])
    rename = {
        "timestamp": "data_hora",
        "valor": "valor_ou_media",
        "media": "media",
        "minimo": "minimo",
        "maximo": "maximo",
        "soma": "soma",
        "quantidade": "quantidade_registros",
        "unidade": "unidade",
        "fonte": "fonte",
        "tipo_dado": "tipo_dado",
        "estacao": "codigo_estacao",
        "variavel": "codigo_variavel",
        "estacao_nome": "estacao_nome",
        "variavel_nome": "variavel_nome",
    }
    return output.rename(columns=rename)


# --- Barra lateral institucional ---
with st.sidebar:
    st.markdown("### 🌦️ DEMEI")
    st.caption("Observatório do tempo · Ijuí / RS")
    st.write("Acompanhamento público das condições meteorológicas locais.")
    st.divider()
    configured_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", ""))
    admin_password_required = get_admin_password()
    with st.expander("Configurações da equipe", expanded=False):
        st.caption("Área restrita à equipe técnica que mantém o painel.")
        with st.form("api_connection_form", clear_on_submit=False):
            entered_url = st.text_input(
                "Endereço da fonte de dados",
                value=configured_url,
                placeholder="http://host.docker.internal:8000",
                help="Informe o endereço principal da fonte, sem acrescentar /docs.",
            )
            entered_pass = ""
            if admin_password_required:
                entered_pass = st.text_input("Senha da equipe", type="password")
            connect = st.form_submit_button("Conectar", type="primary", use_container_width=True)
        if connect:
            if admin_password_required and entered_pass != admin_password_required:
                st.error("Senha da equipe incorreta.")
            else:
                try:
                    clean_url = validate_base_url(entered_url)
                    st.session_state["api_base_url"] = clean_url
                    st.session_state.pop("station_select", None)
                    st.session_state.pop("variable_select", None)
                    clear_api_cache()
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

api_base_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", "")).strip()

st.markdown('<p class="hero-kicker">OBSERVATÓRIO DO TEMPO · IJUÍ / RS</p>', unsafe_allow_html=True)
st.title("Consulte as condições do tempo")
st.markdown(
    '<p class="hero-subtitle">Escolha uma estação, uma medida e um período para acompanhar o clima em Ijuí.</p>',
    unsafe_allow_html=True,
)

if not api_base_url:
    st.info("Este painel ainda não está conectado aos dados. Peça à equipe responsável para concluir a configuração.")
    st.stop()

health_error: str | None = None
try:
    cached_json(api_base_url, "/saude")
except WeatherApiError as exc:
    health_error = str(exc)

health_col, update_col, automatic_refresh_col = st.columns([2.2, 1.3, 4.5], vertical_alignment="center")
with health_col:
    if health_error:
        st.markdown('<span class="status-off">Conexão indisponível</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="status-ok">Dados conectados</span>', unsafe_allow_html=True)
with update_col:
    if st.button("Atualizar", key="header_refresh", use_container_width=True):
        clear_api_cache()
        st.rerun()
with automatic_refresh_col:
    automatic_refresh = st.toggle(
        "Atualização automática",
        value=True,
        key="automatic_refresh_toggle",
    )
if automatic_refresh:
    st_autorefresh(interval=300_000, key="dashboard_autorefresh")

stations: list[dict[str, Any]] = []
variables: list[dict[str, str]] = []
coverage = pd.DataFrame()
station_error: str | None = None
variable_error: str | None = None
coverage_error: str | None = None

try:
    stations = normalize_stations(cached_json(api_base_url, "/estacoes", {"apenas_ativas": True}))
except WeatherApiError as exc:
    station_error = str(exc)
try:
    variables = normalize_variables(cached_json(api_base_url, "/variaveis"))
except WeatherApiError as exc:
    variable_error = str(exc)
try:
    coverage = normalize_coverage(cached_json(api_base_url, "/cobertura"))
except WeatherApiError as exc:
    coverage_error = str(exc)

if health_error:
    st.error("Não foi possível atualizar os dados agora. Confira sua conexão ou tente novamente.")
if station_error:
    st.error("Não foi possível carregar a lista de estações.")
if variable_error:
    st.error("Não foi possível carregar a lista de medidas.")
if health_error or station_error or variable_error or coverage_error:
    with st.expander("Detalhes para a equipe de suporte"):
        for label, detail in (
            ("Conexão", health_error),
            ("Estações", station_error),
            ("Medidas", variable_error),
            ("Datas disponíveis", coverage_error),
        ):
            if detail:
                st.write(f"**{label}:** {detail}")

st.divider()
st.header("Escolha o que deseja consultar")
if not stations:
    if not station_error:
        st.info("Não há estações disponíveis no momento. Tente atualizar mais tarde.")
    st.stop()

station_name_counts = pd.Series([item["nome"] for item in stations]).value_counts()
station_labels = {}
for item in stations:
    label = item["nome"]
    if station_name_counts.get(label, 0) > 1 and item.get("fonte"):
        label = f"{label} · {item['fonte']}"
    station_labels[item["estacao"]] = label
station_keys = list(station_labels)
current_station_code = st.session_state.get("station_select")
if current_station_code not in station_keys:
    current_station_code = station_keys[0]
    st.session_state["station_select"] = current_station_code

station_col, variable_col, interval_col = st.columns([1, 1, 1])
with station_col:
    selected_station_code = st.selectbox(
        "Estação",
        options=station_keys,
        format_func=lambda code: station_labels.get(code, code),
        key="station_select",
    )
selected_station = next(item for item in stations if item["estacao"] == selected_station_code)
options = variable_choices(selected_station, variables)
if not options:
    st.info("Ainda não há medidas disponíveis para esta estação.")
    st.stop()
option_names = [item["name"] for item in options]
current_variable = st.session_state.get("variable_select")
if current_variable not in option_names:
    current_variable = option_names[0]
    st.session_state["variable_select"] = current_variable
with variable_col:
    selected_variable = st.selectbox(
        "Medida",
        options=option_names,
        format_func=lambda name: next(
            (
                f"{friendly_variable_label(item)} ({item['unit']})"
                if item["unit"]
                else friendly_variable_label(item)
            )
            for item in options
            if item["name"] == name
        ),
        key="variable_select",
    )
selected_variable_info = next(item for item in options if item["name"] == selected_variable)
selected_variable_label = friendly_variable_label(selected_variable_info)
selected_variable_icon = friendly_variable_icon(selected_variable)

interval_names = {"hora": "Por hora", "dia": "Por dia", "mes": "Por mês"}
if "interval_select" not in st.session_state:
    st.session_state["interval_select"] = "dia"
with interval_col:
    selected_interval = st.selectbox(
        "Ver dados por",
        options=list(interval_names),
        format_func=lambda value: interval_names[value],
        key="interval_select",
    )

if "period_preset" not in st.session_state:
    st.session_state["period_preset"] = "Últimos 7 dias"
st.radio(
    "Período rápido",
    options=["Últimas 24h", "Últimos 7 dias", "Últimos 30 dias", "Personalizado"],
    horizontal=True,
    key="period_preset",
    on_change=apply_period_preset,
)

default_end = date.today()
default_start = default_end - timedelta(days=7)
if "start_date" not in st.session_state:
    st.session_state["start_date"] = default_start
if "end_date" not in st.session_state:
    st.session_state["end_date"] = default_end

start_date_col, end_date_col, period_help = st.columns([1, 1, 1.2], vertical_alignment="bottom")
with start_date_col:
    start_date = st.date_input(
        "Data inicial",
        max_value=default_end,
        format="DD/MM/YYYY",
        key="start_date",
        on_change=mark_custom_preset,
    )
with end_date_col:
    end_date = st.date_input(
        "Data final",
        max_value=default_end,
        format="DD/MM/YYYY",
        key="end_date",
        on_change=mark_custom_preset,
    )
with period_help:
    st.caption("Os horários seguem o fuso local de Ijuí (UTC-3).")

if start_date > end_date:
    st.error("A data final precisa ser igual ou posterior à data inicial.")
    st.stop()

series_error: str | None = None
try:
    with st.spinner("Buscando as medições…"):
        series, strategy, raw_total = cached_series(
            api_base_url,
            selected_station_code,
            selected_variable,
            start_date,
            end_date,
            selected_interval,
        )
except WeatherApiError as exc:
    series = pd.DataFrame()
    strategy = ""
    raw_total = None
    series_error = str(exc)
    st.error("Não foi possível carregar as medições. Tente atualizar ou escolha outro período.")

latest: dict[str, Any] | None = None
latest_error: str | None = None
try:
    latest = cached_latest(api_base_url, selected_station_code, selected_variable)
except WeatherApiError as exc:
    latest_error = str(exc)

unit = (
    str(latest.get("unidade") or selected_variable_info["unit"] or "")
    if latest
    else str(selected_variable_info["unit"] or "")
)
if series_error or latest_error:
    with st.expander("Detalhes para a equipe de suporte"):
        if series_error:
            st.write(f"**Histórico:** {series_error}")
        if latest_error:
            st.write(f"**Medida mais recente:** {latest_error}")

st.divider()
left_chart, right_latest = st.columns([1.75, 1], gap="large")

with left_chart:
    st.header(f"{selected_variable_icon} Histórico da medida")
    st.caption(
        f"{station_labels[selected_station_code]} · {selected_variable_label} · "
        f"{interval_names[selected_interval].lower()} "
        f"({start_date.strftime('%d/%m/%Y')} a {end_date.strftime('%d/%m/%Y')})"
    )

    if series.empty:
        st.info("Não encontramos medições para estas opções e datas.")
        bound_start, bound_end = coverage_date_bounds(coverage, selected_station_code, selected_variable)
        if bound_end is not None:
            suggested_start = max(bound_start or (bound_end - timedelta(days=7)), bound_end - timedelta(days=7))
            st.button(
                f"Ir para últimas medições disponíveis ({suggested_start.strftime('%d/%m/%Y')} a {bound_end.strftime('%d/%m/%Y')})",
                key="jump_latest_coverage",
                on_click=jump_to_available_period,
                args=(suggested_start, bound_end),
            )
    else:
        is_rain = selected_variable.casefold() == "precipitacao"
        kpi_1, kpi_2, kpi_3 = st.columns(3)
        if is_rain:
            sum_col = "soma" if "soma" in series.columns and series["soma"].notna().any() else (
                "media" if "media" in series.columns and series["media"].notna().any() else "valor"
            )
            vals = series[sum_col].dropna() if sum_col in series.columns else pd.Series(dtype=float)
            with kpi_1:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Total no período</div>'
                    f'<div class="kpi-value">{display_number(vals.sum() if not vals.empty else None, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
            with kpi_2:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Média ({interval_names[selected_interval].lower()})</div>'
                    f'<div class="kpi-value">{display_number(vals.mean() if not vals.empty else None, 2)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
            with kpi_3:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Maior volume</div>'
                    f'<div class="kpi-value">{display_number(vals.max() if not vals.empty else None, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
        else:
            min_col = "minimo" if "minimo" in series.columns and series["minimo"].notna().any() else (
                "media" if "media" in series.columns and series["media"].notna().any() else "valor"
            )
            mean_col = "media" if "media" in series.columns and series["media"].notna().any() else "valor"
            max_col = "maximo" if "maximo" in series.columns and series["maximo"].notna().any() else (
                "media" if "media" in series.columns and series["media"].notna().any() else "valor"
            )
            min_val = series[min_col].dropna().min() if min_col in series.columns and not series[min_col].dropna().empty else None
            mean_val = series[mean_col].dropna().mean() if mean_col in series.columns and not series[mean_col].dropna().empty else None
            max_val = series[max_col].dropna().max() if max_col in series.columns and not series[max_col].dropna().empty else None
            with kpi_1:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Mínima no período</div>'
                    f'<div class="kpi-value">{display_number(min_val, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
            with kpi_2:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Média no período</div>'
                    f'<div class="kpi-value">{display_number(mean_val, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )
            with kpi_3:
                st.markdown(
                    f'<div class="kpi-card"><div class="kpi-label">Máxima no período</div>'
                    f'<div class="kpi-value">{display_number(max_val, 1)} {html.escape(unit)}</div></div>',
                    unsafe_allow_html=True,
                )

        tab_chart, tab_table = st.tabs(["📈 Gráfico", "📋 Tabela e Exportação (.CSV)"])

        with tab_chart:
            with st.container(border=True):
                st.plotly_chart(
                    make_series_chart(
                        series,
                        f"{selected_variable_label} · {interval_names[selected_interval].lower()}",
                        unit,
                        selected_variable,
                    ),
                    use_container_width=True,
                    theme=None,
                    key="weather_series_chart",
                    config={"displayModeBar": False},
                )
            if raw_total is not None and raw_total > 5_000:
                st.caption("Para este período, os valores são apresentados de forma resumida.")

        with tab_table:
            if strategy.startswith("Medições pontuais"):
                preferred_columns = ("timestamp", "valor")
            else:
                preferred_columns = ("timestamp", "media", "minimo", "maximo")
            selectable_columns = available_series_columns(series.columns)
            default_columns = [column for column in preferred_columns if column in selectable_columns]
            column_labels = {
                "timestamp": "Data e hora",
                "valor": "Medida",
                "media": "Média",
                "minimo": "Mínimo",
                "maximo": "Máximo",
                "soma": "Total",
                "quantidade": "Quantidade de medições",
                "unidade": "Unidade",
                "fonte": "Origem dos dados",
                "tipo_dado": "Como o dado foi obtido",
            }
            selected_columns = st.multiselect(
                "Informações exibidas na tabela e no arquivo",
                options=selectable_columns,
                default=default_columns,
                format_func=lambda column: column_labels.get(column, column),
                key="series_table_columns",
                help="Escolha quais colunas deseja visualizar e incluir no download.",
            )
            if not selected_columns:
                selected_columns = default_columns or selectable_columns[:2]

            selected_rows = series[selected_columns].copy()
            selected_rows["estacao"] = selected_station_code
            selected_rows["variavel"] = selected_variable
            table = export_frame(selected_rows, stations, variables)
            if "data_hora" in table:
                table["data_hora"] = pd.to_datetime(table["data_hora"], errors="coerce").dt.strftime("%d/%m/%Y %H:%M")
            table.rename(
                columns={
                    "data_hora": "Data e hora",
                    "valor_ou_media": "Valor",
                    "media": "Média",
                    "minimo": "Mínimo",
                    "maximo": "Máximo",
                    "soma": "Soma",
                    "quantidade_registros": "Quantidade de registros",
                    "unidade": "Unidade",
                    "fonte": "Origem dos dados",
                    "tipo_dado": "Como o dado foi obtido",
                    "codigo_estacao": "Identificador da estação",
                    "estacao_nome": "Estação",
                    "codigo_variavel": "Identificador da medida",
                    "variavel_nome": "Variável",
                },
                inplace=True,
            )

            visible_table = table.drop(
                columns=["Identificador da estação", "Identificador da medida"],
                errors="ignore",
            ).head(150).copy()
            if "Variável" in visible_table:
                visible_table["Variável"] = selected_variable_label
            for column in ("Valor", "Média", "Mínimo", "Máximo", "Soma"):
                if column in visible_table:
                    visible_table[column] = visible_table[column].map(
                        lambda value: display_number(value, 2) if pd.notna(value) else "—"
                    )
            if "Quantidade de registros" in visible_table:
                visible_table["Quantidade de registros"] = visible_table["Quantidade de registros"].map(
                    lambda value: display_number(value, 0) if pd.notna(value) else "—"
                )
            st.dataframe(visible_table, use_container_width=True, hide_index=True)
            if len(table) > len(visible_table):
                st.caption(
                    f"Exibindo os primeiros {len(visible_table)} registros. "
                    "Use o botão abaixo para baixar a série completa."
                )

            csv_name = (
                f"serie_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}_"
                f"{start_date}_{end_date}.csv"
            )
            st.download_button(
                f"Baixar tabela completa (.CSV · {len(table):,} registros)".replace(",", "."),
                data=csv_bytes(table),
                file_name=csv_name,
                mime="text/csv",
                key="download_series_csv",
                use_container_width=True,
            )

with right_latest:
    with st.container(border=True):
        st.header(f"{selected_variable_icon} Medida mais recente")
        if latest_error:
            st.error("Não foi possível consultar a medida mais recente.")
        elif latest is None:
            st.info("Ainda não há uma medida disponível para esta estação e escolha.")
        else:
            latest_value = latest.get("valor")
            metric_unit = latest.get("unidade") or unit
            subtitle_text = f"{selected_variable_label} · {metric_unit}".strip(" ·")
            st.markdown(f'<p class="latest-sub">{html.escape(subtitle_text)}</p>', unsafe_allow_html=True)

            if latest_value is None:
                st.markdown('<div class="latest-big">Sem valor</div>', unsafe_allow_html=True)
            else:
                formatted_latest = display_number(latest_value, 2)
                if selected_variable.casefold() == "direcao_vento":
                    cardinal = wind_direction_cardinal(latest_value)
                    if cardinal:
                        formatted_latest = f"{formatted_latest} ({cardinal})"
                st.markdown(f'<div class="latest-big">{html.escape(formatted_latest)}</div>', unsafe_allow_html=True)

                if (
                    not series.empty
                    and selected_variable.casefold() not in {"precipitacao", "direcao_vento"}
                ):
                    ref_col = "media" if "media" in series.columns and series["media"].notna().any() else "valor"
                    if ref_col in series.columns and not series[ref_col].dropna().empty:
                        period_mean = float(series[ref_col].dropna().mean())
                        diff = float(latest_value) - period_mean
                        if abs(diff) >= 0.05:
                            direction_word = "acima" if diff > 0 else "abaixo"
                            arrow = "▲" if diff > 0 else "▼"
                            st.markdown(
                                f'<span class="trend-pill">{arrow} {display_number(abs(diff), 1)} {html.escape(metric_unit)} '
                                f'{direction_word} da média do período</span>',
                                unsafe_allow_html=True,
                            )

            st.markdown(
                f'<p class="latest-meta"><b>Estação:</b> {html.escape(str(selected_station["nome"]))}<br>'
                f'<b>Registrada em:</b> {html.escape(display_date(latest.get("timestamp")))}</p>',
                unsafe_allow_html=True,
            )
            freshness, is_fresh = measurement_freshness(latest.get("timestamp"))
            if is_fresh is True:
                st.success(freshness)
            elif is_fresh is False:
                st.warning(f"{freshness}. Confira a data antes de usar este valor.")
            else:
                st.info(freshness)
            with st.expander("Detalhes desta medida"):
                st.write(f"**Origem dos dados:** {latest.get('fonte') or 'Não informada'}")
                st.write(f"**Como foi obtida:** {friendly_measure_type(latest.get('tipo_dado'))}")
                latest_frame = pd.DataFrame([latest])
                st.download_button(
                    "Baixar medida (.CSV)",
                    data=csv_bytes(latest_frame),
                    file_name=f"medida_mais_recente_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}.csv",
                    mime="text/csv",
                    key="download_latest_csv",
                    use_container_width=True,
                )

st.divider()
st.header("Estações meteorológicas")
st.caption("A estação selecionada no painel aparece destacada em laranja no mapa abaixo.")
station_map = make_station_map(stations, selected_station_code)
if station_map is None:
    st.info("Ainda não há localização disponível para mostrar no mapa.")
else:
    st_folium(
        station_map,
        height=340,
        use_container_width=True,
        returned_objects=[],
        key="station_map",
    )
    with st.expander("Ver coordenadas e baixar localizações"):
        raw_coordinates = [
            {
                "Estação": item["nome"],
                "Latitude": item["latitude"],
                "Longitude": item["longitude"],
                "Altitude (m)": item["altitude"],
            }
            for item in stations
        ]
        display_coordinates = [
            {
                "Estação": item["nome"],
                "Latitude": f"{item['latitude']:.4f}".replace(".", ",") if item.get("latitude") is not None else "—",
                "Longitude": f"{item['longitude']:.4f}".replace(".", ",") if item.get("longitude") is not None else "—",
                "Altitude (m)": display_number(item["altitude"], 0),
            }
            for item in stations
        ]
        st.dataframe(pd.DataFrame(display_coordinates), use_container_width=True, hide_index=True)
        st.download_button(
            "Baixar localizações (.CSV)",
            data=csv_bytes(pd.DataFrame(raw_coordinates)),
            file_name="estacoes_meteorologicas_ijui.csv",
            mime="text/csv",
            key="download_stations_csv",
        )

st.divider()
st.header("Medidas e histórico disponíveis")
if coverage_error:
    st.warning("Não foi possível carregar as datas disponíveis neste momento.")
elif coverage.empty:
    st.info("Ainda não há informações sobre as datas disponíveis.")
else:
    station_lookup = {item["estacao"]: item["nome"] for item in stations}
    variable_lookup = {
        item["name"]: friendly_variable_label(item)
        for item in variables
    }
    visible_coverage = coverage.drop(columns=["_original"], errors="ignore").copy()
    visible_coverage["estacao"] = visible_coverage["estacao"].map(station_lookup).fillna(visible_coverage["estacao"])
    visible_coverage["variavel"] = visible_coverage["variavel"].map(variable_lookup).fillna(visible_coverage["variavel"])
    visible_coverage.rename(
        columns={
            "estacao": "Estação",
            "variavel": "Medida",
            "inicio": "Primeira data",
            "fim": "Data mais recente",
            "registros": "Número de medições",
        },
        inplace=True,
    )
    base_columns = [
        column
        for column in ("Estação", "Medida", "Primeira data", "Data mais recente", "Número de medições")
        if column in visible_coverage
    ]
    extra_api_columns = [column for column in visible_coverage.columns if str(column).startswith("API: ")]
    visible_coverage = visible_coverage[base_columns + extra_api_columns]

    for column in ("Primeira data", "Data mais recente"):
        if column in visible_coverage:
            parsed = pd.to_datetime(visible_coverage[column], errors="coerce")
            fallback = (
                visible_coverage[column]
                .fillna("—")
                .astype(str)
                .str.strip()
                .replace({"": "—", "None": "—", "nan": "—", "NaT": "—"})
            )
            visible_coverage[column] = parsed.dt.strftime("%d/%m/%Y").fillna(fallback)
    st.dataframe(visible_coverage, use_container_width=True, hide_index=True)
    st.download_button(
        "Baixar histórico (.CSV)",
        data=csv_bytes(visible_coverage),
        file_name="historico_dados_meteorologicos.csv",
        mime="text/csv",
        key="download_coverage_csv",
    )

with st.expander("O que cada medida significa"):
    if variables:
        variable_frame = pd.DataFrame(
            [
                {
                    "Medida": friendly_variable_label(item),
                    "Unidade": item["unit"] or "Não informada",
                    "Significado": friendly_variable_description(item),
                }
                for item in variables
            ]
        ).drop_duplicates(subset=["Medida"])
        st.dataframe(variable_frame, use_container_width=True, hide_index=True)
    else:
        st.info("A lista de medidas não está disponível no momento.")

st.divider()
st.caption("Dados meteorológicos de Ijuí, Rio Grande do Sul. As informações são mostradas conforme recebidas das fontes de medição.")
