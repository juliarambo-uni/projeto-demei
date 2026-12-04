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
)

st.set_page_config(
    page_title="DEMEI · Observatório do Tempo",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)
# Streamlit does not expose page language or embedded map labels through its API.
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
      if (!window.__demeiAccessibilityObserver) {
        window.__demeiAccessibilityObserver = new MutationObserver(applyAccessibilityLabels);
        window.__demeiAccessibilityObserver.observe(document.documentElement, {
          childList: true,
          subtree: true,
        });
      }
    })();
    </script>
    """,
    unsafe_allow_javascript=True,
)

st.markdown(
    """
    <style>
      :root { --forest:#31572c; --forest-dark:#244323; --ink:#263226; --muted:#505b4b; --paper:#fffef9; --page:#f4f3eb; --border:#c8cdbf; --focus:#155eef; }
      html, body, [class*="css"] { font-family: Arial, "Segoe UI", sans-serif; font-size:17px; }
      .stApp { background:var(--page); color:var(--ink); }
      [data-testid="stHeader"] { background:rgba(244,243,235,.96); }
      [data-testid="stAppDeployButton"], [data-testid="stMainMenu"] { display:none; }
      [data-testid="stToolbar"] { pointer-events:none; }
      [data-testid="stExpandSidebarButton"] { color:#244323 !important; opacity:1 !important; pointer-events:auto; }
      [data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] { color:#244323 !important; opacity:1 !important; }
      [data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color:var(--muted) !important; }
      a[href="#stMain"] { color:#244323 !important; background:var(--paper) !important; border:1px solid #68745f; border-radius:4px; padding:.25rem .5rem; }
      [data-testid="stSidebar"] { background:#f8f7f0; border-right:1px solid var(--border); }
      [data-testid="stSidebar"] .block-container { padding-top:1.3rem; }
      .block-container { max-width:1500px; padding-top:1.6rem; padding-bottom:2.5rem; }
      h1,h2,h3 { color:#223322; letter-spacing:-.02em; }
      h1 { color:#1d321d !important; font-size:2.75rem !important; font-weight:750 !important; line-height:1.12 !important; letter-spacing:-.025em !important; }
      h1 em { color:var(--forest); }
      h2 { font-size:1.55rem !important; font-weight:700 !important; }
      h3 { font-size:1.3rem !important; font-weight:700 !important; }
      p, label, [data-testid="stMarkdownContainer"] { color:var(--ink); }
      [data-testid="stCaptionContainer"] { color:var(--muted); font-size:.98rem; line-height:1.5; }
      [data-testid="stWidgetLabel"] p { color:var(--ink); font-size:1rem; font-weight:600; }
      [data-testid="stVerticalBlockBorderWrapper"] > div { background:var(--paper); border:1px solid var(--border); border-radius:16px; padding:1rem 1.1rem; }
      [data-testid="stForm"] { border:0; padding:0; }
      .hero-kicker { color:var(--muted); font-size:.9rem; font-weight:700; letter-spacing:.08em; margin:0 0 .45rem; }
      .hero-subtitle { color:#414c3d; font-size:1.15rem; line-height:1.55; margin-top:.6rem; }
      .micro-label { color:var(--muted); font-size:.9rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; }
      .latest-number { color:#244323; font-size:3rem; line-height:1.1; font-weight:650; letter-spacing:-.03em; }
      .latest-unit { color:var(--muted); font-size:1.1rem; margin-left:.5rem; }
      .status-ok { color:#244323; background:#edf3e7; border:1px solid #aebfa3; border-radius:999px; padding:.4rem .75rem; font-size:.95rem; font-weight:700; }
      .status-off { color:#663c18; background:#fff4df; border:1px solid #d6b77d; border-radius:999px; padding:.4rem .75rem; font-size:.95rem; font-weight:700; }
      div.stButton > button:not([kind="primary"]), div.stFormSubmitButton > button:not([kind="primary"]), .stDownloadButton button { background:var(--paper) !important; border:1px solid #68745f !important; color:#244323 !important; min-height:2.7rem; font-size:1rem; }
      div.stButton > button:not([kind="primary"]):hover, div.stFormSubmitButton > button:not([kind="primary"]):hover, .stDownloadButton button:hover { background:#edf3e7 !important; border-color:#244323 !important; color:#173317 !important; }
      div.stButton > button p, div.stFormSubmitButton > button p, .stDownloadButton button p { color:inherit !important; }
      div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] { background:#244323 !important; border-color:#244323 !important; color:#fff !important; min-height:2.8rem; font-size:1rem; }
      div.stButton > button[kind="primary"] p, div.stFormSubmitButton > button[kind="primary"] p { color:#fff !important; }
      div.stButton > button[kind="primary"]:hover, div.stFormSubmitButton > button[kind="primary"]:hover { background:#173317 !important; border-color:#173317 !important; color:#fff !important; }
      [data-testid="stAlertContainer"] { background:var(--paper) !important; border:1px solid var(--border) !important; border-radius:12px !important; color:var(--ink) !important; }
      [data-testid="stAlertContainer"] [data-testid^="stAlertContent"] { background:transparent !important; color:inherit !important; }
      [data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] svg { color:inherit !important; fill:currentColor !important; }
      [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { background:#edf3e7 !important; border-color:#aebfa3 !important; color:#244323 !important; }
      [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { background:#fff4df !important; border-color:#d6b77d !important; color:#663c18 !important; }
      [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { background:#fff0ef !important; border-color:#d7a09c !important; color:#652b2b !important; }
      [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background:#edf4fa !important; border-color:#adc4d2 !important; color:#243b4a !important; }
      button:focus-visible, a:focus-visible, input:focus-visible, [role="combobox"]:focus-visible, [tabindex="0"]:focus-visible { outline:3px solid var(--focus) !important; outline-offset:2px !important; }
      hr { border-color:var(--border); }
      footer { visibility:hidden; }
      @media (max-width: 700px) { h1 { font-size:2.15rem !important; } h2 { font-size:1.4rem !important; } .block-container { padding-left:1rem; padding-right:1rem; } }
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


def reset_variable() -> None:
    st.session_state.pop("variable_select", None)


def clear_api_cache() -> None:
    st.cache_data.clear()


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


def make_series_chart(frame: pd.DataFrame, title: str, unit: str) -> go.Figure:
    frame = normalize_plot_frame(frame)
    figure = go.Figure()
    if frame.empty:
        return figure

    if {"minimo", "maximo"}.issubset(frame.columns):
        if frame["minimo"].notna().any() and frame["maximo"].notna().any():
            figure.add_trace(
                go.Scatter(
                    x=frame["timestamp"],
                    y=frame["maximo"],
                    mode="lines",
                    line={"width": 0},
                    hoverinfo="skip",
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
                    fillcolor="rgba(212,163,115,.20)",
                    hovertemplate="Mínimo / máximo<extra></extra>",
                    showlegend=False,
                    name="Faixa min.–máx.",
                )
            )

    has_aggregate_mean = "media" in frame.columns and frame["media"].notna().any()
    value_name = "media" if has_aggregate_mean else "valor"
    if value_name in frame.columns:
        figure.add_trace(
            go.Scatter(
                x=frame["timestamp"],
                y=frame[value_name],
                mode="lines+markers" if len(frame) < 40 else "lines",
                name="Média" if value_name == "media" else "Valor",
                line={"color": "#31572c", "width": 2.6, "shape": "spline"},
                marker={"color": "#31572c", "size": 5},
                hovertemplate=(
                    "%{x|%d/%m/%Y %H:%M}<br>"
                    + ("Valor" if value_name == "valor" else "Média")
                    + ": %{y:.2f} "
                    + html.escape(unit)
                    + "<extra></extra>"
                ),
            )
        )
    figure.update_layout(
        title={"text": title, "font": {"size": 17, "color": "#34412f"}},
        height=360,
        margin={"l": 12, "r": 18, "t": 55, "b": 25},
        paper_bgcolor="#fffef9",
        plot_bgcolor="#fffef9",
        font={"family": "Arial, sans-serif", "color": "#46513f", "size": 14},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.12, "x": 1, "xanchor": "right"},
        xaxis={"title": None, "showgrid": False, "zeroline": False, "tickfont": {"size": 14}},
        yaxis={"title": f"Valor ({unit})" if unit else "Valor", "gridcolor": "#dfe3d8", "zeroline": False, "tickfont": {"size": 14}},
    )
    figure.update_xaxes(**month_axis_settings(frame["timestamp"]))
    return figure


def make_station_map(stations: list[dict[str, Any]]) -> folium.Map | None:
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
        zoom_start=10 if len(located) > 1 else 12,
        tiles="OpenStreetMap",
        control_scale=True,
        prefer_canvas=True,
    )
    for station in located:
        name = html.escape(str(station.get("nome", station["estacao"])))
        source = html.escape(str(station.get("fonte") or "Não informada"))
        altitude = station.get("altitude")
        altitude_text = f"<br>Altitude: {display_number(altitude, 0)} m" if altitude is not None else ""
        popup = folium.Popup(
            f"<strong>{name}</strong><br>Origem dos dados: {source}{altitude_text}",
            max_width=280,
        )
        folium.CircleMarker(
            location=[station["latitude"], station["longitude"]],
            radius=8,
            color="#fffef9",
            weight=2,
            fill=True,
            fill_color="#31572c",
            fill_opacity=0.95,
            tooltip=name,
            popup=popup,
        ).add_to(map_object)
    if len(located) > 1:
        bounds = [[item["latitude"], item["longitude"]] for item in located]
        map_object.fit_bounds(bounds, padding=(24, 24), max_zoom=13)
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
    output = output.rename(columns=rename)
    return output


with st.sidebar:
    st.markdown("**🌦️ DEMEI**")
    st.caption("Observatório do tempo · Ijuí / RS")
    configured_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", ""))
    with st.expander("Configurações da equipe", expanded=False):
        st.caption("Esta área é destinada à equipe que mantém o painel.")
        with st.form("api_connection_form", clear_on_submit=False):
            entered_url = st.text_input(
                "Endereço da fonte de dados",
                value=configured_url,
                placeholder="http://host.docker.internal:8000",
                help="Informe o endereço principal da fonte, sem acrescentar /docs.",
            )
            connect = st.form_submit_button("Conectar", type="primary", use_container_width=True)
        if connect:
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
st.markdown('<p class="hero-subtitle">Escolha uma estação, uma medida e um período para acompanhar o clima.</p>', unsafe_allow_html=True)

if not api_base_url:
    st.info("Este painel ainda não está conectado aos dados. Peça à equipe responsável para concluir a configuração.")
    st.stop()

health_error: str | None = None
try:
    cached_json(api_base_url, "/saude")
except WeatherApiError as exc:
    health_error = str(exc)

health_col, update_col, automatic_refresh_col = st.columns([5, 1, 2])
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
    st.caption("Atualização automática a cada 5 minutos.")
else:
    st.caption("Atualização automática pausada. Use Atualizar para buscar novamente.")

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

station_col, variable_col, interval_col = st.columns([1.2, 1.35, 1])
with station_col:
    selected_station_code = st.selectbox(
        "Estação",
        options=station_keys,
        format_func=lambda code: station_labels.get(code, code),
        key="station_select",
        on_change=reset_variable,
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
interval_names = {"hora": "Por hora", "dia": "Por dia", "mes": "Por mês"}
with interval_col:
    selected_interval = st.selectbox(
        "Ver dados por",
        options=list(interval_names),
        format_func=lambda value: interval_names[value],
        index=1,
        key="interval_select",
    )

default_end = date.today()
default_start = default_end - timedelta(days=7)
start_date_col, end_date_col, period_help = st.columns([1, 1, 1])
with start_date_col:
    start_date = st.date_input(
        "Data inicial",
        value=default_start,
        max_value=default_end,
        format="DD/MM/YYYY",
        key="start_date",
    )
with end_date_col:
    end_date = st.date_input(
        "Data final",
        value=default_end,
        max_value=default_end,
        format="DD/MM/YYYY",
        key="end_date",
    )
with period_help:
    st.caption("Os horários seguem o fuso local de Ijuí.")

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

unit = str(latest.get("unidade") or selected_variable_info["unit"] or "") if latest else str(selected_variable_info["unit"] or "")
if series_error or latest_error:
    with st.expander("Detalhes para a equipe de suporte"):
        if series_error:
            st.write(f"**Histórico:** {series_error}")
        if latest_error:
            st.write(f"**Medida mais recente:** {latest_error}")

left_chart, right_latest = st.columns([1.7, 1], gap="large")
with left_chart:
    st.header("Histórico da medida")
    st.caption(
        f"{station_labels[selected_station_code]} · {selected_variable_label} · "
        f"{interval_names[selected_interval].lower()}"
    )
    if series.empty:
        st.info("Não encontramos medições para estas opções e datas. Experimente outro período.")
    else:
        st.plotly_chart(
            make_series_chart(series, f"{selected_variable_label} · {interval_names[selected_interval].lower()}", unit),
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
        with st.expander("Personalizar tabela e baixar dados"):
            selected_columns = st.multiselect(
                "Informações da tabela",
                options=selectable_columns,
                default=default_columns,
                format_func=lambda column: column_labels.get(column, column),
                key="series_table_columns",
                help="Escolha quais informações deseja exibir e incluir no arquivo baixado.",
            )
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
        with st.expander("Baixar esta tabela"):
            csv_name = f"serie_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}_{start_date}_{end_date}.csv"
            st.download_button(
                "Baixar tabela (.CSV)",
                data=csv_bytes(table),
                file_name=csv_name,
                mime="text/csv",
                key="download_series_csv",
                use_container_width=True,
            )
        with st.expander(f"Ver medições em tabela · {len(table):,} medições".replace(",", ".")):
            visible_table = table.drop(
                columns=["Identificador da estação", "Identificador da medida"],
                errors="ignore",
            ).head(100).copy()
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
            st.table(visible_table)
            st.caption("Valores arredondados para leitura; o arquivo CSV mantém a precisão recebida.")
            if len(table) > len(visible_table):
                st.caption(
                    f"Exibindo as primeiras {len(visible_table)} medições. "
                    "Baixe o arquivo CSV para consultar a série completa."
                )
        if raw_total is not None and raw_total > 5_000:
            st.caption("Para este período, os valores são apresentados de forma resumida.")
with right_latest:
    st.header("Medida mais recente")
    if latest_error:
        st.error("Não foi possível consultar a medida mais recente.")
    elif latest is None:
        st.info("Ainda não há uma medida disponível para esta estação e escolha.")
    else:
        latest_value = latest.get("valor")
        if latest_value is None:
            st.metric(selected_variable_label, "Sem valor")
        else:
            st.metric(
                f"{selected_variable_label} · {latest.get('unidade') or unit}".strip(" ·"),
                display_number(latest_value, 2),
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
st.caption("As estações estão marcadas no mapa; os nomes também são apresentados em texto.")
st.write("Estações no mapa: " + "; ".join(str(item["nome"]) for item in stations))
station_map = make_station_map(stations)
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
        coordinates = [
            {
                "Estação": item["nome"],
                "Latitude": item["latitude"],
                "Longitude": item["longitude"],
                "Altitude (m)": item["altitude"],
            }
            for item in stations
        ]
        st.table(pd.DataFrame(coordinates))
        st.download_button(
            "Baixar localizações (.CSV)",
            data=csv_bytes(pd.DataFrame(coordinates)),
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
                {"Medida": friendly_variable_label(item), "Unidade": item["unit"] or "Não informada"}
                for item in variables
            ]
        ).drop_duplicates()
        st.table(variable_frame)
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
        visible_coverage = visible_coverage[
            [
                column
                for column in ("Estação", "Medida", "Primeira data", "Data mais recente", "Número de medições")
                if column in visible_coverage
            ]
        ]
        for column in ("Primeira data", "Data mais recente"):
            if column in visible_coverage:
                parsed = pd.to_datetime(visible_coverage[column], errors="coerce")
                visible_coverage[column] = parsed.dt.strftime("%d/%m/%Y").fillna(visible_coverage[column].astype(str))
        st.table(visible_coverage)
        st.download_button(
            "Baixar histórico (.CSV)",
            data=csv_bytes(visible_coverage),
            file_name="historico_dados_meteorologicos.csv",
            mime="text/csv",
            key="download_coverage_csv",
        )

st.divider()
st.caption("Dados meteorológicos de Ijuí, Rio Grande do Sul. As informações são mostradas conforme recebidas das fontes de medição.")
