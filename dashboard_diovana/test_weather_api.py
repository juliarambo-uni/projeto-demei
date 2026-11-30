import unittest
from datetime import date, datetime, timedelta, timezone

import pandas as pd
from unittest.mock import patch

from weather_api import (
    csv_bytes,
    date_range_to_api,
    normalize_coverage,
    normalize_measurements,
    normalize_stations,
    normalize_variables,
    should_use_raw_measurements,
    load_time_series,
    measurement_freshness,
    validate_base_url,
)


class WeatherApiTests(unittest.TestCase):
    def test_validate_base_url_accepts_api_root(self):
        self.assertEqual(validate_base_url(" https://api.example.org/ "), "https://api.example.org")

    def test_validate_base_url_rejects_docs_endpoint(self):
        with self.assertRaisesRegex(ValueError, "/docs"):
            validate_base_url("http://api.example.org/docs")

    def test_normalize_stations_filters_inactive_and_reads_coordinates(self):
        stations = normalize_stations(
            [
                {"estacao": "ativa_1", "nome": "Estação A", "latitude": -28.38, "longitude": -53.92, "ativa": True},
                {"estacao": "inativa", "nome": "Estação B", "latitude": -28.39, "longitude": -53.91, "ativa": False},
            ]
        )
        self.assertEqual(len(stations), 1)
        self.assertEqual(stations[0]["estacao"], "ativa_1")
        self.assertEqual(stations[0]["latitude"], -28.38)

    def test_normalize_variables_supports_string_and_object_entries(self):
        variables = normalize_variables(
            [
                {"variavel": "temperatura", "nome": "Temperatura do ar", "unidade": "°C"},
                "precipitacao",
            ]
        )
        self.assertEqual(variables[0], {"name": "temperatura", "label": "Temperatura do ar", "unit": "°C"})
        self.assertEqual(variables[1]["name"], "precipitacao")

    def test_normalize_coverage_preserves_openapi_metadata(self):
        coverage = normalize_coverage(
            [{"estacao": "s1", "variavel": "temperatura", "inicio": "2026-01-01", "fim": "2026-01-31", "quantidade": 31, "fonte_preferida": "GAIC"}]
        )
        self.assertEqual(coverage.iloc[0]["estacao"], "s1")
        self.assertEqual(coverage.iloc[0]["registros"], 31)
        self.assertEqual(coverage.iloc[0]["API: fonte_preferida"], "GAIC")

    def test_aggregate_mean_becomes_chart_value_and_keeps_min_max(self):
        frame = normalize_measurements(
            {"dados": [{"timestamp": "2026-11-01T12:00:00-03:00", "media": 21.5, "minimo": 18.0, "maximo": 25.0, "soma": 129.0, "quantidade": 6}]}
        )
        self.assertEqual(frame.iloc[0]["valor"], 21.5)
        self.assertEqual(frame.iloc[0]["media"], 21.5)
        self.assertEqual(frame.iloc[0]["minimo"], 18.0)
        self.assertEqual(frame.iloc[0]["maximo"], 25.0)
        self.assertEqual(frame.iloc[0]["timestamp"].utcoffset().total_seconds(), -10_800)

    def test_raw_query_is_limited_to_short_hourly_windows(self):
        self.assertTrue(should_use_raw_measurements(date(2026, 11, 1), date(2026, 11, 2), "hora"))
        self.assertFalse(should_use_raw_measurements(date(2026, 11, 1), date(2026, 11, 3), "hora"))
        self.assertFalse(should_use_raw_measurements(date(2026, 11, 1), date(2026, 11, 1), "dia"))

    @patch("weather_api.get_json")
    def test_long_period_uses_aggregate_endpoint(self, get_json):
        get_json.return_value = {
            "estacao": "s1",
            "variavel": "temperatura",
            "unidade": "°C",
            "intervalo": "mes",
            "dados": [{"timestamp": "2026-01-01T00:00:00-03:00", "media": 22.0, "minimo": 18.0, "maximo": 25.0, "soma": 22.0, "quantidade": 1}],
        }
        frame, strategy, total = load_time_series(
            "http://api.example.org", "s1", "temperatura", date(2026, 1, 1), date(2026, 12, 31), "mes"
        )
        self.assertEqual(get_json.call_args.args[1], "/medicoes/agregado")
        self.assertIn("Agregação", strategy)
        self.assertIsNone(total)
        self.assertEqual(frame.iloc[0]["media"], 22.0)

    @patch("weather_api.get_json")
    def test_dense_short_raw_query_falls_back_to_aggregate(self, get_json):
        get_json.side_effect = [
            {"total": 5_001, "dados": []},
            {
                "dados": [{"timestamp": "2026-11-01T12:00:00-03:00", "media": 20.0, "minimo": 17.0, "maximo": 24.0, "soma": 20.0, "quantidade": 1}]
            },
        ]
        frame, strategy, total = load_time_series(
            "http://api.example.org", "s1", "temperatura", date(2026, 11, 1), date(2026, 11, 2), "hora"
        )
        self.assertEqual(get_json.call_args_list[0].args[1], "/medicoes")
        self.assertEqual(get_json.call_args_list[1].args[1], "/medicoes/agregado")
        self.assertEqual(total, 5_001)
        self.assertIn("excedeu 5.000", strategy)
        self.assertEqual(frame.iloc[0]["valor"], 20.0)

    def test_date_range_uses_fixed_utc_minus_three(self):
        start, end = date_range_to_api(date(2026, 11, 3), date(2026, 11, 3))
        self.assertTrue(start.endswith("-03:00"))
        self.assertEqual(end, "2026-11-03T23:59:59-03:00")

    def test_measurement_freshness_uses_three_hour_threshold(self):
        now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        fresh = measurement_freshness("2026-01-01T09:00:00Z", now)
        stale = measurement_freshness("2026-01-01T08:59:00Z", now)
        self.assertEqual(fresh, ("Atualizada há 3 h", True))
        self.assertEqual(stale, ("Atualizada há 3 h 1 min", False))

    def test_measurement_freshness_reports_invalid_and_future_timestamps(self):
        now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
        self.assertEqual(
            measurement_freshness("not a timestamp", now),
            ("Horário da medição indisponível", None),
        )
        self.assertEqual(
            measurement_freshness("2026-01-01T12:01:00Z", now),
            ("Horário da medição no futuro; verifique a fonte", False),
        )

    def test_csv_download_has_excel_bom_and_semicolon_separator(self):
        content = csv_bytes(pd.DataFrame([{"valor": 1.5, "estacao": "Ijuí"}]))
        self.assertTrue(content.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"valor;estacao", content)


if __name__ == "__main__":
    unittest.main()
