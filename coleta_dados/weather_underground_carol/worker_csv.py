from __future__ import annotations

import csv
import logging
import math
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from pymongo import ASCENDING, MongoClient, UpdateOne

from fontes.api_weather_underground import obter_dados

LOGGER = logging.getLogger("coleta.weather_underground.csv")
PASTA_DADOS = Path(os.getenv("WU_RAW_DIR", "/dados_brutos"))
INTERVALO_SEGUNDOS = int(os.getenv("WU_INTERVAL_SECONDS", "300"))
FUSO_LOCAL = ZoneInfo("America/Sao_Paulo")
CODIGO_ESTACAO = "wu_iiju2"
FONTE = "Weather Underground"
ID_ESTADO_PRECIPITACAO = "weather_underground_precipitacao"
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


def incremento_precipitacao(
    timestamp: datetime,
    total_acumulado: float | None,
    estado: dict[str, Any],
) -> float | None:
    if total_acumulado is None:
        return None

    dia_local = timestamp.astimezone(FUSO_LOCAL).date().isoformat()
    timestamp_anterior = estado.get("timestamp")
    if timestamp_anterior is not None and timestamp <= timestamp_anterior:
        return None

    dia_anterior = estado.get("dia")
    total_anterior = estado.get("total")
    if dia_anterior is None:
        incremento = None
    elif dia_local != dia_anterior or total_anterior is None or total_acumulado < total_anterior:
        incremento = max(total_acumulado, 0.0)
    else:
        incremento = max(total_acumulado - total_anterior, 0.0)

    estado.update({"dia": dia_local, "total": total_acumulado, "timestamp": timestamp})
    return incremento


def preparar_operacoes_api(
    leituras: list[dict[str, Any]],
    estado_precipitacao: dict[str, Any],
) -> list[UpdateOne]:
    operacoes = []
    campos = {
        "temperatura": ("temperatura", "°C"),
        "umidade_relativa": ("umidade_relativa", "%"),
        "velocidade_vento": ("velocidade_vento", "m/s"),
        "irradiancia": ("irradiancia", "W/m²"),
    }

    for leitura in leituras:
        timestamp = leitura["timestamp"]
        if timestamp > datetime.now(timezone.utc) + timedelta(minutes=5):
            LOGGER.warning("Observação WU futura ignorada: %s", timestamp.isoformat())
            continue

        valores = {
            variavel: (leitura.get(campo), unidade)
            for campo, (variavel, unidade) in campos.items()
        }
        precipitacao = incremento_precipitacao(
            timestamp,
            leitura.get("precipitacao_acumulada"),
            estado_precipitacao,
        )
        if precipitacao is not None:
            valores["precipitacao"] = (precipitacao, "mm")

        for variavel, (valor_bruto, unidade) in valores.items():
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
                "tipo_dado": "medido",
            }
            operacoes.append(UpdateOne(chave, {"$set": documento}, upsert=True))
    return operacoes


def carregar_estado_precipitacao(colecao_estado) -> dict[str, Any]:
    documento = colecao_estado.find_one({"_id": ID_ESTADO_PRECIPITACAO})
    if not documento:
        return {}
    return {
        campo: documento[campo]
        for campo in ("dia", "total", "timestamp")
        if campo in documento
    }


def importar_api(
    medicoes,
    estado_precipitacao: dict[str, Any],
    colecao_estado=None,
) -> None:
    leituras = obter_dados()
    estado_candidato = estado_precipitacao.copy()
    operacoes = preparar_operacoes_api(leituras, estado_candidato)
    if not operacoes:
        LOGGER.warning("API Weather Underground não retornou novas medições utilizáveis")
    else:
        resultado = medicoes.bulk_write(operacoes, ordered=False)
        LOGGER.info(
            "Weather Underground API: %d medições, %d novas e %d atualizadas",
            len(operacoes),
            resultado.upserted_count,
            resultado.modified_count,
        )

    if estado_candidato != estado_precipitacao:
        if colecao_estado is not None:
            colecao_estado.update_one(
                {"_id": ID_ESTADO_PRECIPITACAO},
                {"$set": estado_candidato},
                upsert=True,
            )
        estado_precipitacao.clear()
        estado_precipitacao.update(estado_candidato)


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
    colecao_estado = banco["estado_coletas"]
    estado_precipitacao = carregar_estado_precipitacao(colecao_estado)
    api_ativa = bool(os.getenv("WU_API_KEY", "").strip())
    if not api_ativa:
        LOGGER.warning(
            "WU_API_KEY não configurada; Weather Underground só será atualizado "
            "quando novos CSVs forem adicionados."
        )

    while True:
        try:
            importar_alteracoes(medicoes, processados)
        except Exception:
            LOGGER.exception("Falha ao importar CSVs do Weather Underground")
        if api_ativa:
            try:
                importar_api(medicoes, estado_precipitacao, colecao_estado)
            except Exception:
                LOGGER.exception("Falha na coleta pela API Weather Underground")
        time.sleep(max(INTERVALO_SEGUNDOS, 60))


if __name__ == "__main__":
    main()