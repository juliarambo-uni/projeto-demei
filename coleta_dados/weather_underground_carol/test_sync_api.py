import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from sync_api import periodo_para_coletar, preparar_documentos


class MedicoesFalsas:
    def __init__(self, timestamp=None):
        self.timestamp = timestamp

    def find_one(self, *_args, **_kwargs):
        return {"timestamp": self.timestamp} if self.timestamp else None


class WeatherUndergroundSyncTests(unittest.TestCase):
    def test_janela_inicial_cobre_60_dias_incluindo_hoje(self):
        agora = datetime(2026, 12, 6, 12, tzinfo=ZoneInfo("America/Sao_Paulo"))
        with patch("sync_api.MAX_BACKFILL_DAYS", 60):
            periodo = periodo_para_coletar(MedicoesFalsas(), agora)

        self.assertEqual(periodo, (date(2026, 10, 8), date(2026, 12, 6)))

    def test_janela_retoma_com_um_dia_de_sobreposicao(self):
        agora = datetime(2026, 12, 6, 12, tzinfo=ZoneInfo("America/Sao_Paulo"))
        ultima = datetime(2026, 12, 4, 18, tzinfo=timezone.utc)

        periodo = periodo_para_coletar(MedicoesFalsas(ultima), agora)

        self.assertEqual(periodo, (date(2026, 12, 3), date(2026, 12, 6)))

    def test_normaliza_observacoes_e_converte_velocidade_para_m_s(self):
        documentos = preparar_documentos(
            [
                {
                    "obsTimeUtc": "2026-12-06T12:00:00Z",
                    "humidityAvg": 75,
                    "solarRadiationHigh": 250,
                    "metric": {
                        "tempAvg": 22.5,
                        "precipTotal": 1.2,
                        "windspeedAvg": 36,
                    },
                }
            ]
        )

        valores = {documento["variavel"]: documento for documento in documentos}
        self.assertEqual(set(valores), {
            "temperatura",
            "umidade_relativa",
            "precipitacao",
            "velocidade_vento",
            "irradiancia",
        })
        self.assertEqual(valores["velocidade_vento"]["valor"], 10)
        self.assertEqual(valores["velocidade_vento"]["unidade"], "m/s")
        self.assertTrue(
            all(documento["timestamp"].tzinfo == timezone.utc for documento in documentos)
        )


if __name__ == "__main__":
    unittest.main()
