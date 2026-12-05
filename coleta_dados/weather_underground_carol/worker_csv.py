from __future__ import annotations

import csv
import logging
import math
import os
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from pymongo import ASCENDING, MongoClient, UpdateOne

LOGGER = logging.getLogger("coleta.weather_underground.csv")
PASTA_DADOS = Path(os.getenv("WU_RAW_DIR", "/dados_brutos"))
INTERVALO_SEGUNDOS = int(os.getenv("WU_INTERVAL_SECONDS", "300"))
FUSO_LOCAL = ZoneInfo("America/Sao_Paulo")
CODIGO_ESTACAO = "wu_iiju2"
FONTE = "Weather Underground"
VALOR_RE = re.compile(r"[-+]?\d+(?:[.,]\d+)?")

VARIAVEIS = {
    "Temperature": ("temperatura", "°C", 1.0),
    "Humidity": ("umidade_relativa", "%", 1.0),
    "Precip. Accum.": ("precipitacao", "mm", 1.0),
    "Speed": ("velocidade_vento", "m/s", 1 / 3.6),
    "Solar": ("irradiancia", "W/m²", 1.0),
}


def numero(valor: str | None) -> float | None:
    if not valor:
        return None
    encontrado = VALOR_RE.search(valor.strip().replace(",", "."))
    if not encontrado:
        return None
    resultado = float(encontrado.group())
    return resultado if math.isfinite(resultado) else None


def data_do_arquivo(caminho: Path) -> date | None:
    prefixo = "weather-history-"
    if not caminho.stem.startswith(prefixo):
        return None
    try:
        return date.fromisoformat(caminho.stem[len(prefixo):])
    except ValueError:
        return None


def ler_csv(caminho: Path, datas_diarias: set[date]) -> dict[tuple[datetime, str], dict]:
    data_nome = data_do_arquivo(caminho)
    documentos = {}
    with caminho.open("r", encoding="utf-8-sig", newline="") as arquivo:
        for linha in csv.DictReader(arquivo):
            texto_data = (linha.get("Date") or "").strip()
            try:
                dia = date.fromisoformat(texto_data) if texto_data else data_nome
            except ValueError:
                continue
            if dia is None or (texto_data and dia in datas_diarias and data_nome is None):
                continue

            texto_hora = (linha.get("Time") or "").strip()
            try:
                horario_local = datetime.strptime(
                    f"{dia.isoformat()} {texto_hora}", "%Y-%m-%d %I:%M %p"
                ).replace(tzinfo=FUSO_LOCAL)
            except ValueError:
                LOGGER.warning("Horário inválido em %s: %s", caminho.name, texto_hora)
                continue
            timestamp = horario_local.astimezone(timezone.utc)

            for campo, (variavel, unidade, fator) in VARIAVEIS.items():
                valor = numero(linha.get(campo))
                if valor is None:
                    continue
                chave = (timestamp, variavel)
                documentos[chave] = {
                    "estacao": CODIGO_ESTACAO,
                    "timestamp": timestamp,
                    "variavel": variavel,
                    "valor": valor * fator,
                    "unidade": unidade,
                    "fonte": FONTE,
                    "tipo_dado": "medido",
                }
    return documentos


def arquivos_de_origem(pasta: Path) -> tuple[list[Path], set[date]]:
    diarios = sorted(pasta.glob("weather-history-*.csv"))
    datas_diarias = {dia for arquivo in diarios if (dia := data_do_arquivo(arquivo)) is not None}
    consolidados = sorted(pasta.glob("weather_underground_*.csv"))
    return diarios + consolidados, datas_diarias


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
                "nome": "IIJU2 (Weather Underground)",
                "latitude": -28.39,
                "longitude": -53.93,
                "altitude": 332.0,
                "fonte": FONTE,
                "variaveis": ["temperatura", "umidade_relativa", "precipitacao", "velocidade_vento", "irradiancia"],
                "ativa": True,
            }
        },
        upsert=True,
    )


def importar_alteracoes(medicoes, processados: dict[Path, tuple[int, int]]) -> None:
    arquivos, datas_diarias = arquivos_de_origem(PASTA_DADOS)
    alterados = []
    for caminho in arquivos:
        estado = (caminho.stat().st_mtime_ns, caminho.stat().st_size)
        if processados.get(caminho) != estado:
            alterados.append((caminho, estado))
    if not alterados:
        return

    documentos = {}
    for caminho, _ in alterados:
        documentos.update(ler_csv(caminho, datas_diarias))
    operacoes = [
        UpdateOne(
            {key: documento[key] for key in ("estacao", "timestamp", "variavel", "fonte")},
            {"$set": documento},
            upsert=True,
        )
        for documento in documentos.values()
    ]
    resultado = medicoes.bulk_write(operacoes, ordered=False) if operacoes else None
    for caminho, estado in alterados:
        processados[caminho] = estado
    LOGGER.info(
        "Weather Underground: %d arquivo(s) lido(s), %d medições, %d novas e %d atualizadas",
        len(alterados),
        len(operacoes),
        resultado.upserted_count if resultado else 0,
        resultado.modified_count if resultado else 0,
    )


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
    banco = cliente[os.getenv("MONGO_DB", "demei")]
    garantir_indices(banco)
    medicoes = banco["medicoes"]
    processados: dict[Path, tuple[int, int]] = {}

    while True:
        try:
            importar_alteracoes(medicoes, processados)
        except Exception:
            LOGGER.exception("Falha ao importar CSVs do Weather Underground")
        time.sleep(max(INTERVALO_SEGUNDOS, 60))


if __name__ == "__main__":
    main()