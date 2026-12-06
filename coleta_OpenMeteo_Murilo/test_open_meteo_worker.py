import sys
import unittest
from unittest.mock import MagicMock, patch

import open_meteo_worker


class OpenMeteoWorkerTests(unittest.TestCase):
    @patch("open_meteo_worker.coletar_e_gravar")
    @patch("open_meteo_worker.garantir_indices")
    @patch("open_meteo_worker.MongoClient")
    @patch.object(sys, "argv", ["open_meteo_worker.py", "--once"])
    def test_once_coleta_uma_vez_e_fecha_conexao(
        self, mongo_client, garantir_indices, coletar_e_gravar
    ):
        cliente = MagicMock()
        mongo_client.return_value = cliente

        open_meteo_worker.main()

        garantir_indices.assert_called_once_with(cliente["demei"])
        coletar_e_gravar.assert_called_once_with(cliente["demei"]["medicoes"])
        cliente.close.assert_called_once_with()

    @patch("open_meteo_worker.coletar_e_gravar", side_effect=RuntimeError("falhou"))
    @patch("open_meteo_worker.garantir_indices")
    @patch("open_meteo_worker.MongoClient")
    def test_once_propaga_falha_e_fecha_conexao(
        self, mongo_client, garantir_indices, coletar_e_gravar
    ):
        cliente = MagicMock()
        mongo_client.return_value = cliente

        with self.assertRaisesRegex(RuntimeError, "falhou"):
            open_meteo_worker.main(once=True)

        coletar_e_gravar.assert_called_once()
        cliente.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
