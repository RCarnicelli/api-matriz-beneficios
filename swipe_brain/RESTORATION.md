# Restauração do Swipe Brain — 05/12/2026

Base: `277e6c9b554a108236bf4023380c4ef871ab4baf`, branch `mcp-upgrade`.
Esta versão foi preparada e testada localmente. Não foi publicada no Render.

## Dados

`restoration_inventory.json` preserva 42 IDs e a proveniência. O importador
insere 38 registros consultáveis em `swipes` e arquiva os 42 payloads em
`restoration_records`. Quatro sem título/categoria suficientes ficam somente
nesse arquivo de recuperação. Seis registros consultáveis são parciais e
exibem `recovery_status=parcial_com_fonte`; seus campos ausentes não são
inventados. A base contém templates, orientação, frameworks, peças reais e
uma coleção; os tipos são preservados, sem promover estruturas a anúncios.

Os vetores não foram recuperados. Todos os registros inseridos ficam sem
vetor e com `embedding_dirty=true`. Datas/hashes históricos permanecem apenas
no payload arquivado. Até a reindexação, a busca semântica retorna nenhum
candidato elegível; isso não significa que o repertório consultável esteja
vazio. Buscas tradicionais e navegação funcionam antes da reindexação.

## Preparação e carga

Python 3.12.16. Instalar `requirements.txt` em ambiente virtual. Configurar
`DATABASE_URL` pelo mecanismo de segredos do ambiente, sem colocar credenciais
no código ou no terminal compartilhado. Definir `TIKTOKEN_CACHE_DIR` em uma
pasta gravável e executar `python warm_tokenizer.py` durante o build.

1. Executar `python init_db.py` como migração explícita. Não roda no startup.
2. Conferir o plano offline:
   `python restore_inventory.py restoration_inventory.json`.
3. Conferir identidade do banco e executar a carga explícita:
   `python restore_inventory.py restoration_inventory.json --apply --target-database swipe_brain`.
4. Conferir 38 registros consultáveis e 42 payloads arquivados.
5. Iniciar `uvicorn asgi:app --host 0.0.0.0 --port "$PORT"`.
6. Validar `/health/ready`, MCP initialize/tools/list e as cinco ferramentas.

O importador não executa crawling, classificação ou embeddings. Repetir a
mesma carga não duplica nem altera dados. Qualquer registro existente com
conteúdo divergente aborta toda a transação. Não o usar para forçar a
substituição de registros alterados após a recuperação.

## Operação

- `/health/live`: processo HTTP vivo. `/health/ready`: schema consultável no banco.
- `/init-db` e `/seed-db`: somente POST, exigem `SWIPE_ADMIN_ENABLED=1` e um
  `SWIPE_ADMIN_TOKEN` de pelo menos 32 caracteres. Permanecem desativados na
  configuração proposta; preferir CLI para administração.
- `/coletar-swipes`: somente POST, exige as mesmas permissões da ingestão.
- Ingestão: `SWIPE_INGESTION_ENABLED=0` na proposta inicial.
- Taxonomia administrativa: `SWIPE_TAXONOMY_ENABLED=0` na proposta inicial.
- Embeddings: chamadas externas exigem `SWIPE_EMBEDDING_ENABLED=1` além dos
  controles existentes. A proposta usa `0`; não inserir chave OpenAI para
  testes locais. Reindexação paga exige aprovação separada e credencial.
- Backfill permanece limitado a 25 registros por execução; uma carga de 38
  requer pelo menos dois lotes. Apresentar plano dry-run antes de habilitar.
- Documentos `POSTGRES_MCP.md` e `SEMANTIC.md` contêm narrativa histórica.
  Para a política de busca, prevalece `SEARCH_POLICY.md`: referências reais
  por padrão, filtros AND e flexibilização explícita.

## Backup

Com `pg_dump` da mesma versão principal ou mais recente que o servidor:
`python backup_database.py /caminho/fora-do-servidor/swipe-brain.dump`.
O arquivo é criado com permissão 0600; arquivo existente não é sobrescrito.
Credenciais vão por ambiente libpq, sem aparecer em argumentos do processo.
Destino deve estar fora do filesystem efêmero do serviço. O script é uma
ferramenta de exportação, não um agendamento de backup já configurado.

Manter recuperação do provedor e exportação independente periódica, com
retenção definida. A validação local restaurou o dump em outro banco e
comparou integralmente `swipes` e `restoration_records`. Em produção, repetir
o teste com um destino isolado e nunca apontar pg_restore para o banco ativo.

## Render e custo proposto

O `render.yaml` é uma proposta, não uma implantação aplicada. Região Virginia
para acompanhar o serviço existente, web `0.5c-512mb` (US$7/mês), PostgreSQL
`0.1c-256mb` (US$6/mês) e 1 GB (US$0,30/mês): US$13,30/mês de base, antes de
impostos/câmbio e eventuais excedentes. Não há autoscaling de storage. Não
confundir plano pago de recursos com plano do workspace.

Verificar associação do serviço existente antes de aplicar o Blueprint para
evitar duplicar o serviço. O auto-deploy está proposto como desativado.
Não aplicar antes de revisar custo, secrets e commit remoto. A API MCP atual
não foi alterada e o endpoint antigo permanece o mesmo até a publicação.

O esquema JSON oficial aceitou a proposta. A CLI Render não está instalada;
validação remota da plataforma e associação de recursos continuam pendentes.

## Verificação

89 testes unitários/regressão passaram no ambiente isolado, com tokenizer
disponível e sem chamadas pagas. Testes de integração usam PostgreSQL 16.2 e
pgvector 0.6.2 locais, migração repetida, importação idempotente, conflito de
registro e destino errado, REST HTTP, MCP HTTP e dump/restore. Esses resultados
não substituem a validação final na versão PostgreSQL/pgvector do Render.

## Uso pelo plugin

Manter a identidade do Swipe Brain e seu endpoint sempre que possível. Usar
o briefing já fornecido; menu de categorias é opcional. Apresentar ID, título,
fonte, tipo, estado de recuperação e adequação/limitações antes de adaptar.
Templates não são anúncios reais; similaridade não é eficácia comercial.
Na indisponibilidade, informar a falha; na ausência de candidatos, informar
a limitação da busca. Não afirmar que toda a base foi examinada por um top-k.
Conhecimento privado das marcas permanece separado do repertório compartilhado.
