import logging

from gaic_coletor import obter_dados_gaic

logging.basicConfig(
	level=logging.INFO,
	format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

resultado = obter_dados_gaic(horas=24)
leituras = resultado["leituras"]   # lista, uma por horário
atual = leituras[-1]               # a mais recente
print(atual["temperatura"])