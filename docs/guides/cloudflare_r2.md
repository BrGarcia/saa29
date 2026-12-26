# Integracao Cloudflare R2

Este documento descreve o uso atual do Cloudflare R2 no SAA29.

> **Nota de 24/12/2026:** revisado contra o código, já com o LC-05 corrigido. O ambiente local usa `STORAGE_BACKEND=local`.
>
> ⚠️ A cópia do banco que está hoje no R2 é antiga. Antes da primeira partida em um servidor novo, siga o [`ROTEIRO_SERVIDOR.md`](../backlog/oficinas/ROTEIRO_SERVIDOR.md).

## 1. O que o R2 cobre hoje

- armazenamento opcional de anexos;
- backup e restore do banco SQLite;
- URLs pre-assinadas para download de arquivos;
- cópia dos manuais, em um pacote `.tar` por manual, pela tela **Atualizar** ou por `python -m scripts.manuais.r2 enviar`. `baixar` traz de volta.

## 2. Componentes Envolvidos

### `app/shared/core/storage.py`

Implementa a abstracao de storage com duas opcoes:

- `LocalStorageService`
- `R2StorageService`

### `scripts/maintenance/r2_manager.py`

Gerencia backup e restore do banco SQLite com o bucket R2.

Comandos:

```bash
python scripts/maintenance/r2_manager.py backup
python scripts/maintenance/r2_manager.py restore --se-ausente   # só se não houver banco no disco
python scripts/maintenance/r2_manager.py restore --substituir   # guarda o atual ao lado e troca
```

### `app/bootstrap/events.py` e `tasks.py`

Com `STORAGE_BACKEND=r2` e `R2_BUCKET_NAME` configurados, cada gravação confirmada agenda um backup para até 120 s depois. Se falhar, tenta de novo em 5 minutos. No encerramento, o que faltar é enviado.

## 3. Variaveis de Ambiente

Configure no `.env`:

```env
STORAGE_BACKEND=r2
R2_ACCOUNT_ID=<account_id>
R2_ACCESS_KEY_ID=<access_key_id>
R2_SECRET_ACCESS_KEY=<secret_access_key>
R2_ENDPOINT=https://<account_id>.r2.cloudflarestorage.com
R2_BUCKET_NAME=saa29-storage
```

Observacoes:

- o nome usado no codigo e `R2_ENDPOINT`, nao `R2_ENDPOINT_URL`;
- se `STORAGE_BACKEND=local`, o sistema salva arquivos na pasta definida em `UPLOAD_DIR`.

## 4. Comportamento do Storage

### Local

- grava arquivos em disco;
- usa a pasta configurada em `UPLOAD_DIR`;
- retorna caminho absoluto para o router ler o arquivo depois.

### R2

- grava objetos no bucket em `anexos/<uuid>.<ext>`;
- gera URL pre-assinada valida por 60 minutos;
- usa `boto3` em thread separada para nao bloquear o event loop.

## 5. Regras de Arquivo

O storage valida:

- extensoes permitidas: `.jpg`, `.jpeg`, `.png`, `.heic`, `.heif`, `.pdf` (fonte única: `app/shared/core/file_validators.py`);
- nomes com `..`, `/` ou `\` sao rejeitados por seguranca.

## 6. Backup do Banco

O arquivo `scripts/maintenance/r2_manager.py` trabalha com o banco SQLite apontado por `DATABASE_URL`.

Fluxo:

1. `backup` copia o banco, confere a cópia, envia para `database/saa29_local.db` no bucket e compara o tamanho recebido. Só então termina sem erro.
2. `restore` baixa o mesmo objeto, confere e só depois troca o arquivo.

Observacao:

- em VPS, o disco é a fonte de verdade e o R2 é a cópia externa, conforme [`merge_main.md`](../methodology/merge_main.md).

## 7. Uso Recomendado

- desenvolvimento local: `STORAGE_BACKEND=local`;
- ambiente com anexos remotos: `STORAGE_BACKEND=r2`;
- banco SQLite em volume: combine R2 com persistencia local do arquivo do banco.

## 8. Checklist de Implantacao

- bucket privado criado;
- credenciais R2 configuradas;
- `STORAGE_BACKEND=r2` definido;
- `UPLOAD_DIR` valido;
- restore testado com um arquivo de banco existente;
- upload e download de anexo validados na aplicacao.
