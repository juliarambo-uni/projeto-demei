import os
import unittest
from unittest.mock import Mock, patch

from fontes import api_weather_underground as api


class WeatherUndergroundApiTests(unittest.TestCase):
    def test_requires_api_key_without_making_request(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(api.requests, "get") as get:
            with self.assertRaisesRegex(api.WeatherUndergroundError, "WU_API_KEY"):
                api.obter_dados()
        get.assert_not_called()

    def test_normalizes_current_observation_to_metric_values(self):
        response = Mock(ok=True, status_code=200)
        response.json.return_value = {
            "observations": [
                {
                    "obsTimeUtc": "2026-11-29T18:30:00Z",
                    "humidity": 64,
                    "solarRadiation": 512.7,
                    "metric": {
                        "temp": 21.4,
                        "windSpeed": 3.6,
                        "precipTotal": 1.2,
                    },
                }
            ]
        }
        with patch.dict(os.environ, {"WU_API_KEY": "test-key"}), patch.object(
            api.requests, "get", return_value=response
        ) as get:
            observations = api.obter_dados()

        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0]["timestamp"].isoformat(), "2026-11-29T18:30:00+00:00")
        self.assertEqual(observations[0]["temperatura"], 21.4)
        self.assertEqual(observations[0]["umidade_relativa"], 64.0)
        self.assertEqual(observations[0]["velocidade_vento"], 3.6)
        self.assertEqual(observations[0]["irradiancia"], 512.7)
        self.assertEqual(observations[0]["precipitacao_acumulada"], 1.2)
        self.assertEqual(get.call_args.kwargs["params"]["units"], "m")
        self.assertEqual(get.call_args.kwargs["params"]["apiKey"], "test-key")
        self.assertEqual(get.call_args.kwargs["timeout"], api.TIMEOUT_SEGUNDOS)

    def test_authentication_error_does_not_expose_api_key(self):
        response = Mock(ok=False, status_code=401)
        with patch.dict(os.environ, {"WU_API_KEY": "secret-value"}), patch.object(
            api.requests, "get", return_value=response
        ):
            with self.assertRaises(api.WeatherUndergroundError) as raised:
                api.obter_dados()
        self.assertNotIn("secret-value", str(raised.exception))
        self.assertIn("HTTP 401", str(raised.exception))

    def test_invalid_observation_timestamp_is_reported(self):
        response = Mock(ok=True, status_code=200)
        response.json.return_value = {
            "observations": [
                {
                    "obsTimeUtc": "not-a-time",
                    "metric": {"temp": 20},
                }
            ]
        }
        with patch.dict(os.environ, {"WU_API_KEY": "test-key"}), patch.object(
            api.requests, "get", return_value=response
        ):
            with self.assertRaisesRegex(api.WeatherUndergroundError, "horário inválido"):
                api.obter_dados()


if __name__ == "__main__":
    unittest.main()
