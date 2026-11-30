from __future__ import annotations

import importlib.util
import logging
import math
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from pymongo import ASCENDING, MongoClient, UpdateOne

LOGGER = logging.getLogger("coleta.open_meteo.worker")
FUSO_UTC = timezone.utc
CODIGO_ESTACAO = "om_ijui"
FONTE = "Open-Meteo"
LATITUDE = -28.388
LONGITUDE = -53.914
INTERVALO_SEGUNDOS = int(os.getenv("OPENMETEO_INTERVAL_SECONDS", "86400"))
INTERVALO_PREVISAO_SEGUNDOS = int(os.getenv("OPENMETEO_FORECAST_INTERVAL_SECONDS", "900"))
RETRY_SECONDS = int(os.getenv("OPENMETEO_RETRY_SECONDS", "900"))
MAX_BACKFILL_DAYS = int(os.getenv("OPENMETEO_MAX_BACKFILL_DAYS", "60"))
PASTA_BRUTOS = Path(os.getenv("OPENMETEO_RAW_DIR", "/dados_brutos"))

VARIAVEIS = {
    "temperature_2m": ("temperatura", "°C"),
    "relative_humidity_2m": ("umidade_relativa", "%"),
    "precipitation": ("precipitacao", "mm"),
    "wind_speed_10m": ("velocidade_vento", "m/s"),
    "wind_direction_10m": ("direcao_vento", "°"),
    "shortwave_radiation": ("irradiancia", "W/m²"),
}

_COLETOR_SPEC = importlib.util.spec_from_file_location(
    "open_meteo_collector",
    Path(__file__).with_name("coleta_open_meteo_month+.py"),
)
if _COLETOR_SPEC is None or _COLETOR_SPEC.loader is None:
    raise RuntimeError("Não foi possível carregar o coletor Open-Meteo.")
_COLETOR = importlib.util.module_from_spec(_COLETOR_SPEC)
sys.modules[_COLETOR_SPEC.name] = _COLETOR
_COLETOR_SPEC.loader.exec_module(_COLETOR)


def periodo_para_coletar(medicoes) -> tuple[date, date] | None:
    fim = datetime.now(FUSO_UTC).date() - timedelta(days=6)
    limite_fim = datetime.combine(fim + timedelta(days=1), datetime.min.time(), tzinfo=FUSO_UTC)
    ultima = medicoes.find_one(
        {
            "estacao": CODIGO_ESTACAO,
            "fonte": FONTE,
            "timestamp": {"$lt": limite_fim},
        },
        {"timestamp": 1},
        sort=[("timestamp", -1)],
    )
    if ultima:
        timestamp = ultima["timestamp"]
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=FUSO_UTC)
        inicio = timestamp.astimezone(FUSO_UTC).date() - timedelta(days=1)
    else:
        inicio = fim - timedelta(days=30)

    inicio_minimo = fim - timedelta(days=MAX_BACKFILL_DAYS)
    inicio = max(inicio, inicio_minimo)
    return None if inicio > fim else (inicio, fim)


def preparar_operacoes(pacote: dict) -> list[UpdateOne]:
    horario = pacote.get("dados_brutos", {}).get("hourly", {})
    tempos = horario.get("time", [])
    operacoes = []

    for indice, texto_horario in enumerate(tempos):
        timestamp = datetime.fromisoformat(texto_horario)
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=FUSO_UTC)
        timestamp_utc = timestamp.astimezone(FUSO_UTC)

        for campo_api, (variavel, unidade) in VARIAVEIS.items():
            valores = horario.get(campo_api, [])
            if indice >= len(valores):
                continue
            valor_bruto = valores[indice]
            valor = None if valor_bruto is None else float(valor_bruto)
            if valor is not None and not math.isfinite(valor):
                valor = None

            chave = {
                "estacao": CODIGO_ESTACAO,
                "timestamp": timestamp_utc,
                "variavel": variavel,
                "fonte": FONTE,
            }
            documento = {
                **chave,
                "valor": valor,
                "unidade": unidade,
                "tipo_dado": "estimado",
            }
            operacoes.append(UpdateOne(chave, {"$set": documento}, upsert=True))
    return operacoes


def preparar_operacoes_atuais(pacote: dict, agora_utc: datetime) -> list[UpdateOne]:
    atual = pacote.get("dados_brutos", {}).get("current", {})
    texto_horario = atual.get("time")
    if not texto_horario:
        return []

    timestamp = datetime.fromisoformat(texto_horario.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=FUSO_UTC)
    else:
        timestamp = timestamp.astimezone(FUSO_UTC)

    if agora_utc.tzinfo is None:
        raise ValueError("agora_utc precisa informar o fuso horário.")
    if timestamp > agora_utc.astimezone(FUSO_UTC):
        return []

    operacoes = []
    for campo_api, (variavel, unidade) in VARIAVEIS.items():
        valor_bruto = atual.get(campo_api)
        if valor_bruto is None:
            continue
        valor = float(valor_bruto)
        if not math.isfinite(valor):
            continue

        chave = {
            "estacao": CODIGO_ESTACAO,
            "timestamp": timestamp,
            "variavel": variavel,
            "fonte": FONTE,
        }
        documento = {
            **chave,
            "valor": valor,
            "unidade": unidade,
            "tipo_dado": "estimado",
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
        {"$addToSet": {"variaveis": "direcao_vento"}},
    )


def coletar_e_gravar(medicoes) -> bool:
    periodo = periodo_para_coletar(medicoes)
    if periodo is None:
        LOGGER.info("Open-Meteo histórico já está atualizado até a data disponível")
        return False

    inicio, fim = periodo
    LOGGER.info("Coletando Open-Meteo histórico: %s a %s", inicio, fim)
    _COLETOR.limpar_brutos_antigos(dias=14, pasta=PASTA_BRUTOS)
    pacote = _COLETOR.coletar_open_meteo(
        inicio,
        fim,
        latitude=LATITUDE,
        longitude=LONGITUDE,
        variaveis=list(VARIAVEIS),
        modo="historico",
        salvar=True,
        pasta_saida=PASTA_BRUTOS,
    )
    operacoes = preparar_operacoes(pacote)
    if not operacoes:
        LOGGER.warning("Open-Meteo respondeu sem medições para %s a %s", inicio, fim)
        return True

    resultado = medicoes.bulk_write(operacoes, ordered=False)
    LOGGER.info(
        "Open-Meteo sincronizado: HTTP %s, %d pontos horários, %d novas, %d atualizadas",
        pacote["metadados"]["status_http"],
        pacote["metadados"]["total_registros"],
        resultado.upserted_count,
        resultado.modified_count,
    )
    return True


def coletar_previsao_atual(medicoes) -> bool:
    agora_utc = datetime.now(FUSO_UTC)
    pacote = _COLETOR.coletar_open_meteo(
        agora_utc.date(),
        agora_utc.date(),
        latitude=LATITUDE,
        longitude=LONGITUDE,
        variaveis=list(VARIAVEIS),
        modo="previsao",
        salvar=False,
        pasta_saida=PASTA_BRUTOS,
    )
    operacoes = preparar_operacoes_atuais(pacote, agora_utc)
    if not operacoes:
        LOGGER.warning("Open-Meteo não retornou condições atuais utilizáveis")
        return False

    resultado = medicoes.bulk_write(operacoes, ordered=False)
    LOGGER.info(
        "Open-Meteo atual sincronizado: %d variáveis, %d novas, %d atualizadas",
        len(operacoes),
        resultado.upserted_count,
        resultado.modified_count,
    )
    return True


def main() -> None:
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
    banco = cliente[os.getenv("MONGO_DB", "demei")]
    garantir_indices(banco)
    medicoes = banco["medicoes"]

    ultima_coleta_historica = 0.0
    while True:
        agora = time.monotonic()
        if agora - ultima_coleta_historica >= INTERVALO_SEGUNDOS:
            try:
                coletar_e_gravar(medicoes)
                ultima_coleta_historica = time.monotonic()
            except Exception:
                LOGGER.exception("Falha na coleta histórica Open-Meteo")

        try:
            coletar_previsao_atual(medicoes)
        except Exception:
            LOGGER.exception("Falha na coleta atual Open-Meteo")
            time.sleep(max(RETRY_SECONDS, 60))
            continue
        time.sleep(max(INTERVALO_PREVISAO_SEGUNDOS, 60))


if __name__ == "__main__":
    main()