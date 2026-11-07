from __future__ import annotations

import logging
import math
import os
import time
from datetime import datetime, timezone

from pymongo import ASCENDING, MongoClient, UpdateOne

from gaic_coletor import obter_dados_gaic

LOGGER = logging.getLogger("coleta.gaic.worker")
FUSO_UTC = timezone.utc
CODIGO_ESTACAO = "gaic_unijui_sede"
FONTE = "GAIC"
INTERVALO_SEGUNDOS = int(os.getenv("GAIC_INTERVAL_SECONDS", "900"))
JANELA_INICIAL_HORAS = int(os.getenv("GAIC_INITIAL_LOOKBACK_HOURS", "720"))
JANELA_MAXIMA_HORAS = int(os.getenv("GAIC_MAX_LOOKBACK_HOURS", "720"))
SOBREPOSICAO_HORAS = int(os.getenv("GAIC_OVERLAP_HOURS", "2"))

VARIAVEIS = {
    "radiacao_solar": ("irradiancia", "W/m²"),
    "temperatura": ("temperatura", "°C"),
}


def horas_para_coletar(medicoes) -> int:
    ultima = medicoes.find_one(
        {"estacao": CODIGO_ESTACAO, "fonte": FONTE},
        {"timestamp": 1},
        sort=[("timestamp", -1)],
    )
    if not ultima:
        return JANELA_INICIAL_HORAS

    timestamp = ultima["timestamp"]
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=FUSO_UTC)
    horas_desde_ultima = (datetime.now(FUSO_UTC) - timestamp).total_seconds() / 3600
    return min(
        JANELA_MAXIMA_HORAS,
        max(SOBREPOSICAO_HORAS, math.ceil(horas_desde_ultima) + SOBREPOSICAO_HORAS),
    )


def preparar_operacoes(leituras: list[dict]) -> list[UpdateOne]:
    operacoes = []
    for leitura in leituras:
        horario = datetime.fromisoformat(leitura["data_hora_local"])
        timestamp_utc = horario.astimezone(FUSO_UTC)

        for campo_origem, (variavel, unidade) in VARIAVEIS.items():
            valor = leitura.get(campo_origem)
            if valor is None:
                continue
            valor = float(valor)
            if not math.isfinite(valor):
                continue

            documento = {
                "estacao": CODIGO_ESTACAO,
                "timestamp": timestamp_utc,
                "variavel": variavel,
                "valor": valor,
                "unidade": unidade,
                "fonte": FONTE,
                "tipo_dado": "medido",
            }
            chave = {
                "estacao": CODIGO_ESTACAO,
                "timestamp": timestamp_utc,
                "variavel": variavel,
                "fonte": FONTE,
            }
            operacoes.append(UpdateOne(chave, {"$set": documento}, upsert=True))
    return operacoes


def garantir_indices(banco) -> None:
    medicoes = banco["medicoes"]
    medicoes.create_index(
        [
            ("estacao", ASCENDING),
            ("timestamp", ASCENDING),
            ("variavel", ASCENDING),
            ("fonte", ASCENDING),
        ],
        unique=True,
        name="idx_unico_medicao",
    )
    banco["estacoes"].create_index([("estacao", ASCENDING)], unique=True, name="idx_estacao")
    banco["estacoes"].update_one(
        {"estacao": CODIGO_ESTACAO},
        {
            "$setOnInsert": {
                "estacao": CODIGO_ESTACAO,
                "nome": "UNIJUÍ - Sede",
                "latitude": -28.387994,
                "longitude": -53.927673,
                "altitude": None,
                "fonte": FONTE,
                "variaveis": ["irradiancia", "temperatura"],
                "ativa": True,
            }
        },
        upsert=True,
    )


def coletar_e_gravar(medicoes) -> None:
    horas = horas_para_coletar(medicoes)
    LOGGER.info("Iniciando sincronização GAIC; janela de %d hora(s)", horas)
    resultado = obter_dados_gaic(horas=horas, salvar=True, tratar=True)
    leituras = resultado.get("leituras", [])
    operacoes = preparar_operacoes(leituras)

    if not operacoes:
        LOGGER.warning("Coleta GAIC concluída sem medições válidas")
        return

    gravacao = medicoes.bulk_write(operacoes, ordered=False)
    LOGGER.info(
        "Sincronização GAIC concluída: %d leituras, %d novas, %d atualizadas; última leitura %s",
        len(leituras),
        gravacao.upserted_count,
        gravacao.modified_count,
        leituras[-1].get("data_hora_local", "indisponível"),
    )


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    mongo_db = os.getenv("MONGO_DB", "demei")
    cliente = MongoClient(mongo_uri, tz_aware=True, tzinfo=FUSO_UTC, serverSelectionTimeoutMS=5000)
    banco = cliente[mongo_db]
    garantir_indices(banco)
    medicoes = banco["medicoes"]

    LOGGER.info("Worker GAIC conectado ao MongoDB; intervalo de %d segundo(s)", INTERVALO_SEGUNDOS)
    while True:
        try:
            coletar_e_gravar(medicoes)
        except Exception:
            LOGGER.exception("Falha na coleta/sincronização GAIC")
        time.sleep(max(INTERVALO_SEGUNDOS, 60))


if __name__ == "__main__":
    main()