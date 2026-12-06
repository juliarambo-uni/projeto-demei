# Worker de coleta do GAIC

O coletor anterior só era executado manualmente e salvava JSON localmente. O
worker abaixo roda continuamente, consulta a LI-COR Cloud a cada cinco minutos
e grava as medições no mesmo MongoDB consumido pela API. A chave composta de
estação, horário, variável e fonte é atualizada por upsert, sem duplicar dados.

## Deploy

Crie um serviço de worker separado na hospedagem, usando `coleta_gaic/Dockerfile`
como Dockerfile. Configure estas variáveis no ambiente do serviço:

- `GAIC_TOKEN`: token da API LI-COR Cloud.
- `GAIC_LOGGER_SN`: número de série do logger.
- `MONGO_URI`: URI do mesmo MongoDB usado pela API.
- `MONGO_DB`: nome do banco (opcional; padrão `demei`).

O container inicia o worker diretamente e deve usar política de reinício
automático. Não é preciso expor portas. Configure as variáveis secretas no painel
da hospedagem; não as grave no repositório.

Para executar localmente, com Docker Compose:

```powershell
Set-Location coleta_gaic
$env:GAIC_TOKEN = "seu-token"
$env:GAIC_LOGGER_SN = "numero-do-logger"
$env:MONGO_URI = "mongodb://host.docker.internal:27017"
docker compose up --build -d
docker compose logs -f gaic-worker
```

Esse endereço pressupõe um MongoDB rodando no próprio computador. Se usar
MongoDB Atlas ou outro servidor, informe o mesmo `MONGO_URI` configurado na API.

O primeiro ciclo busca as últimas 24 horas. Nos ciclos seguintes, o worker
continua a partir da última medição gravada, com 15 minutos de sobreposição para
cobrir atrasos e corrigir lacunas. A recuperação retroativa é limitada a 30
dias por ciclo. O intervalo, o limite de recuperação, a sobreposição e o tempo
de nova tentativa podem ser ajustados pelas variáveis `GAIC_INTERVAL_SECONDS`,
`GAIC_MAX_BACKFILL_DAYS`, `GAIC_OVERLAP_MINUTES` e `GAIC_RETRY_SECONDS`.

Depois do deploy, confirme nos logs a mensagem `GAIC sincronizado` e consulte
`/medicoes/ultima?estacao=gaic_unijui_sede&variavel=temperatura` na API.
