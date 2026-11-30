# Coleta — Weather Underground

O worker importa os CSVs existentes da estação IIJU2, de Ijuí (RS), e verifica alterações a cada cinco minutos. Os arquivos originais são preservados.

## Atualização automática pela API oficial

A coleta de observações atuais é opcional e requer uma chave válida da API Weather Company/Weather Underground e acesso ao produto/plano que inclui a API Personal Weather Station. Sem a chave, o worker continua funcionando com os CSVs locais; os CSVs históricos, por si só, não recebem atualizações.

Na raiz do repositório, copie `.env.example` para `.env` e preencha `WU_API_KEY` com a chave obtida pelo responsável pelo serviço. Não compartilhe nem versione o arquivo `.env`. Depois, recrie o worker integrado:

```powershell
docker compose -f BD_api_matheus/docker-compose.yml up --build -d importa_weather_underground
```

O worker consulta a observação atual a cada cinco minutos, grava temperatura, umidade, vento e irradiância, e calcula o incremento de precipitação a partir do acumulado diário. O estado desse acumulado é persistido no MongoDB para sobreviver à reinicialização do container. O acesso ao endpoint e a frequência devem respeitar as permissões e limites do plano contratado.

Se `WU_API_KEY` não estiver configurada ou a API rejeitar a chave, o erro é registrado sem incluir a chave nos logs e a importação dos CSVs continua disponível. Não é possível confirmar atualização ao vivo do Weather Underground sem uma chave válida fornecida localmente.

## Testes

Execute os testes unitários sem chamar a API externa:

```powershell
python -m unittest discover -s . -p "test*.py" -v
```
