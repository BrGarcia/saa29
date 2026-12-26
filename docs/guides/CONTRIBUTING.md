# CONTRIBUTING.md – Guia de Contribuição

**Projeto:** SAA29 – Sistema de Gestão de Panes – Manutenção A-29  
**Metodologia:** Método Akita · **Fase atual:** v1.5.0, em correção de defeitos

---

## 1. Contexto

Todos os módulos estão entregues, e 109 dos 118 defeitos de [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md) já foram corrigidos. O que falta está em [`NEXT.md`](../methodology/NEXT.md).

**Sua missão como desenvolvedor(a):**
1. **Nunca** submeter código sem garantir os testes correspondentes (ou criá-los).
2. Manter a divisão restrita de camadas (Rotas vs Serviços).
3. **Nunca** usar script inline ou atributo `on*` no HTML: ver [`CSP.md`](../methodology/CSP.md).

---

## 2. Pré-requisitos

- Python **3.12+**
- SQLite, já incluído no Python (único banco aceito, RN-14)
- Git configurado com seu nome e e-mail

```bash
git config --global user.name "Seu Nome"
git config --global user.email "seu@email.com"
```

---

## 3. Setup do Ambiente

```bash
# 1. Clonar repositório
git clone https://github.com/BrGarcia/saa29.git
cd saa29

# 2. Criar ambiente virtual
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS

# 3. Instalar dependências
pip install -r requirements-dev.txt

# 4. Configurar variáveis de ambiente
cp .env.example .env
# Editar .env com suas credenciais locais

# 5. Aplicar migrações (copie antes o banco, se já tiver dados)
python -m alembic upgrade head

# 6. Criar administrador e frota padrão
python scripts/db/init_db.py

# 7. Iniciar servidor de dev
python scripts/run_app.py
```

Acesse **http://localhost:8000**. As rotas estão em [`referencia-api.md`](../architecture/referencia-api.md).

---

## 4. Fluxo de Trabalho Git

### 4.1 Nomeação de Branches

| Tipo | Padrão | Exemplo |
|------|--------|---------|
| Funcionalidade | `feat/<modulo>/<descricao>` | `feat/auth/implementar-login` |
| Correção | `fix/<modulo>/<descricao>` | `fix/panes/status-transition` |
| Teste | `test/<modulo>/<descricao>` | `test/equipamentos/heranca-controles` |
| Refatoração | `refactor/<modulo>/<descricao>` | `refactor/service/query-otimizada` |
| Etapa do plano de correções | `fix/etapa-NN-<assunto>` | `fix/etapa-12-hospedagem` |

```bash
# Sempre a partir da development atualizada
git checkout development
git pull
git checkout -b feat/auth/implementar-login
```

### 4.2 Convenção de Commits (Conventional Commits)

```
<tipo>(<escopo>): <descrição curta em português>

[corpo opcional explicando o porquê]
```

**Tipos válidos:**

| Tipo | Quando usar |
|------|------------|
| `feat` | Nova funcionalidade |
| `fix` | Correção de bug |
| `test` | Adicionar/corrigir testes |
| `refactor` | Refatoração sem mudar comportamento |
| `docs` | Documentação |
| `chore` | Configuração, build, dependências |

**Exemplos:**
```
feat(auth): implementa login com JWT e bcrypt
test(panes): adiciona casos de teste para concluir pane
fix(equipamentos): corrige calculo de data de vencimento
```

### 4.3 Pull Request

- **Título:** seguir convenção de commits
- **Descrição:** descrever o que foi implementado e como testar
- **Checklist obrigatório antes de abrir PR:**
  - [ ] Testes escritos e passando (`pytest tests/ -v` ou `pytest tests/ -q`)
  - [ ] `ruff check .` sem erros
  - [ ] Nenhum script inline ou atributo `on*` nos templates
  - [ ] Sem credenciais ou dados sensíveis no código nem em documentos
  - [ ] Documentação atualizada, se mudou rota, permissão ou tabela
  - [ ] Migrações geradas se houver mudança de model

---

## 5. Regras de Implementação (Invioláveis)

> [!IMPORTANT]
> Estas regras seguem o Método Akita e **não podem ser ignoradas**.

### 5.1 TDD (Test-Driven Development)

**Primeiro o teste, depois a lógica.** Nesta ordem:

```
1. Escrever o teste (que falha)
2. Implementar o mínimo para o teste passar
3. Refatorar se necessário
```

Nunca submeta código funcional sem o teste correspondente.

### 5.2 Cada função tem um único responsável

- Cada método de `service.py` contém **uma** responsabilidade
- Não adicionar lógica de negócio nos `router.py`
- Não acessar o banco diretamente nos `router.py` — sempre via `service.py`

### 5.3 Proibido nos arquivos de router

```python
# ❌ ERRADO — lógica de negócio no router
@router.post("/panes/")
async def criar_pane(dados, db):
    if not dados.descricao:
        dados.descricao = "AGUARDANDO EDICAO"  # regra de negócio aqui!
    pane = Pane(**dados.model_dump())
    db.add(pane)

# ✅ CORRETO — delegar ao service
@router.post("/panes/")
async def criar_pane(dados, db, usuario_atual):
    return await service.criar_pane(db, dados, usuario_atual.id)
```

### 5.4 Tratamento de erros

- O service lança as exceções de `app/shared/core/exceptions.py`, que já têm tratamento HTTP global
- Todos os endpoints devem retornar erros estruturados
- Nunca expor tracebacks em produção (`app_debug=False`)

```python
# No service. O tratamento global converte em 404 e 409
raise domain_exc.EntidadeNaoEncontradaError("Pane não encontrada.")
raise domain_exc.ConflitoNegocioError("Pane já está resolvida.")
```

---

## 6. Onde Implementar: Camadas

- **`router.py`**: Apenas recebe a requisição HTTP, delega para o service e serializa a resposta em Pydantic ou HTML.
- **`service.py`**: Toda a lógica pesada, validações entre tabelas, regras (como preencher status dinamicamente ou manipular descrições vazias) e exceções.
- **`models.py`**: Apenas declarações de tipagem do banco. Sem métodos lógicos extensivos além de repr ou propriedades muito simples.

---

## 7. Banco de Dados e Migrações

### Ao alterar um Model ORM:

```bash
# 1. Editar o model em app/modules/<modulo>/models.py
# 2. Gerar a migração
alembic revision --autogenerate -m "descricao_da_mudanca"

# 3. Revisar o arquivo gerado em migrations/versions/
# 4. Aplicar
alembic upgrade head
```

> [!WARNING]
> **Nunca altere uma migração já aplicada.** Revise a recém-gerada antes de aplicar.

---

## 8. Testes

```bash
# Rodar todos os testes
pytest tests/ -v

# Rodar apenas um módulo
pytest tests/unit/test_auth.py -v

# Rodar com cobertura
pytest tests/ -v --cov=app --cov-report=html
# Relatório em: htmlcov/index.html

# Rodar apenas testes marcados
pytest tests/ -m unit
pytest tests/ -m integration
```

### Banco de testes

Os testes usam **SQLite in-memory** (via `conftest.py`). Nenhum teste deve:
- Acessar o banco local em uso (`saa29_local.db`)
- Deixar dados persistidos entre testes (rollback automático garantido pelo conftest)
- Depender das chaves estrangeiras desligadas: elas ficam ligadas, como na aplicação
- Chamar APIs externas reais (usar mocks)

---

## 9. Variáveis de Ambiente

Nunca faça commit do arquivo `.env`. O arquivo `.env.example` é o template versionado.

| Variável | Descrição |
|----------|-----------|
| `DATABASE_URL` | Caminho do SQLite (`sqlite+aiosqlite:///./saa29_local.db`) |
| `APP_SECRET_KEY` | Chave para assinar JWT — deve ser aleatória e longa |
| `JWT_EXPIRE_MINUTES` | Expiração do access token (padrão: 15) |
| `APP_TIMEZONE` | Fuso da unidade (padrão `America/Sao_Paulo`) |
| `UPLOAD_DIR` | Pasta dos anexos |
| `MAX_UPLOAD_SIZE_MB` | Tamanho máximo de upload |

---

## 10. Dúvidas e Referências

- **Requisitos:** [`SRS.md`](../core/SRS.md)
- **Fluxos:** [`SPECS.md`](../core/SPECS.md)
- **Banco de dados:** [`Database.md`](../architecture/Database.md)
- **Permissões:** [`RBAC.md`](../architecture/RBAC.md)
- **CSP:** [`CSP.md`](../methodology/CSP.md)
- **Merge na `main`:** [`merge_main.md`](../methodology/merge_main.md)
