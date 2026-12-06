# Coleta Weather Underground

Os CSVs existentes são um histórico baixado manualmente da estação IIJU2, de
Ijuí (RS), entre 1º e 8 de outubro de 2026. Para continuar a atualização
automática, o projeto agora consulta o endpoint oficial de histórico horário da
API da The Weather Company e grava as medições no mesmo MongoDB da API DEMEI.

## Configuração da chave e deploy

Cadastre a chave oficial como segredo do GitHub Actions, sem colocá-la no
repositório:

- `WU_API_KEY`: chave do produto PWS Historical.
- `MONGO_URI`: mesma URI usada pelos demais workers.
- `MONGO_DB`: opcional; padrão `demei`.

Depois de enviar o workflow para o branch padrão, ele executará a sincronização
de hora em hora. Também pode ser iniciado manualmente em
**GitHub → Actions → Coleta automática Weather Underground → Run workflow**.
Na primeira execução, busca até 60 dias; nas próximas, busca desde o último dia
gravado com um dia de sobreposição para corrigir lacunas.

O workflow usa a rota oficial `PWS Historical` (`/v2/pws/history/hourly`) e
requer que esse produto esteja habilitado para a chave. Se a conta não tiver
permissão, a execução falhará explicitamente com o status HTTP devolvido pela
API.

O worker CSV existente continua disponível para importar arquivos manuais. Os
novos dados vindos da API são gravados diretamente no MongoDB por upsert; não é
necessário gerar ou commitar novos CSVs no repositório.
