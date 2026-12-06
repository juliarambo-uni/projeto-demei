from __future__ import annotations

import logging
import math
import os
import time
from datetime import date, datetime, timedelta, timezone

from pymongo import MongoClient, UpdateOne

from fontes.api_weather_underground import obter_dados
from worker_csv import CODIGO_ESTACAO, FONTE, FUSO_LOCAL, garantir_indices

LOGGER = logging.getLogger("coleta.weather_underground.api")
MAX_BACKFILL_DAYS = int(os.getenv("WU_MAX_BACKFILL_DAYS", "60"))
PAUSA_ENTRE_DIAS = 0.7
UNIDADES = {
    "temperatura": "°C",
    "umidade_relativa": "%",
    "precipitacao": "mm",
    "velocidade_vento": "m/s",
    "irradiancia": "W/m²",
}


def periodo_para_coletar(medicoes, agora: datetime | None = None) -> tuple[date, date] | None:
    fim = (agora or datetime.now(FUSO_LOCAL)).astimezone(FUSO_LOCAL).date()
    ultima = medicoes.find_one(
        {"estacao": CODIGO_ESTACAO, "fonte": FONTE},
        {"timestamp": 1},
        sort=[("timestamp", -1)],
    )
    if ultima:
        timestamp = ultima["timestamp"]
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        inicio = timestamp.astimezone(FUSO_LOCAL).date() - timedelta(days=1)
    else:
        inicio = fim - timedelta(days=MAX_BACKFILL_DAYS - 1)

    inicio_minimo = fim - timedelta(days=MAX_BACKFILL_DAYS - 1)
    inicio = max(inicio, inicio_minimo)
    return None if inicio > fim else (inicio, fim)


def preparar_documentos(observacoes: list[dict]) -> list[dict]:
    documentos = []
    for observacao in observacoes:
        texto_timestamp = observacao.get("obsTimeUtc")
        if not texto_timestamp:
            continue
        timestamp = datetime.fromisoformat(texto_timestamp.replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        timestamp = timestamp.astimezone(timezone.utc)
        metricas = observacao.get("metric") or {}

        valores = {
            "temperatura": metricas.get("tempAvg"),
            "umidade_relativa": observacao.get("humidityAvg"),
            "precipitacao": metricas.get("precipTotal"),
            "velocidade_vento": metricas.get("windspeedAvg"),
            "irradiancia": observacao.get("solarRadiationHigh"),
        }
        for variavel, valor_bruto in valores.items():
            if valor_bruto is None:
                continue
            valor = float(valor_bruto)
            if variavel == "velocidade_vento":
                valor /= 3.6
            if not math.isfinite(valor):
                continue
            documentos.append(
                {
                    "estacao": CODIGO_ESTACAO,
                    "timestamp": timestamp,
                    "variavel": variavel,
                    "valor": valor,
                    "unidade": UNIDADES[variavel],
                    "fonte": FONTE,
                    "tipo_dado": "medido",
                }
            )
    return documentos


def sincronizar(medicoes, agora: datetime | None = None) -> tuple[int, int]:
    periodo = periodo_para_coletar(medicoes, agora)
    if periodo is None:
        LOGGER.info("Weather Underground já está atualizado até hoje")
        return 0, 0

    inicio, fim = periodo
    total_novos = 0
    total_atualizados = 0
    LOGGER.info("Sincronizando histórico Weather Underground: %s a %s", inicio, fim)

    dia = inicio
    while dia <= fim:
        observacoes = obter_dados(dia)
        documentos = preparar_documentos(observacoes)
        operacoes = [
            UpdateOne(
                {
                    "estacao": documento["estacao"],
                    "timestamp": documento["timestamp"],
                    "variavel": documento["variavel"],
                    "fonte": documento["fonte"],
                },
                {"$set": documento},
                upsert=True,
            )
            for documento in documentos
        ]
        resultado = medicoes.bulk_write(operacoes, ordered=False) if operacoes else None
        total_novos += resultado.upserted_count if resultado else 0
        total_atualizados += resultado.modified_count if resultado else 0
        LOGGER.info(
            "WU %s: %d observações, %d medições, %d novas, %d atualizadas",
            dia,
            len(observacoes),
            len(operacoes),
            resultado.upserted_count if resultado else 0,
            resultado.modified_count if resultado else 0,
        )

        dia += timedelta(days=1)
        if dia <= fim:
            time.sleep(PAUSA_ENTRE_DIAS)

    LOGGER.info(
        "Weather Underground sincronizado: %d novas e %d atualizadas",
        total_novos,
        total_atualizados,
    )
    return total_novos, total_atualizados


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    cliente = MongoClient(
        os.getenv("MONGO_URI", "mongodb://localhost:27017"),
        tz_aware=True,
        tzinfo=timezone.utc,
        serverSelectionTimeoutMS=5000,
    )
    try:
        banco = cliente[os.getenv("MONGO_DB", "demei")]
        garantir_indices(banco)
        sincronizar(banco["medicoes"])
    finally:
        cliente.close()


if __name__ == "__main__":
    main()
