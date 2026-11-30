import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import worker_csv


class WeatherUndergroundWorkerTests(unittest.TestCase):
    def test_precipitation_increment_handles_rollover_and_duplicate_timestamps(self):
        state = {}
        first = datetime(2026, 11, 29, 15, tzinfo=timezone.utc)
        next_reading = first + timedelta(minutes=5)
        next_local_day = datetime(2026, 11, 30, 3, tzinfo=timezone.utc)

        self.assertIsNone(worker_csv.incremento_precipitacao(first, 1.0, state))
        self.assertAlmostEqual(worker_csv.incremento_precipitacao(next_reading, 1.4, state), 0.4)
        self.assertIsNone(worker_csv.incremento_precipitacao(next_reading, 1.6, state))
        self.assertEqual(worker_csv.incremento_precipitacao(next_local_day, 0.2, state), 0.2)

    def test_import_persists_precipitation_baseline_after_successful_write(self):
        timestamp = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        previous_timestamp = timestamp - timedelta(minutes=5)
        day = timestamp.astimezone(worker_csv.FUSO_LOCAL).date().isoformat()
        state = {
            "dia": day,
            "total": 1.0,
            "timestamp": previous_timestamp,
        }
        reading = {
            "timestamp": timestamp,
            "temperatura": 20.0,
            "umidade_relativa": 70.0,
            "velocidade_vento": 2.0,
            "irradiancia": 400.0,
            "precipitacao_acumulada": 1.5,
        }
        measurements = Mock()
        measurements.bulk_write.return_value = Mock(upserted_count=5, modified_count=0)
        state_collection = Mock()

        with patch.object(worker_csv, "obter_dados", return_value=[reading]):
            worker_csv.importar_api(measurements, state, state_collection)

        operations = measurements.bulk_write.call_args.args[0]
        rain_operation = next(
            operation for operation in operations
            if operation._filter["variavel"] == "precipitacao"
        )
        self.assertEqual(rain_operation._doc["$set"]["valor"], 0.5)
        self.assertEqual(state["total"], 1.5)
        state_collection.update_one.assert_called_once()
        self.assertEqual(
            state_collection.update_one.call_args.args[1]["$set"]["total"],
            1.5,
        )

    def test_precipitation_state_can_be_restored_from_mongodb(self):
        timestamp = datetime(2026, 11, 29, 18, tzinfo=timezone.utc)
        collection = Mock()
        collection.find_one.return_value = {
            "_id": worker_csv.ID_ESTADO_PRECIPITACAO,
            "dia": "2026-11-29",
            "total": 2.3,
            "timestamp": timestamp,
        }

        restored = worker_csv.carregar_estado_precipitacao(collection)

        self.assertEqual(restored["dia"], "2026-11-29")
        self.assertEqual(restored["total"], 2.3)
        self.assertEqual(restored["timestamp"], timestamp)

    def test_future_observations_are_not_converted_to_measurements(self):
        future = datetime.now(timezone.utc) + timedelta(days=1)
        operations = worker_csv.preparar_operacoes_api(
            [{"timestamp": future, "temperatura": 20.0}],
            {},
        )
        self.assertEqual(operations, [])


if __name__ == "__main__":
    unittest.main()
