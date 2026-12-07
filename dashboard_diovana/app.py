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
                        name="Faixa
