import unittest

import pandas as pd

from chart_utils import available_series_columns, month_axis_settings


class ChartUtilsTests(unittest.TestCase):
    def test_month_ticks_use_consistent_lowercase_portuguese_abbreviations(self):
        timestamps = pd.date_range("2026-01-01", periods=12, freq="MS")

        settings = month_axis_settings(timestamps)

        self.assertEqual(
            settings["ticktext"],
            ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"],
        )
        self.assertIn("ago", settings["ticktext"])
        self.assertNotIn("Aug", settings["ticktext"])
        self.assertNotIn("grande", settings["ticktext"])

    def test_month_ticks_include_year_when_range_crosses_years(self):
        timestamps = pd.to_datetime(["2025-11-01", "2025-12-01", "2026-01-01"])

        settings = month_axis_settings(timestamps)

        self.assertEqual(settings["ticktext"], ["nov/2025", "dez/2025", "jan/2026"])

    def test_short_range_uses_numeric_dates_without_browser_month_names(self):
        timestamps = pd.to_datetime(["2026-08-01", "2026-08-15"])

        settings = month_axis_settings(timestamps)

        self.assertEqual(settings, {"tickformat": "%d/%m"})

    def test_all_additional_measurement_columns_are_selectable(self):
        columns = ["timestamp", "valor", "media", "minimo", "maximo", "soma", "quantidade", "unidade", "fonte", "tipo_dado", "estacao", "variavel"]

        selectable = available_series_columns(columns)

        self.assertIn("minimo", selectable)
        self.assertIn("maximo", selectable)
        self.assertIn("soma", selectable)
        self.assertIn("media", selectable)
        self.assertNotIn("estacao", selectable)
        self.assertNotIn("variavel", selectable)


if __name__ == "__main__":
    unittest.main()
