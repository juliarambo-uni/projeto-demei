import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from gaic_worker import preparar_documentos, periodo_para_coletar


class MedicoesFalsas:
    def __init__(self, timestamp=None):
        self.timestamp = timestamp

    def find_one(self, *_args, **_kwargs):
        return {"timestamp": self.timestamp} if self.timestamp else None


class GaicWorkerTests(unittest.TestCase):
    def test_primeira_coleta_busca_janela_inicial(self):
        agora = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
        with patch("gaic_worker.INITIAL_LOOKBACK_HOURS", 24):
            periodo = periodo_para_coletar(MedicoesFalsas(), agora)

        self.assertEqual(periodo, (agora - timedelta(hours=24), agora))

    def test_coleta_reinicia_com_sobreposicao_a_partir_do_ultimo_dado(self):
        agora = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
        ultima = agora - timedelta(hours=2)
        with patch("gaic_worker.OVERLAP_MINUTES", 15):
            periodo = periodo_para_coletar(MedicoesFalsas(ultima), agora)

        self.assertEqual(periodo, (ultima - timedelta(minutes=15), agora))

    def test_coleta_limita_recuperacao_a_janela_maxima(self):
        agora = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
        ultima = agora - timedelta(days=60)
        with (
            patch("gaic_worker.OVERLAP_MINUTES", 15),
            patch("gaic_worker.MAX_BACKFILL_DAYS", 30),
        ):
            periodo = periodo_para_coletar(MedicoesFalsas(ultima), agora)

        self.assertEqual(periodo, (agora - timedelta(days=30), agora))

    def test_prepara_medicoes_idempotentes_com_unidades_padronizadas(self):
        resultado = {
            "leituras": [
                {
                    "data_hora_utc": "2026-12-06T12:00:00Z",
                    "temperatura": 21.5,
                    "radiacao_solar": None,
                    "radiacao_solar_media": 345,
                    "umidade_relativa": float("nan"),
                }
            ]
        }

        documentos = preparar_documentos(resultado)

        self.assertEqual(
            [(d["variavel"], d["valor"], d["unidade"]) for d in documentos],
            [("irradiancia", 345.0, "W/m²"), ("temperatura", 21.5, "°C")],
        )
        self.assertTrue(all(d["timestamp"].tzinfo == timezone.utc for d in documentos))


if __name__ == "__main__":
    unittest.main()
