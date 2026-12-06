from __future__ import annotations

import logging
import math
import os
import time
from datetime import datetime, timedelta, timezone

from pymongo import ASCENDING, MongoClient, UpdateOne

from gaic_coletor import obter_dados_gaic

LOGGER = logging.getLogger("coleta.gaic.worker")
FUSO_UTC = timezone.utc
CODIGO_ESTACAO = "gaic_unijui_sede"
FONTE = "GAIC"
INTERVALO_SEGUNDOS = int(os.getenv("GAIC_INTERVAL_SECONDS", "300"))
RETRY_SECONDS = int(os.getenv("GAIC_RETRY_SECONDS", "900"))
INITIAL_LOOKBACK_HOURS = int(os.getenv("GAIC_INITIAL_LOOKBACK_HOURS", "24"))
MAX_BACKFILL_DAYS = int(os.getenv("GAIC_MAX_BACKFILL_DAYS", "30"))
OVERLAP_MINUTES = int(os.getenv("GAIC_OVERLAP_MINUTES", "15"))

VARIAVEIS = {
    "irradiancia": ("radiacao_solar", "radiacao_solar_media"),
    "temperatura": ("temperatura", "temperatura_media"),
    "umidade_relativa": ("umidade_relativa", "umidade_relativa_media"),
    "precipitacao": ("precipitacao", "precipitacao_media"),
    "velocidade_vento": ("velocidade_vento", "velocidade_vento_media"),
    "direcao_vento": ("direcao_vento", "direcao_vento_media"),
}
UNIDADES = {
    "irradiancia": "W/m²",
    "temperatura": "°C",
    "umidade_relativa": "%",
    "precipitacao": "mm",
    "velocidade_vento": "m/s",
    "direcao_vento": "°",
}


def periodo_para_coletar(
    medicoes, agora: datetime | None = None
) -> tuple[datetime, datetime] | None:
    fim = (
        (agora or datetime.now(FUSO_UTC))
        .astimezone(FUSO_UTC)
        .replace(microsecond=0)
    )
    ultima = medicoes.find_one(
        {"estacao": CODIGO_ESTACAO, "fonte": FONTE},
        {"timestamp": 1},
        sort=[("timestamp", -1)],
    )
    if ultima:
        timestamp = ultima["timestamp"]
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=FUSO_UTC)
        inicio = timestamp.astimezone(FUSO_UTC) - timedelta(minutes=OVERLAP_MINUTES)
        inicio_minimo = fim - timedelta(days=MAX_BACKFILL_DAYS)
        inicio = max(inicio, inicio_minimo)
    else:
        inicio = fim - timedelta(hours=INITIAL_LOOKBACK_HOURS)

    return None if inicio >= fim else (inicio, fim)


def preparar_documentos(resultado: dict) -> list[dict]:
    documentos = []
    for leitura in resultado.get("leituras", []):
        texto_timestamp = leitura.get("data_hora_utc")
        if not texto_timestamp:
            continue
        timestamp = datetime.fromisoformat(texto_timestamp.replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=FUSO_UTC)
        timestamp = timestamp.astimezone(FUSO_UTC)

        for variavel, campos in VARIAVEIS.items():
            valor_bruto = next(
                (leitura[campo] for campo in campos if leitura.get(campo) is not None),
                None,
            )
            if valor_bruto is None:
                continue
            valor = float(valor_bruto)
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


def garantir_indices(banco) -> None:
    banco["medicoes"].create_index(
        [
            ("estacao", ASCENDING),
            ("timestamp", ASCENDING),
            ("variavel", ASCENDING),
            ("fonte", ASCENDING),
        ],
        unique=True,
        name="idx_unico_medicao",
    )
    banco["estacoes"].create_index(
        [("estacao", ASCENDING)], unique=True, name="idx_estacao"
    )
    banco["estacoes"].update_one(
        {"estacao": CODIGO_ESTACAO},
        {
            "$setOnInsert": {
                "estacao": CODIGO_ESTACAO,
                "nome": "UNIJUÍ - Sede",
                "latitude": -28.387994,
                "longitude": -53.927673,
                "fonte": FONTE,
                "variaveis": ["irradiancia", "temperatura"],
                "ativa": True,
            }
        },
        upsert=True,
    )


def coletar_e_gravar(medicoes) -> bool:
    periodo = periodo_para_coletar(medicoes)
    if periodo is None:
        LOGGER.info("GAIC já está atualizado até o momento")
        return False

    inicio, fim = periodo
    horas = (fim - inicio).total_seconds() / 3600
    LOGGER.info("Coletando GAIC desde %s (UTC)", inicio.isoformat())
    resultado = obter_dados_gaic(horas=horas, salvar=False)
    documentos = preparar_documentos(resultado)
    if not documentos:
        LOGGER.warning("GAIC não retornou medições para o período solicitado")
        return True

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
    gravacao = medicoes.bulk_write(operacoes, ordered=False)
    LOGGER.info(
        "GAIC sincronizado: %d medições, %d novas e %d atualizadas",
        len(documentos),
        gravacao.upserted_count,
        gravacao.modified_count,
    )
    return True



def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--once",
        action="store_true",
        help="Executa uma única coleta e encerra.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    cliente = MongoClient(
        os.getenv("MONGO_URI", "mongodb://localhost:27017"),
        tz_aware=True,
        tzinfo=FUSO_UTC,
        serverSelectionTimeoutMS=5000,
    )

    try:
        banco = cliente[os.getenv("MONGO_DB", "demei")]
        garantir_indices(banco)
        medicoes = banco["medicoes"]

        if args.once:
            coletar_e_gravar(medicoes)
            LOGGER.info("Execução única do GAIC concluída.")
            return

        while True:
            try:
                coletar_e_gravar(medicoes)
                espera = INTERVALO_SEGUNDOS
            except Exception:
                LOGGER.exception("Falha na coleta/sincronização GAIC")
                espera = RETRY_SECONDS

            time.sleep(max(espera, 60))

    finally:
        cliente.close()


if __name__ == "__main__":
    main()