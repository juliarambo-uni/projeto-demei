# DEMEI · Observatório do Tempo

## Dashboard Python + Streamlit

A implementação Dockerizada do dashboard está em `streamlit_app/` e é escrita em **Python**. Ela consulta a API meteorológica descrita no OpenAPI fornecido e mostra o estado do serviço, estações, variáveis e unidades, última medição, séries temporais, mapa de localizações, cobertura dos dados e downloads CSV. Os nomes dos meses nos gráficos são exibidos em português e em minúsculas, independentemente do idioma do navegador. A tabela de série permite selecionar colunas adicionais, e o CSV acompanha essa seleção. O mapa usa tiles padrão do OpenStreetMap, sem chave de API; requer internet e mantém a atribuição aos colaboradores do OSM.

O `Dockerfile` na raiz constrói uma imagem Python 3.12; o `docker-compose.yml` expõe o Streamlit em `http://localhost:8501`.

### Iniciar com Docker

```bash
cp .env.example .env
# Confira WEATHER_API_BASE_URL no arquivo .env.
docker compose up --build
```

No Windows PowerShell, use `Copy-Item .env.example .env`. Para parar, pressione `Ctrl+C` ou execute `docker compose down` em outro terminal.

Se a API estiver rodando no mesmo computador, a configuração de exemplo usa `http://host.docker.internal:8000`. **Dentro do container, `localhost` aponta para o próprio container.** Se a API estiver em outro servidor, configure o endereço acessível pelo Docker. A API precisa escutar numa interface alcançável pelo container. A conexão é feita em Python no servidor; CORS de navegador não é necessário.

Veja [`streamlit_app/README.md`](streamlit_app/README.md) para instalação sem Docker, campos da API, downloads e testes.

### Testes Python

```bash
cd streamlit_app
python -m unittest discover -s tests -v
```

> O código do Streamlit e da integração meteorológica está em Python. O frontend gerado pelo WebDev em `client/` é legado do protótipo anterior e não é copiado para a imagem Docker. O `Dockerfile` e o Compose são, respectivamente, arquivos de configuração de container e orquestração.
