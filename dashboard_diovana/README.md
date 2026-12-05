# DEMEI · Dashboard meteorológico em Python

Aplicação feita em **Python + Streamlit**, preparada para execução em Docker. Consulta a API DEMEI em tempo de execução; não inclui medições fictícias nem precisa de uma chave para a API descrita pelo OpenAPI fornecido.

A interface apresenta o estado do serviço, estações ativas, variáveis e unidades, cobertura do banco, última medição, série temporal com filtros, mapa interativo e downloads CSV da série, da última leitura, da cobertura e das localizações das estações. O fundo do mapa usa tiles padrão do OpenStreetMap, sem chave de API, com atribuição visível aos colaboradores do OSM; os tiles requerem internet e são carregados conforme a visualização interativa.

O painel usa rótulos em linguagem simples, texto com contraste reforçado, fonte maior e indicação visível de foco do teclado. O gráfico tem uma descrição textual, e os nomes das estações também aparecem fora do mapa. As configurações técnicas ficam recolhidas na barra lateral; as opções avançadas da tabela, detalhes da leitura e informações do histórico também ficam em áreas expansíveis para manter a consulta principal objetiva. Tabelas largas podem ser percorridas com as setas do teclado. As barras de ferramentas em inglês do gráfico e das tabelas ficam ocultas; os comandos necessários para personalizar e baixar dados permanecem disponíveis em português.

O painel atualiza automaticamente a cada cinco minutos; a pessoa usuária pode pausar essa atualização no controle **Atualização automática** ou atualizar manualmente. A medida mais recente mostra há quanto tempo foi registrada e exibe um aviso em tom de atenção quando tem mais de três horas; atualizar o painel não cria medições novas, que dependem da disponibilidade e da frequência de coleta de cada fonte.

## Executar com Docker Compose

1. Instale e inicie o Docker Desktop (Windows/macOS) ou Docker Engine com o plugin Docker Compose (Linux).
2. No diretório `dashboard_diovana`, copie `.env.example` para `.env`.
3. Nesse diretório, execute:

   ```bash
   docker compose up --build
   ```

4. Abra [http://localhost:8501](http://localhost:8501).

Se a API estiver rodando no mesmo computador que o Docker, use no `.env`:

```env
WEATHER_API_BASE_URL=http://host.docker.internal:8000
DASHBOARD_PORT=8501
```

**Dentro do container, `localhost:8000` aponta para o próprio container**, não para o computador. O Compose adiciona `host.docker.internal` para alcançar a máquina host; isso funciona nas versões atuais de Docker Desktop e Docker Engine. Se a API estiver em outra máquina, use um endereço HTTP/HTTPS acessível pelo container. Se API e dashboard estiverem em containers na mesma rede Compose, informe o nome do serviço, por exemplo `http://api:8000`.

O Streamlit faz as requisições de dados pelo servidor Python. Portanto, não é preciso habilitar CORS para a origem do navegador. A rede do container, porém, precisa alcançar a API, e o servidor meteorológico precisa escutar em uma interface acessível, não somente dentro de outro container.

A porta local pode ser alterada por `DASHBOARD_PORT` no arquivo `.env`.

## Gráficos e tamanho das consultas

Os controles filtram estação, variável, período e intervalo (`hora`, `dia` ou `mês`). As séries usam `/medicoes/agregado` por padrão. Só uma série horária com até dois dias tenta `/medicoes`, limitada a 5.000 registros. Se a resposta informar mais registros que esse limite, a aplicação troca para `/medicoes/agregado`. Assim, a interface não tenta carregar um ano inteiro de medições brutas.

O gráfico usa valor/média e, quando retornados pela API, desenha a faixa de mínimo e máximo. Os meses aparecem em português, com abreviações em minúsculas. Em **Personalizar tabela e baixar dados**, escolha as informações que deseja exibir; o CSV contém as mesmas colunas selecionadas na tabela. Os arquivos CSV são codificados em UTF-8 com BOM e separados por `;` para facilitar a abertura no Excel configurado para português (Brasil).

## Executar sem Docker (opcional)

Requer Python 3.12+.

```bash
cd dashboard_diovana
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
# Linux/macOS: substitua pelo endereço alcançável da API.
export WEATHER_API_BASE_URL=http://localhost:8000
streamlit run app.py
```

Ao executar sem Docker, configure `WEATHER_API_BASE_URL` no ambiente do processo ou informe a URL base no campo da barra lateral.

## Testes

Os testes unitários não chamam a API nem usam medições simuladas como dados do dashboard:

```bash
cd dashboard_diovana
python -m unittest discover -s . -p "test*.py" -v
```

## Arquivos

- `app.py`: interface Streamlit, visualizações Plotly, tabela, mapa Folium e downloads.
- `chart_utils.py`: abreviações dos meses em português e seleção de colunas de série.
- `weather_api.py`: cliente HTTP, normalização do OpenAPI e regras de consulta/exportação.
- `requirements.txt`: dependências Python.
- `Dockerfile` e `docker-compose.yml`: imagem Python e execução isolada do dashboard.
- `config.toml`: tema e parâmetros do Streamlit.
- `test_chart_utils.py` e `test_weather_api.py`: testes unitários sem acesso externo.

Para executar API, MongoDB, coletores e dashboard juntos, use o Compose de
`BD_api_matheus` a partir da raiz do repositório:

```bash
docker compose -f BD_api_matheus/docker-compose.yml up --build
```

Esse Compose cadastra as estações do arquivo `BD_api_matheus/estacoes.csv`
antes de iniciar a API e configura o dashboard para consultar `http://api:8000`.
