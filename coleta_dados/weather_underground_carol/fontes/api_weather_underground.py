from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from typing import Any

import requests

URL_OBSERVACAO_ATUAL = "https://api.weather.com/v2/pws/observations/current"
ESTACAO_ID = "IIJU2"
TIMEOUT_SEGUNDOS = 20


class WeatherUndergroundError(RuntimeError):
    """Falha compreensível ao consultar a API oficial do Weather Underground."""


def _numero(valor: Any) -> float | None:
    if valor is None or isinstance(valor, bool):
        return None
    try:
        resultado = float(valor)
    except (TypeError, ValueError):
        return None
    return resultado if math.isfinite(resultado) else None


def _timestamp_utc(valor: Any) -> datetime:
    if not isinstance(valor, str) or not valor:
        raise WeatherUndergroundError("A observação não contém horário UTC.")
    try:
        timestamp = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except ValueError as exc:
        raise WeatherUndergroundError("A API retornou um horário inválido.") from exc
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc)


def obter_dados() -> list[dict[str, Any]]:
    api_key = os.getenv("WU_API_KEY", "").strip()
    if not api_key:
        raise WeatherUndergroundError(
            "WU_API_KEY não configurada; a coleta automática está desativada."
        )

    try:
        resposta = requests.get(
            URL_OBSERVACAO_ATUAL,
            params={
                "stationId": ESTACAO_ID,
                "format": "json",
                "units": "m",
                "apiKey": api_key,
            },
            headers={"Accept": "application/json"},
            timeout=TIMEOUT_SEGUNDOS,
        )
    except requests.RequestException:
        raise WeatherUndergroundError(
            "Não foi possível alcançar a API do Weather Underground."
        ) from None

    if resposta.status_code in (401, 403):
        raise WeatherUndergroundError(
            f"A API do Weather Underground negou acesso (HTTP {resposta.status_code}); "
            "confira a chave e o plano contratado."
        )
    if not resposta.ok:
        raise WeatherUndergroundError(
            f"A API do Weather Underground respondeu com HTTP {resposta.status_code}."
        )

    try:
        payload = resposta.json()
    except ValueError as exc:
        raise WeatherUndergroundError(
            "A API do Weather Underground respondeu com JSON inválido."
        ) from exc

    observacoes = payload.get("observations") if isinstance(payload, dict) else None
    if not isinstance(observacoes, list):
        raise WeatherUndergroundError(
            "A resposta da API não contém a lista de observações."
        )
    if not observacoes:
        return []

    validas = []
    for observacao in observacoes:
        if not isinstance(observacao, dict):
            continue
        timestamp = _timestamp_utc(observacao.get("obsTimeUtc"))
        metricas = observacao.get("metric")
        if not isinstance(metricas, dict):
            continue
        validas.append(
            {
                "timestamp": timestamp,
                "temperatura": _numero(metricas.get("temp")),
                "umidade_relativa": _numero(observacao.get("humidity")),
                "velocidade_vento": _numero(metricas.get("windSpeed")),
                "irradiancia": _numero(observacao.get("solarRadiation")),
                "precipitacao_acumulada": _numero(metricas.get("precipTotal")),
            }
        )

    if not validas:
        return []
    return [max(validas, key=lambda linha: linha["timestamp"])]
