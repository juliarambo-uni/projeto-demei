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
    health_summary,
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
    initial_sidebar_state="expanded",
)
st_autorefresh(interval=300_000, key="dashboard_autorefresh")

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Alegreya+Sans:wght@400;500;600;700;800&display=swap');
      :root { --forest:#31572c; --forest-dark:#244323; --sage:#e8ede1; --clay:#d4a373; --ink:#263226; --muted:#818878; --paper:#fffef9; }
      html, body, [class*="css"] { font-family: 'Alegreya Sans', 'Segoe UI', sans-serif; }
      .stApp { background: #f4f3eb; color:var(--ink); }
      [data-testid="stHeader"] { background:rgba(244,243,235,.9); }
      [data-testid="stSidebar"] { background:#f8f7f0; border-right:1px solid #e4e6da; }
      [data-testid="stSidebar"] .block-container { padding-top:1.3rem; }
      .block-container { max-width:1500px; padding-top:1.35rem; padding-bottom:2rem; }
      h1,h2,h3 { color:#293a2b; letter-spacing:-.02em; }
      h1 { color:#1d321d !important; font-size:3.35rem !important; font-weight:800 !important; line-height:1.02 !important; letter-spacing:-.035em !important; }
      h1 em { color:var(--forest); }
      h2 { font-size:1.35rem !important; font-weight:700 !important; }
      [data-testid="stMetric"] { background:var(--paper); border:1px solid #e5e6db; border-radius:14px; padding:16px 18px; box-shadow:0 3px 15px rgba(52,62,41,.025); }
      [data-testid="stMetricLabel"] p { color:#858b7b; font-size:.82rem; }
      [data-testid="stMetricValue"] { color:#2e3f2d; font-size:1.8rem; }
      [data-testid="stVerticalBlockBorderWrapper"] > div { background:var(--paper); border:1px solid #e5e6db; border-radius:16px; padding:1rem 1.1rem; }
      [data-testid="stForm"] { border:0; padding:0; }
      .hero-kicker { color:#89917e; font-size:.72rem; font-weight:700; letter-spacing:.14em; margin:0 0 .45rem; }
      .hero-subtitle { color:#7b8274; font-size:1.1rem; margin-top:.6rem; }
      .micro-label { color:#929789; font-size:.7rem; font-weight:700; letter-spacing:.11em; text-transform:uppercase; }
      .latest-number { color:#244323; font-size:3.6rem; line-height:1; font-weight:600; letter-spacing:-.05em; }
      .latest-unit { color:#798271; font-size:1.1rem; margin-left:.5rem; }
      .status-ok { color:#31572c; background:#edf3e7; border:1px solid #d7e2ce; border-radius:999px; padding:.35rem .65rem; font-size:.8rem; font-weight:700; }
      .status-off { color:#976446; background:#faf0e5; border:1px solid #eadac8; border-radius:999px; padding:.35rem .65rem; font-size:.8rem; font-weight:700; }
      div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] { background:#31572c; border-color:#31572c; }
      div.stButton > button[kind="primary"]:hover, div.stFormSubmitButton > button[kind="primary"]:hover { background:#244323; border-color:#244323; }
      .stDownloadButton button { border-color:#dce2d5; color:#31572c; }
      [data-testid="stDataFrame"] { border:1px solid #e9eae0; border-radius:10px; overflow:hidden; }
      div[data-testid="stAlert"] { border-radius:12px; }
      hr { border-color:#e4e6da; }
      footer { visibility:hidden; }
      @media (max-width: 700px) { h1 { font-size:2.35rem !important; } .block-container { padding-left:1rem; padding-right:1rem; } }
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


def present_station_name(code: str, stations: list[dict[str, Any]]) -> str:
    for station in stations:
        if station["estacao"] == code:
            return station["nome"]
    return code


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
        title={"text": title, "font": {"size": 14, "color": "#52604c"}},
        height=360,
        margin={"l": 12, "r": 18, "t": 55, "b": 25},
        paper_bgcolor="#fffef9",
        plot_bgcolor="#fffef9",
        font={"family": "Alegreya Sans, sans-serif", "color": "#697261", "size": 12},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.12, "x": 1, "xanchor": "right"},
        xaxis={"title": None, "showgrid": False, "zeroline": False},
        yaxis={"title": unit or "Valor", "gridcolor": "#eceee5", "zeroline": False},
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
        code = html.escape(str(station["estacao"]))
        source = html.escape(str(station.get("fonte") or "Não informada"))
        altitude = station.get("altitude")
        altitude_text = f"<br>Altitude: {display_number(altitude, 0)} m" if altitude is not None else ""
        popup = folium.Popup(
            f"<strong>{name}</strong><br>Código: {code}<br>Fonte: {source}{altitude_text}",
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
            tooltip=f"{name} · {code}",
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
    st.markdown("## 🌦️ DEMEI")
    st.caption("OBSERVATÓRIO DO TEMPO · IJUÍ / RS")
    st.divider()
    st.markdown("### Fonte de dados")
    configured_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", ""))
    with st.form("api_connection_form", clear_on_submit=False):
        entered_url = st.text_input(
            "URL base da API",
            value=configured_url,
            placeholder="http://host.docker.internal:8000",
            help="Use a raiz da API, sem /docs. Exemplo local com Docker: http://host.docker.internal:8000",
        )
        connect = st.form_submit_button("Conectar e carregar dados", type="primary", use_container_width=True)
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
    if st.button("↻ Atualizar dados da API", use_container_width=True):
        clear_api_cache()
        st.rerun()
    st.caption("O container consulta a API pelo servidor Python. Não é necessária configuração de CORS no navegador.")
    st.divider()
    st.markdown("### Sobre este painel")
    st.caption("Dados padronizados de estações meteorológicas. Períodos longos usam a agregação do banco para reduzir tráfego.")

api_base_url = st.session_state.get("api_base_url", os.getenv("WEATHER_API_BASE_URL", "")).strip()

st.markdown('<p class="hero-kicker">OBSERVATÓRIO METEOROLÓGICO · IJUÍ / RS</p>', unsafe_allow_html=True)
st.title("O clima em perspectiva.")
st.markdown('<p class="hero-subtitle">Uma leitura clara das condições e dos registros meteorológicos do nosso território.</p>', unsafe_allow_html=True)
st.caption("Este painel atualiza automaticamente a cada 5 minutos.")

if not api_base_url:
    st.info("Configure a URL base da API na barra lateral para carregar estações, medições, gráficos e mapa. Nenhum dado de demonstração é exibido.")
    st.markdown("**Com Docker:** se a API estiver rodando no mesmo computador, use `http://host.docker.internal:8000` como endereço base. Veja as instruções em `README.md`.")
    st.stop()

health_payload: Any = None
health_error: str | None = None
try:
    health_payload = cached_json(api_base_url, "/saude")
except WeatherApiError as exc:
    health_error = str(exc)

health_col, update_col = st.columns([5, 1])
with health_col:
    if health_error:
        st.markdown(f'<span class="status-off">● API indisponível</span> &nbsp; {html.escape(health_error)}', unsafe_allow_html=True)
    else:
        st.markdown(f'<span class="status-ok">● API online</span> &nbsp; {html.escape(health_summary(health_payload))}', unsafe_allow_html=True)
with update_col:
    if st.button("Atualizar", key="header_refresh", use_container_width=True):
        clear_api_cache()
        st.rerun()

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

known_counts = coverage["registros"].dropna() if not coverage.empty and "registros" in coverage else pd.Series(dtype=float)
record_count = int(known_counts.sum()) if not known_counts.empty else None
kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("Estações ativas", f"{len(stations):02d}" if not station_error else "—")
kpi2.metric("Variáveis no catálogo", f"{len(variables):02d}" if not variable_error else "—")
kpi3.metric("Registros cobertos", f"{record_count:,}".replace(",", ".") if record_count is not None else "—")
kpi4.metric("Estado da API", "Online" if not health_error else "Indisponível")

if health_error:
    st.error("A API não respondeu em `/saude`. As demais áreas ainda tentam carregar separadamente. Confira a URL e a conectividade do container.")
if station_error:
    st.error(f"Falha ao carregar as estações: {station_error}")
if variable_error:
    st.error(f"Falha ao carregar as variáveis: {variable_error}")
if coverage_error:
    st.warning(f"Falha ao carregar a cobertura: {coverage_error}")

st.divider()
st.subheader("Explorar medições")
if not stations:
    if not station_error:
        st.info("A API não retornou estações ativas. Confirme a fonte de dados ou tente atualizar.")
    st.stop()

station_labels = {
    f"{item['nome']} · {item['estacao']}": item["estacao"] for item in stations
}
label_to_station = {value: key for key, value in station_labels.items()}
station_keys = list(station_labels.values())
current_station_code = st.session_state.get("station_select")
if current_station_code not in station_keys:
    current_station_code = station_keys[0]
    st.session_state["station_select"] = current_station_code

station_col, variable_col, interval_col = st.columns([1.4, 1.25, 1])
with station_col:
    selected_station_code = st.selectbox(
        "Estação",
        options=station_keys,
        format_func=lambda code: label_to_station.get(code, code),
        key="station_select",
        on_change=reset_variable,
    )
selected_station = next(item for item in stations if item["estacao"] == selected_station_code)
options = variable_choices(selected_station, variables)
if not options:
    st.warning("A API não informou variáveis para esta estação.")
    st.stop()
option_names = [item["name"] for item in options]
current_variable = st.session_state.get("variable_select")
if current_variable not in option_names:
    current_variable = option_names[0]
    st.session_state["variable_select"] = current_variable
with variable_col:
    selected_variable = st.selectbox(
        "Variável meteorológica",
        options=option_names,
        format_func=lambda name: next(
            (f"{item['label']} ({item['unit']})" if item["unit"] else item["label"])
            for item in options
            if item["name"] == name
        ),
        key="variable_select",
    )
selected_variable_info = next(item for item in options if item["name"] == selected_variable)
interval_names = {"hora": "Por hora", "dia": "Por dia", "mes": "Por mês"}
with interval_col:
    selected_interval = st.selectbox(
        "Agregação",
        options=list(interval_names),
        format_func=lambda value: interval_names[value],
        index=1,
        key="interval_select",
    )

period_col, period_help = st.columns([1.4, 1])
with period_col:
    default_end = date.today()
    default_start = default_end - timedelta(days=7)
    selected_period = st.date_input(
        "Período",
        value=(default_start, default_end),
        max_value=default_end,
        format="DD/MM/YYYY",
        key="period_range",
    )
with period_help:
    st.caption("Os horários são enviados à API no fuso UTC−3. Consultas longas usam `/medicoes/agregado`.")

if isinstance(selected_period, tuple) and len(selected_period) == 2:
    start_date, end_date = selected_period
elif isinstance(selected_period, tuple) and len(selected_period) == 1:
    start_date, end_date = selected_period[0], selected_period[0]
else:
    start_date = end_date = selected_period

if start_date > end_date:
    st.error("A data inicial deve ser anterior ou igual à data final.")
    st.stop()

try:
    with st.spinner("Consultando as medições para este período…"):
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
    st.error(f"Não foi possível carregar a série temporal: {exc}")

latest: dict[str, Any] | None = None
latest_error: str | None = None
try:
    latest = cached_latest(api_base_url, selected_station_code, selected_variable)
except WeatherApiError as exc:
    latest_error = str(exc)

unit = str(latest.get("unidade") or selected_variable_info["unit"] or "") if latest else str(selected_variable_info["unit"] or "")
left_chart, right_latest = st.columns([1.7, 1], gap="large")
with left_chart:
    st.subheader("Série temporal")
    st.caption(f"{selected_station['nome']} · {selected_variable_info['label']} · {interval_names[selected_interval]} · {strategy or 'API DEMEI'}")
    if series.empty:
        st.info("Não há dados para este filtro no período selecionado.")
    else:
        st.plotly_chart(
            make_series_chart(series, f"{selected_variable_info['label']} · {interval_names[selected_interval].lower()}", unit),
            use_container_width=True,
            theme=None,
            key="weather_series_chart",
        )
        if strategy.startswith("Medições pontuais"):
            preferred_columns = ("timestamp", "valor", "unidade", "fonte", "tipo_dado")
        else:
            preferred_columns = ("timestamp", "media", "minimo", "maximo", "soma", "quantidade", "unidade")
        selectable_columns = available_series_columns(series.columns)
        default_columns = [column for column in preferred_columns if column in selectable_columns]
        column_labels = {
            "timestamp": "Data e hora",
            "valor": "Valor",
            "media": "Média",
            "minimo": "Mínimo",
            "maximo": "Máximo",
            "soma": "Soma",
            "quantidade": "Quantidade de registros",
            "unidade": "Unidade",
            "fonte": "Fonte",
            "tipo_dado": "Tipo de dado",
        }
        selected_columns = st.multiselect(
            "Colunas da tabela de série",
            options=selectable_columns,
            default=default_columns,
            format_func=lambda column: column_labels.get(column, column),
            key="series_table_columns",
            help="Selecione as medidas e informações que deseja ver e incluir no CSV. Os identificadores da estação e da variável permanecem na tabela.",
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
                "fonte": "Fonte",
                "tipo_dado": "Tipo de dado",
                "codigo_estacao": "Código da estação",
                "estacao_nome": "Estação",
                "codigo_variavel": "Código da variável",
                "variavel_nome": "Variável",
            },
            inplace=True,
        )
        table_col, download_col = st.columns([3, 1])
        with table_col:
            st.markdown(f"**Tabela da série** · {len(table):,} linhas".replace(",", "."))
        with download_col:
            csv_name = f"serie_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}_{start_date}_{end_date}.csv"
            st.download_button(
                "Baixar CSV",
                data=csv_bytes(table),
                file_name=csv_name,
                mime="text/csv",
                key="download_series_csv",
                use_container_width=True,
            )
        st.dataframe(table, use_container_width=True, hide_index=True, height=260)
        if raw_total is not None and raw_total > 5_000:
            st.caption("A série bruta excedeu o limite seguro de 5.000 medições; por isso, o gráfico e o CSV usam os dados agregados pela API.")
with right_latest:
    st.subheader("Última leitura")
    st.caption("Consultada em `/medicoes/ultima`")
    if latest_error:
        st.error(latest_error)
    elif latest is None:
        st.info("Nenhuma medição recente disponível para esta combinação.")
    else:
        latest_value = latest.get("valor")
        if latest_value is None:
            st.metric(selected_variable_info["label"], "Sem valor")
        else:
            st.metric(
                f"{selected_variable_info['label']} · {latest.get('unidade') or unit}".strip(" ·"),
                display_number(latest_value, 2),
            )
        st.write(f"**Estação:** {selected_station['nome']}")
        st.write(f"**Data/hora:** {display_date(latest.get('timestamp'))}")
        freshness, is_fresh = measurement_freshness(latest.get("timestamp"))
        if is_fresh is True:
            st.success(freshness)
        elif is_fresh is False:
            st.warning(f"{freshness}. Esta leitura pode estar desatualizada.")
        else:
            st.info(freshness)
        st.write(f"**Origem:** {latest.get('fonte') or '—'}")
        st.write(f"**Tipo de dado:** {latest.get('tipo_dado') or '—'}")
        latest_frame = pd.DataFrame([latest])
        st.download_button(
            "Baixar última leitura (CSV)",
            data=csv_bytes(latest_frame),
            file_name=f"ultima_leitura_{safe_filename(selected_station_code)}_{safe_filename(selected_variable)}.csv",
            mime="text/csv",
            key="download_latest_csv",
            use_container_width=True,
        )

st.divider()
map_col, variables_col = st.columns([1.35, 1], gap="large")
with map_col:
    st.subheader("Estações no território")
    st.caption("Localização conforme latitude e longitude informadas pela API.")
    station_map = make_station_map(stations)
    if station_map is None:
        st.info("Não há coordenadas geográficas disponíveis para mostrar no mapa.")
    else:
        st_folium(
            station_map,
            height=420,
            use_container_width=True,
            returned_objects=[],
            key="station_map",
        )
        location_rows = [
            {
                "Estação": item["nome"],
                "Código": item["estacao"],
                "Latitude": item["latitude"],
                "Longitude": item["longitude"],
                "Altitude (m)": item["altitude"],
                "Fonte": item["fonte"],
            }
            for item in stations
        ]
        location_frame = pd.DataFrame(location_rows)
        st.download_button(
            "Baixar localizações (CSV)",
            data=csv_bytes(location_frame),
            file_name="estacoes_meteorologicas_ijui.csv",
            mime="text/csv",
            key="download_stations_csv",
        )
with variables_col:
    st.subheader("Variáveis disponíveis")
    if variables:
        variable_frame = pd.DataFrame(
            [{"Variável": item["label"], "Código": item["name"], "Unidade": item["unit"] or "—"} for item in variables]
        )
        st.dataframe(variable_frame, use_container_width=True, hide_index=True, height=320)
    else:
        st.info("A API não retornou metadados de variáveis.")

st.divider()
st.subheader("Cobertura dos dados")
st.caption("Períodos e contagem de registros por estação e variável, conforme `/cobertura`.")
if coverage_error:
    st.warning(coverage_error)
elif coverage.empty:
    st.info("A API não retornou combinações de cobertura para mostrar.")
else:
    station_lookup = {item["estacao"]: item["nome"] for item in stations}
    variable_lookup = {item["name"]: item["label"] for item in variables}
    visible_coverage = coverage.drop(columns=["_original"], errors="ignore").copy()
    visible_coverage["estacao"] = visible_coverage["estacao"].map(station_lookup).fillna(visible_coverage["estacao"])
    visible_coverage["variavel"] = visible_coverage["variavel"].map(variable_lookup).fillna(visible_coverage["variavel"])
    visible_coverage.rename(
        columns={"estacao": "Estação", "variavel": "Variável", "inicio": "Início", "fim": "Fim", "registros": "Registros"},
        inplace=True,
    )
    for column in ("Início", "Fim"):
        if column in visible_coverage:
            parsed = pd.to_datetime(visible_coverage[column], errors="coerce")
            visible_coverage[column] = parsed.dt.strftime("%d/%m/%Y").fillna(visible_coverage[column].astype(str))
    st.dataframe(visible_coverage, use_container_width=True, hide_index=True)
    st.download_button(
        "Baixar cobertura (CSV)",
        data=csv_bytes(visible_coverage),
        file_name="cobertura_dados_meteorologicos.csv",
        mime="text/csv",
        key="download_coverage_csv",
    )

st.divider()
st.caption("Fonte: API de Dados Meteorológicos DEMEI · Ijuí, Rio Grande do Sul · O painel não preenche lacunas com dados simulados.")
