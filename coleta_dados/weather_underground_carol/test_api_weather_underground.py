import unittest
from datetime import date
from unittest.mock import Mock, patch

from fontes.api_weather_underground import (
    ErroApiWeatherUnderground,
    URL_HISTORICO_HORARIO,
    obter_dados,
)


class WeatherUndergroundApiTests(unittest.TestCase):
    @patch("fontes.api_weather_underground.requests.get")
    def test_consulta_historico_com_estacao_data_e_chave(self, get):
        resposta = Mock(status_code=200)
        resposta.json.return_value = {"observations": [{"obsTimeUtc": "2026-12-06T12:00:00Z"}]}
        get.return_value = resposta

        observacoes = obter_dados(date(2026, 12, 6), api_key="secret-test-key")

        self.assertEqual(len(observacoes), 1)
        args, kwargs = get.call_args
        self.assertEqual(args, (URL_HISTORICO_HORARIO,))
        self.assertEqual(kwargs["params"]["stationId"], "IIJU2")
        self.assertEqual(kwargs["params"]["date"], "20261206")
        self.assertEqual(kwargs["params"]["apiKey"], "secret-test-key")
        self.assertEqual(kwargs["timeout"], 30)

    @patch("fontes.api_weather_underground.requests.get")
    def test_rejeita_json_com_formato_invalido(self, get):
        resposta = Mock(status_code=200)
        resposta.json.return_value = []
        get.return_value = resposta

        with self.assertRaisesRegex(ErroApiWeatherUnderground, "formato inválido"):
            obter_dados(date(2026, 12, 6), api_key="secret-test-key")

    def test_exige_chave_sem_fazer_requisicao(self):
        with patch.dict("os.environ", {}, clear=True):
            with patch("fontes.api_weather_underground.requests.get") as get:
                with self.assertRaisesRegex(ErroApiWeatherUnderground, "WU_API_KEY"):
                    obter_dados(date(2026, 12, 6), api_key="")

        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
