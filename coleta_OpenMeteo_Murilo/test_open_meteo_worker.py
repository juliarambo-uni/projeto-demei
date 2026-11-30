import unittest
from datetime import datetime, time, timedelta, timezone
from unittest.mock import Mock

import open_meteo_worker as worker


class OpenMeteoWorkerTests(unittest.TestCase):
    def test_historical_cursor_query_excludes_live_measurements(self):
        collection = Mock()
        collection.find_one.return_value = None

        worker.periodo_para_coletar(collection)

        query = collection.find_one.call_args.args[0]
        cutoff = query["timestamp"]["$lt"]
        history_end = datetime.now(timezone.utc).date() - timedelta(days=6)
        expected_cutoff = datetime.combine(
            history_end + timedelta(days=1),
            time.min,
            tzinfo=timezone.utc,
        )
        self.assertEqual(cutoff, expected_cutoff)

    def test_current_measurements_skip_future_and_missing_values(self):
        timestamp = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        package = {
            "dados_brutos": {
                "current": {
                    "time": timestamp.isoformat(),
                    "temperature_2m": 22.0,
                    "relative_humidity_2m": 60,
                    "precipitation": None,
                    "wind_speed_10m": 3.2,
                    "wind_direction_10m": 180,
                    "shortwave_radiation": 450,
                }
            }
        }

        operations = worker.preparar_operacoes_atuais(
            package,
            timestamp + timedelta(minutes=1),
        )

        self.assertEqual(len(operations), 5)
        self.assertTrue(
            all(operation._filter["timestamp"] == timestamp for operation in operations)
        )
        self.assertTrue(
            all(operation._doc["$set"]["tipo_dado"] == "estimado" for operation in operations)
        )

    def test_current_measurements_reject_future_timestamps(self):
        timestamp = datetime.now(timezone.utc) + timedelta(minutes=15)
        package = {"dados_brutos": {"current": {"time": timestamp.isoformat(), "temperature_2m": 25}}}

        operations = worker.preparar_operacoes_atuais(
            package,
            datetime.now(timezone.utc),
        )

        self.assertEqual(operations, [])


if __name__ == "__main__":
    unittest.main()
