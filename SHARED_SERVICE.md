# Matriz + Swipe Brain

Preserva main.py e app.py anteriores, sem modificar as regras de classificação.
O servidor combinado monta as rotas M0–M5 na raiz, MCP em /mcp/ e REST Swipe
em /swipe/. Uma falha de banco sinaliza /swipe/health/ready=503 sem derrubar
a Matriz, que não depende de PostgreSQL. O health check do serviço permanece
na rota /health da Matriz. Não criar outro serviço com render.yaml.

Deploy: Python 3.12.16, requirements.txt fixado, warm_tokenizer durante build,
deploy_prepare.py como pre-deploy, uvicorn combined:app como start command.
A migração/carga inicial é explícita no pre-deploy. Após arquivar o inventário,
deploys posteriores preservam alterações nos registros consultáveis.

Custos aprovados: servidor Starter existente US$7/mês; PostgreSQL 256 MB
US$6/mês + 1 GB de storage US$0,30/mês; base US$13,30/mês. Sem autoscaling,
upgrade de workspace, workers ou cron pagos. Embeddings inicialmente desativados.

89 testes Swipe e integração local HTTP aprovados. Sete rotas Matriz comparadas
com respostas do código anterior. Processo compartilhado observado com 85,8 MiB
no smoke test local; isso não substitui medição de carga e memória no Render.

Backup independente: utilitário em swipe_brain/backup_database.py; agendamento
e destino de produção devem ser definidos. Evitar gravar o backup apenas no
filesystem efêmero do serviço. Não expor segredos em logs ou no repositório.
