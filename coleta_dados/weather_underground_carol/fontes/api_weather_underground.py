import os
from datetime import date

import requests

URL_HISTORICO_HORARIO = "https://api.weather.com/v2/pws/history/hourly"
TIMEOUT_SEGUNDOS = 30


class ErroApiWeatherUnderground(RuntimeError):
    """Falha ao consultar a API oficial do Weather Underground."""


def obter_dados(dia: date, api_key: str | None = None) -> list[dict]:
    """Busca os registros horários de uma estação para uma data local."""
    chave = api_key or os.getenv("WU_API_KEY")
    if not chave:
        raise ErroApiWeatherUnderground(
            "Configure a chave da API na variável de ambiente WU_API_KEY."
        )

    try:
        resposta = requests.get(
            URL_HISTORICO_HORARIO,
            params={
                "stationId": "IIJU2",
                "format": "json",
                "units": "m",
                "numericPrecision": "decimal",
                "date": dia.strftime("%Y%m%d"),
                "apiKey": chave,
            },
            timeout=TIMEOUT_SEGUNDOS,
        )
    except requests.RequestException as erro:
        raise ErroApiWeatherUnderground(
            f"Falha de rede ao consultar a API ({type(erro).__name__})."
        ) from None

    if resposta.status_code != 200:
        raise ErroApiWeatherUnderground(
            f"A API respondeu HTTP {resposta.status_code} para {dia.isoformat()}."
        )

    try:
        payload = resposta.json()
    except ValueError:
        raise ErroApiWeatherUnderground(
            f"A API devolveu JSON inválido para {dia.isoformat()}."
        ) from None

    if not isinstance(payload, dict):
        raise ErroApiWeatherUnderground(
            f"A resposta da API tem formato inválido para {dia.isoformat()}."
        )

    if payload.get("errors"):
        raise ErroApiWeatherUnderground(
            f"A API informou erro para {dia.isoformat()}."
        )

    observacoes = payload.get("observations")
    if not isinstance(observacoes, list):
        raise ErroApiWeatherUnderground(
            f"A resposta da API não contém observações para {dia.isoformat()}."
        )
    return observacoes
