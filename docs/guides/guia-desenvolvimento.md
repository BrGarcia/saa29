# Guia de Desenvolvimento - SAA29

> **Sincronizado com o código em 24/12/2026.** Defeitos conhecidos: [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).

## 1. Ambiente de Desenvolvimento

### Requisitos

- Python 3.12 (versão do CI) ou superior
- Git 2.x
- SQLite, já incluído no Python

### Setup rápido

```bash
git clone <repo>
cd SAA29
python -m venv .venv

# Windows
.venv\Scripts\activate

pip install -r requirements-dev.txt
copy .env.example .env

# Cria ou atualiza o schema do banco apontado por DATABASE_URL
python -m alembic upgrade head

# Administrador, frota padrão e catálogos básicos. Só cria o que falta
python scripts/db/init_db.py

# Dados de teste. Somente em banco novo ou cópia descartável
python scripts/seed/seed.py

# Executa a aplicação em http://localhost:8000
python scripts/run_app.py
```

## 2. Scripts do repositório

| Script | Uso |
|---|---|
| `scripts/run_app.py` | Sobe a aplicação local |
| `scripts/init_local.py` | **Apaga** o banco e o recria com dados de teste. Pede confirmação |
| `scripts/db/init_db.py` | Cria o administrador, a frota e os catálogos básicos que faltarem |
| `scripts/seed/seed.py` | Entrada única da carga inicial; chama os `seed_*.py` |
| `scripts/maintenance/r2_manager.py` | Backup e restauração do banco no R2 |
| `scripts/maintenance/limpar_dados_producao.py` | Apaga panes e inspeções de teste antes de o sistema entrar em uso. Copia o banco e pede confirmação |
| `scripts/maintenance/reset_admin.py` | Redefine a senha do administrador indicado, desfaz o bloqueio e encerra as sessões |
| `scripts/maintenance/sanear_identificadores_equipamentos.py` | Normaliza identificadores de equipamentos |
| `python -m scripts.oficinas.banco_teste` | Cria o banco de teste das duas oficinas, uma cópia com contas fictícias. Abra com `run_app.py --teste` |
| `python -m scripts.oficinas.carga` | Carga inicial de uma oficina, pelas planilhas. Copia o banco e pede confirmação ([roteiro](../backlog/oficinas/ROTEIRO_ELETRICA.md)) |
| `python -m scripts.manuais.varrer` | Lê os PDFs dos manuais e refaz a busca, os links e os códigos de falha |
| `python -m scripts.manuais.r2` | Copia os manuais para o R2 (`enviar`) ou traz de volta (`baixar`) |
| `scripts/gerar_pdf_checklist_*.py` | Geram os checklists em PDF, em `docs/legacy/` |
| `scripts/start.sh` | Entrada do contêiner. Não é usado em `localhost` |

> ⚠️ **Não execute sobre o banco em uso:**
> - `scripts/init_local.py`: apaga todos os dados.
> - `scripts/maintenance/limpar_dados_producao.py`: apaga todas as panes e inspeções.
> - `scripts/seed/seed.py`: carrega dados de teste nos assuntos ainda vazios.
> - `scripts/maintenance/r2_manager.py restore --substituir`: troca o banco pela cópia do R2, que está antiga. O anterior fica guardado ao lado.

## 3. Banco de Dados

### Configuração

- `DATABASE_URL=sqlite+aiosqlite:///./saa29_local.db`
- `app/bootstrap/database.py` cria a engine assíncrona e liga `foreign_keys=ON`, `journal_mode=WAL`, `synchronous=NORMAL` e `busy_timeout=15000`.
- O SQLite é definitivo (RN-14). Não adicione suporte a outro banco.

### Regra operacional

- O banco local está em uso e deve ser preservado, com todas as panes.
- Não recrie, resete, trunque nem rode seed sobre ele.
- Mudança de schema ou de dados exige backup prévio e teste em uma cópia.

### Manutenção básica

- backup local: pare a aplicação e copie `saa29_local.db`, junto com `-wal` e `-shm`, se existirem;
- inspeção: use `sqlite3 saa29_local.db` ou DBeaver/DB Browser for SQLite;
- migracoes: sempre revise o arquivo gerado em `migrations/versions/` antes de aplicar.

### Cuidados obrigatorios na base ativa

- Antes de aplicar migracao ou ajuste manual na base ativa, crie uma copia preservada do arquivo original.
- `scripts/seed/seed.py` deve ser usado apenas em banco descartável ou cópia de trabalho.
- Se a mudanca tocar dados existentes, valide primeiro em uma copia do banco e registre o plano de retorno.

## 4. Estrutura de um modulo

```
app/modules/<modulo>/
├── models.py
├── schemas.py
├── service.py
└── router.py
```

Responsabilidades:

| Arquivo | Faz | Nao faz |
|---------|-----|---------|
| `models.py` | Define entidades e relacoes ORM | Regras de negocio |
| `schemas.py` | Valida e serializa dados | Acessa banco |
| `service.py` | Aplica regras e orquestra casos de uso | Fala HTTP |
| `router.py` | Recebe request e devolve response | Implementa regra de negocio |

## 5. Fluxo Recomendado de Mudanca

1. Ajuste `models.py` e `schemas.py`.
2. Atualize o `service.py`.
3. Ajuste o `router.py`.
4. Gere migracao com Alembic.
5. Rode a suite de testes.
6. Atualize a documentacao em `docs/`.

## 6. Bootstrap e Variaveis de Ambiente

O projeto carrega a configuração pelo pacote `app/bootstrap/config/` (`__init__.py` para a aplicação e `image.py` para imagens).

Variaveis relevantes do `.env.example`:

- `DATABASE_URL`
- `APP_ENV`
- `APP_DEBUG`
- `APP_TIMEZONE`
- `APP_SECRET_KEY`
- `DEFAULT_ADMIN_USER`
- `DEFAULT_ADMIN_PASSWORD`
- `JWT_ALGORITHM`
- `JWT_EXPIRE_MINUTES`
- `AUTH_LOGIN_RATE_LIMIT`
- `FORCE_SECURE_COOKIES`
- `TRUSTED_PROXIES` (servidor): de onde vem o nginx
- `ENABLE_DEV_SEEDS`, `ENABLE_TEST_USERS`
- `MANUAIS_ACERVO_DIR`, `MANUAIS_INDICE_DIR` e `PUBLICACOES_AVULSAS_MAX_UPLOAD_MB`
- `UPLOAD_DIR`
- `MAX_UPLOAD_SIZE_MB`
- `STORAGE_BACKEND`
- `R2_ACCOUNT_ID`
- `R2_ACCESS_KEY_ID`
- `R2_SECRET_ACCESS_KEY`
- `R2_ENDPOINT`
- `R2_BUCKET_NAME`

Observacoes:

- `APP_SECRET_KEY` e obrigatoria e nao pode ser fraca.
- `DEFAULT_ADMIN_PASSWORD` e obrigatoria para bootstrap e seed.
- `STORAGE_BACKEND` aceita `local` ou `r2`.
- `UPLOAD_DIR` é a pasta dos anexos reais. Confira o valor no `.env` antes de limpar pastas.

## 7. Deploy Local e Producao

> **Situação em 24/12/2026:** VPS e hospedagem inativas. O trabalho é só em `localhost`. A seção de produção
> fica como referência para quando houver nova hospedagem. Antes disso, resolva LC-05, LC-17, LC-18 e LC-19. A [migração para Node.js](../MIGRACAO_NODEJS_ESPECIFICACAO.md) foi descartada.

### Local

- Use SQLite com `DATABASE_URL=sqlite+aiosqlite:///./saa29_local.db`.
- Para arquivos, deixe `STORAGE_BACKEND=local`.

### Producao (VPS)

- A base SQLite fica no **disco persistente** da VPS, no caminho montado em `/app/data`
  (ver `docker-compose.yml`). Em VPS o disco nao e efemero: o arquivo sobrevive a reinicio e
  a redeploy.
- O ciclo de backup/restore no R2 (`scripts/start.sh`, `app/bootstrap/tasks.py`) continua
  valendo, mas como **backup off-site** — nao como mecanismo de persistencia.
- Para arquivos e anexos, `STORAGE_BACKEND=r2` com as credenciais do bucket.
- **TLS e responsabilidade nossa**: sem plataforma gerenciada, e preciso um proxy na frente do
  Gunicorn (Caddy resolve certificado Let's Encrypt automaticamente).
- Use **um** worker do Gunicorn (`GUNICORN_WORKERS=1`; o padrão é 2). Com mais de um, as limpezas e o
  backup no R2 se repetem em cada processo (LC-19).

## 8. Gerar Chave Segura

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## 9. Convenções de Segurança

Para manter a integridade do sistema após a auditoria de 2026, todos os desenvolvedores devem seguir estas convenções:

### Frontend (JS)
- **Manipulação de DOM:** Nunca utilize `element.innerHTML = dado_da_api` diretamente. Use sempre a função utilitária `escapeHtml(dado_da_api)` para prevenir XSS.
- **Eventos:** Não utilize atributos `on*` (ex: `onclick`) no HTML. Use `addEventListener` em arquivos JS separados para conformidade com a CSP.
- **CSP:** scripts inline são proibidos. Leia [`CSP.md`](../methodology/CSP.md) antes de criar uma página. Dados do servidor chegam por `data-*` ou pela API, e o anexo em PDF é desenhado em `<canvas>`. Só os manuais usam moldura.
- **Datas:** use `hojeLocalIso()` e `dataLocalIso()`, de `app.js`, nunca `toISOString()` em campo de data.

### Backend (Python/FastAPI)
- **Buscas Textuais:** Ao realizar buscas utilizando `LIKE` no SQLAlchemy, utilize a função `escape_like(termo)` de `app/shared/core/db_utils.py` para prevenir injeção de caracteres curinga.
- **Rotas HTML:** Toda nova rota em `app/web/pages/router.py` **deve** incluir a dependência `Depends(get_current_user)` ou superior (RBAC) para que nenhuma página abra sem sessão.
- **Datas:** use `app/shared/core/tempo.py`, nunca `date.today()` nem `datetime.now()` sem fuso ([ADR-005](../architecture/adr/005-fuso-horario.md)).
- **Texto obrigatório:** use os tipos de `app/shared/core/texto.py`, que recusam campo só com espaços.
- **Exceções de Auth:** Sempre utilize `raise HTTPException` explicitamente em blocos de validação de token para garantir que o erro seja capturado corretamente pelo middleware e não retorne 500.

### Banco de Dados
- **Conexões:** O ciclo de vida em `app/bootstrap/events.py` gerencia o fechamento do pool via `dispose_engine()`. Não manipule o ciclo de vida da engine manualmente nos módulos.
- **Limpeza:** A tarefa de limpeza de tokens expirados é automática. Se criar novas tabelas de tokens ou sessões, inclua-as na rotina de limpeza de `app/bootstrap/tasks.py`.

## 10. Observacao Pratica

O ponto de entrada da aplicacao e `app/bootstrap/main.py`, nao um `app/main.py` direto. Isso importa para comandos de deploy, testes e para qualquer wrapper de execucao local.
