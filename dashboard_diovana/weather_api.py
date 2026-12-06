from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

import pandas as pd
import requests

BRAZIL_TZ = timezone(timedelta(hours=-3), name="UTC-03:00")
RAW_QUERY_LIMIT = 5_000
RAW_HOURLY_MAX_DAYS = 2


class WeatherApiError(RuntimeError):
    """Erro compreensível devolvido por uma chamada à API meteorológica."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def validate_base_url(value: str) -> str:
    base_url = value.strip().rstrip("/")
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Informe uma URL base válida iniciada por http:// ou https://.")
    if parsed.username or parsed.password:
        raise ValueError("Não inclua usuário ou senha na URL da API.")
    if parsed.query or parsed.fragment:
        raise ValueError("Informe a URL base sem parâmetros, fragmentos, /docs ou /openapi.json.")
    if parsed.path.rstrip("/").endswith(("/docs", "/openapi.json")):
        raise ValueError("Informe a raiz da API, não o caminho /docs nem /openapi.json.")
    return base_url


def get_json(
    base_url: str,
    path: str,
    params: dict[str, Any] | None = None,
    timeout: int = 25,
) -> Any:
    """Faz uma requisição GET no servidor do Streamlit (não no navegador)."""
    base = validate_base_url(base_url)
    endpoint = f"{base}/{path.lstrip('/')}"
    try:
        response = requests.get(
            endpoint,
            params=params or {},
            headers={"Accept": "application/json"},
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise WeatherApiError("A API demorou demais para responder. Tente novamente.") from exc
    except requests.RequestException as exc:
        raise WeatherApiError(
            "Não foi possível alcançar a API. Confira a URL e a rede disponível para o container."
        ) from exc

    if response.status_code == 404:
        raise WeatherApiError("O endpoint consultado não foi encontrado (HTTP 404).", 404)
    if not response.ok:
        detail = ""
        try:
            body = response.json()
            if isinstance(body, dict):
                detail = str(body.get("detail", ""))
        except (ValueError, requests.JSONDecodeError):
            pass
        message = detail or f"A API respondeu com HTTP {response.status_code}."
        raise WeatherApiError(message, response.status_code)
    try:
        return response.json()
    except requests.JSONDecodeError as exc:
        raise WeatherApiError("A API respondeu, mas o conteúdo não é JSON válido.") from exc


def unwrap_array(payload: Any, keys: tuple[str, ...] = ()) -> list[Any]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in (*keys, "dados", "items", "results", "resultados"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    return []


def _ascii_key(value: Any) -> str:
    normalized = unicodedata.normalize("NFKD", str(value).strip().lower())
    return "".join(char for char in normalized if not unicodedata.combining(char))


def _pick(row: dict[str, Any], candidates: tuple[str, ...], fallback: Any = None) -> Any:
    normalized = {_ascii_key(key): value for key, value in row.items()}
    for candidate in candidates:
        key = _ascii_key(candidate)
        if key in normalized and normalized[key] not in (None, ""):
            return normalized[key]
    return fallback


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
        return parsed if pd.notna(parsed) else None
    except (TypeError, ValueError):
        return None


def normalize_stations(payload: Any) -> list[dict[str, Any]]:
    stations: list[dict[str, Any]] = []
    for row in unwrap_array(payload, ("estacoes",)):
        if not isinstance(row, dict):
            continue
        code = _pick(row, ("estacao", "codigo", "código", "station"))
        if not code or row.get("ativa") is False:
            continue
        stations.append(
            {
                "estacao": str(code),
                "nome": str(_pick(row, ("nome", "name"), code)),
                "latitude": _number(_pick(row, ("latitude", "lat"))),
                "longitude": _number(_pick(row, ("longitude", "lon", "lng"))),
                "altitude": _number(_pick(row, ("altitude", "elevacao", "elevação"))),
                "fonte": _pick(row, ("fonte", "source")),
                "variaveis": row.get("variaveis") if isinstance(row.get("variaveis"), list) else [],
                "ativa": row.get("ativa", True),
            }
        )
    return stations


def normalize_variables(payload: Any) -> list[dict[str, str]]:
    variables: list[dict[str, str]] = []
    for row in unwrap_array(payload, ("variaveis",)):
        if isinstance(row, str):
            variables.append({"name": row, "label": row, "unit": ""})
            continue
        if not isinstance(row, dict):
            continue
        name = _pick(row, ("variavel", "codigo", "id", "chave", "name", "nome"))
        if name is None:
            continue
        variables.append(
            {
                "name": str(name),
                "label": str(_pick(row, ("nome", "descricao", "label", "rotulo"), name)),
                "unit": str(_pick(row, ("unidade", "unit", "un", "simbolo"), "")),
            }
        )
    return variables


def normalize_coverage(payload: Any) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    start_candidates = (
        "inicio", "data_inicio", "data_inicial", "primeiro", "primeira",
        "primeira_data", "primeira_medicao", "primeiro_registro", "minimo",
        "minima", "data_min", "data_minima", "min_timestamp", "timestamp_inicio",
        "desde", "start", "first",
    )
    end_candidates = (
        "fim", "data_fim", "data_final", "ultimo", "ultima",
        "ultima_data", "ultima_medicao", "ultimo_registro", "maximo",
        "maxima", "data_max", "data_maxima", "max_timestamp", "timestamp_fim",
        "ate", "end", "last",
    )
    known_keys = {
        _ascii_key(key)
        for key in (
            "estacao", "codigo_estacao", "station", "estacao_codigo",
            "variavel", "nome_variavel", "variable",
            *start_candidates,
            *end_candidates,
            "quantidade", "total", "contagem", "registros", "count",
        )
    }
    for row in unwrap_array(payload, ("cobertura",)):
        if not isinstance(row, dict):
            continue
        count = _number(_pick(row, ("quantidade", "total", "contagem", "registros", "count")))
        inicio = _pick(row, start_candidates, "")
        fim = _pick(row, end_candidates, "")

        if not inicio or not fim:
            nested = _pick(row, ("periodo", "datas", "intervalo", "range"))
            if isinstance(nested, dict):
                inicio = inicio or _pick(nested, start_candidates, "")
                fim = fim or _pick(nested, end_candidates, "")

        normalized_row: dict[str, Any] = {
            "estacao": _pick(row, ("estacao", "codigo_estacao", "station", "estacao_codigo"), ""),
            "variavel": _pick(row, ("variavel", "nome_variavel", "variable"), ""),
            "inicio": inicio,
            "fim": fim,
            "registros": int(count) if count is not None else None,
        }
        # /cobertura usa additionalProperties no OpenAPI; mantenha colunas do provedor
        # quando os nomes exatos não estiverem tipados no esquema.
        for key, value in row.items():
            if _ascii_key(key) in known_keys:
                continue
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False)
            normalized_row[f"API: {key}"] = value
        rows.append(normalized_row)
    return pd.DataFrame(rows)


def _parse_coverage_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    text = str(value).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        parsed = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
        return parsed.date() if pd.notna(parsed) else None
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", text):
        parsed = pd.to_datetime(text, format="%d/%m/%Y", errors="coerce")
        return parsed.date() if pd.notna(parsed) else None
    parsed = pd.to_datetime(text, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.tz_convert(BRAZIL_TZ).date()


def coverage_date_bounds(
    coverage: pd.DataFrame,
    station: str,
    variable: str,
) -> tuple[date | None, date | None]:
    """Retorna (primeira_data, ultima_data) disponíveis para uma estação e variável."""
    if coverage.empty or not {"estacao", "variavel"}.issubset(coverage.columns):
        return None, None
    matches = coverage[
        (coverage["estacao"].astype(str).str.casefold() == station.casefold())
        & (coverage["variavel"].astype(str).str.casefold() == variable.casefold())
    ]
    if matches.empty:
        return None, None
    row = matches.iloc[0]
    return _parse_coverage_date(row.get("inicio")), _parse_coverage_date(row.get("fim"))


def wind_direction_cardinal(degrees: Any) -> str:
    """Converte direção do vento em graus (0-360) para ponto cardeal em português."""
    value = _number(degrees)
    if value is None:
        return ""
    directions = ("Norte", "Nordeste", "Leste", "Sudeste", "Sul", "Sudoeste", "Oeste", "Noroeste")
    index = int(((value % 360) + 22.5) // 45) % 8
    return directions[index]


def normalize_measurements(payload: Any) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for row in unwrap_array(payload, ("medicoes", "medições")):
        if not isinstance(row, dict):
            continue
        rows.append(
            {
                "timestamp": row.get("timestamp"),
                "valor": _number(row.get("valor", row.get("media"))),
                "media": _number(row.get("media")),
                "minimo": _number(row.get("minimo")),
                "maximo": _number(row.get("maximo")),
                "soma": _number(row.get("soma")),
                "quantidade": _number(row.get("quantidade")),
                "estacao": row.get("estacao", ""),
                "variavel": row.get("variavel", ""),
                "unidade": row.get("unidade", ""),
                "fonte": row.get("fonte", ""),
                "tipo_dado": row.get("tipo_dado", ""),
            }
        )
    frame = pd.DataFrame(rows)
    if not frame.empty:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True).dt.tz_convert(BRAZIL_TZ)
        frame = frame.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    return frame


def date_range_to_api(start: date, end: date) -> tuple[str, str]:
    if start > end:
        raise ValueError("A data inicial deve ser anterior ou igual à data final.")
    start_dt = datetime.combine(start, time.min, tzinfo=BRAZIL_TZ)
    end_dt = datetime.combine(end + timedelta(days=1), time.min, tzinfo=BRAZIL_TZ) - timedelta(seconds=1)
    return start_dt.isoformat(), end_dt.isoformat()


def should_use_raw_measurements(start: date, end: date, interval: str) -> bool:
    """Dados brutos só para série horária curta; nunca tenta baixar anos de medições."""
    days = (end - start).days + 1
    return interval == "hora" and days <= RAW_HOURLY_MAX_DAYS


def load_time_series(
    base_url: str,
    station: str,
    variable: str,
    start: date,
    end: date,
    interval: str,
) -> tuple[pd.DataFrame, str, int | None]:
    start_iso, end_iso = date_range_to_api(start, end)
    raw_total: int | None = None

    if should_use_raw_measurements(start, end, interval):
        payload = get_json(
            base_url,
            "/medicoes",
            params={
                "estacao": station,
                "variavel": variable,
                "inicio": start_iso,
                "fim": end_iso,
                "limite": RAW_QUERY_LIMIT,
                "pagina": 1,
            },
        )
        records = normalize_measurements(payload)
        total: int | None = None
        if isinstance(payload, dict) and payload.get("total") is not None:
            try:
                total = int(payload["total"])
            except (TypeError, ValueError):
                total = None
        if total is None:
            total = len(records)
        if total <= RAW_QUERY_LIMIT:
            return records, "Medições pontuais (dados brutos, até 5.000 registros)", total
        raw_total = total

    aggregate_payload = get_json(
        base_url,
        "/medicoes/agregado",
        params={
            "estacao": station,
            "variavel": variable,
            "inicio": start_iso,
            "fim": end_iso,
            "intervalo": interval,
        },
    )
    aggregate_records = normalize_measurements(aggregate_payload)
    strategy = "Agregação calculada pela API"
    if raw_total is not None:
        strategy += " (consulta bruta excedeu 5.000 registros)"
    return aggregate_records, strategy, raw_total


def load_latest(base_url: str, station: str, variable: str) -> dict[str, Any] | None:
    try:
        payload = get_json(
            base_url,
            "/medicoes/ultima",
            params={"estacao": station, "variavel": variable},
        )
    except WeatherApiError as exc:
        if exc.status_code == 404:
            return None
        raise
    if not isinstance(payload, dict):
        return None
    return payload


def measurement_freshness(
    timestamp: Any,
    now: datetime | None = None,
    stale_after: timedelta = timedelta(hours=3),
) -> tuple[str, bool | None]:
    parsed = pd.to_datetime(timestamp, errors="coerce", utc=True)
    if pd.isna(parsed):
        return "Horário da medição indisponível", None

    current = pd.Timestamp(now or datetime.now(timezone.utc))
    if current.tzinfo is None:
        current = current.tz_localize(timezone.utc)
    else:
        current = current.tz_convert(timezone.utc)
    age = current - parsed
    if age < pd.Timedelta(0):
        return "Horário da medição no futuro; verifique a fonte", False

    segundos = int(age.total_seconds())
    if segundos < 60:
        texto = "Registrada agora"
    elif segundos < 3600:
        texto = f"Registrada há {segundos // 60} min"
    elif segundos < 86400:
        horas, minutos = divmod(segundos // 60, 60)
        texto = f"Registrada há {horas} h"
        if minutos:
            texto += f" {minutos} min"
    else:
        dias, restante = divmod(segundos, 86400)
        horas = restante // 3600
        texto = f"Registrada há {dias} dia" + ("" if dias == 1 else "s")
        if horas:
            texto += f" e {horas} h"
    return texto, age <= pd.Timedelta(stale_after)


def csv_bytes(frame: pd.DataFrame) -> bytes:
    """Gera CSV com BOM e separador local para abrir corretamente no Excel pt-BR."""
    return frame.to_csv(index=False, sep=";", decimal=",", encoding="utf-8-sig").encode("utf-8-sig")


def safe_filename(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = "".join(char for char in normalized if not unicodedata.combining(char))
    ascii_value = re.sub(r"[^A-Za-z0-9_-]+", "_", ascii_value).strip("_").lower()
    return ascii_value or "dados_meteorologicos"


def health_summary(payload: Any) -> str:
    if not isinstance(payload, dict):
        return "API respondeu ao endpoint /saude"
    values = [f"{key}: {value}" for key, value in payload.items() if isinstance(value, (str, int, float, bool))]
    return " · ".join(values[:3]) if values else "API respondeu ao endpoint /saude"
