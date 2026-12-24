# LC-16 · `.env.example` com valores diferentes dos reais

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
O modelo de configuração sugeria sessão de 480 minutos (o padrão é 15), anexo de 10 MB (o padrão é 0,5), a pasta `uploads` (o padrão é `var/uploads`) e PostgreSQL, que a RN-14 proíbe.

## Solução
O arquivo foi alinhado aos padrões da aplicação, sem a opção de PostgreSQL e com a nova variável `APP_TIMEZONE`.

**O `.env` de cada máquina não foi alterado.** Quem o criou a partir do modelo antigo continua com os valores antigos. Antes de trocar `UPLOAD_DIR`, é preciso mover os arquivos já enviados para a pasta nova.

## Verificação
`tests/unit/test_core_base.py`: compara o modelo com os padrões e recusa variável desconhecida.
