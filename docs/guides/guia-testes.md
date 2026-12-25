# Guia de Testes - SAA29

> **Sincronizado com a suíte em 24/12/2026:** 1.468 testes, dos quais 1.467 passam e 1 é pulado, e mais 113 de navegador.

## 1. Filosofia

O projeto usa uma abordagem de TDD e valida tres frentes principais:

- testes unitarios de rotas e servicos;
- testes de seguranca;
- testes de arquitetura e performance.

## 2. Executar Testes

```bash
# Suite completa
pytest tests -q

# Suites por pasta
pytest tests/unit -q
pytest tests/security -q
pytest tests/architecture -q
pytest tests/integration -q
pytest tests/test_calendario.py tests/test_exporter.py -q

# Arquivos especificos
pytest tests/unit/test_auth.py -q
pytest tests/unit/test_aeronaves.py -q
pytest tests/unit/test_panes.py -q
pytest tests/unit/test_equipamentos.py -q
pytest tests/unit/test_inventario.py -q

# Cobertura
pytest tests --cov=app --cov-report=term-missing
pytest tests --cov=app --cov-report=html
```

## 3. Estrutura da Suite

| Pasta | Arquivos | Cobertura |
|---|---:|---|
| `tests/unit` | 50 | Regras e rotas de todos os módulos. `*_achados_revisor.py` cobre defeitos já corrigidos |
| `tests/integration` | 1 | Mobile |
| `tests/security` | 11 | Sessão, CSRF, refresh token, XSS, injeção em exportações e vazamento entre as oficinas |
| `tests/architecture` | 6 | Camadas, desempenho, criação de banco novo e scripts de carga e limpeza |
| `tests/navegador_oficinas` | 6 | No Chrome, com uma conta de cada perfil nas duas oficinas |
| `tests/` (raiz) | 2 | Calendário e exportação |
| `tests/manuais` | 21 | Módulo de manuais, com PDFs gerados na hora |
| `tests/manuais/navegador` | 8 | Telas de manuais no Chrome |

Os testes de navegador são pulados sem o Playwright e o Chrome. O Playwright não faz parte do projeto. Para rodá-los:

```bash
pip install playwright
pytest tests/manuais/navegador tests/navegador_oficinas -q
```

## 4. Infraestrutura de Testes

O `tests/conftest.py` atual fornece:

| Fixture | Descricao |
|---------|-----------|
| `criar_tabelas` | Cria e derruba o schema em SQLite in-memory |
| `db` | Sessao async com rollback ao final de cada teste |
| `client` | `AsyncClient` com `get_db` sobrescrito |
| `usuario_no_banco` | Usuario persistido direto no banco |
| `usuario_e_token` | Usuario autenticado com JWT e headers prontos |
| `client_autenticado` | Client com `get_current_user` sobrescrito |
| `usuario_mantenedor_e_token` | Usuario com papel de mantenedor |
| `usuario_encarregado_e_token` | Usuario com papel de encarregado |
| `dados_usuario_valido` | Payload base de usuario |
| `dados_usuario_secundario` | Segundo usuario para duplicidade |
| `dados_usuario_mantenedor` | Payload de mantenedor |
| `dados_aeronave_valida` | Payload base de aeronave |
| `dados_aeronave_secundaria` | Aeronave extra para testes |
| `dados_equipamento_valido` | Payload base de equipamento |
| `dados_tipo_controle_valido` | Payload de tipo de controle |

### Banco de testes

- SQLite in-memory;
- `STORAGE_BACKEND=local` forcado no setup de teste;
- o client de teste envia `X-Skip-CSRF` com um segredo aleatório gerado a cada execução (`TESTING_CSRF_BYPASS_SECRET`), aceito só com `APP_ENV=testing`;
- as chaves estrangeiras ficam **ligadas**, como na aplicação;
- os anexos de teste vão para uma pasta temporária, apagada no fim, e nunca para a do `.env`;
- rate limiting e desativado durante a execucao dos testes.

## 5. Como Escrever um Teste

Estrutura recomendada:

```python
@pytest.mark.asyncio
async def test_criar_pane_sucesso(client, usuario_e_token, dados_aeronave_valida):
    ...
```

### Padrão

1. Prepare o estado com fixtures.
2. Execute a chamada HTTP com o `AsyncClient`.
3. Verifique status code e payload.
4. Cubra a regra de negocio principal e o erro esperado.

## 6. Casos que Merecem Cobertura

| Cenario | Esperado |
|---------|----------|
| Happy path | `200` ou `201` |
| Campo obrigatorio ausente | `422` |
| Recurso inexistente | `404` |
| Duplicidade | `409` |
| Sem autenticacao | `401` |
| Token invalido | `401` |
| Permissao insuficiente | `403` |
| Regra de negocio violada | `409` ou `400`, conforme o endpoint |

## 7. Padroes Ja Usados na Suite

- As chamadas autenticadas usam `Authorization: Bearer <token>`.
- Alguns testes reutilizam `usuario_e_token["headers"]`.
- O modulo de panes e o de equipamentos exigem atencao especial em relacoes e permissao por papel.

## 8. Meta de Qualidade

| Metrica | Meta |
|---------|------|
| Cobertura total | >= 80% |
| Cobertura por modulo | >= 75% |
| Falhas em `main` | 0 |
| `ruff check .` | sem erros (o CI bloqueia) |

## 9. Observacao Final

Se voce mudar `app/bootstrap/main.py`, dependencias de autenticacao ou os modelos de dominio, rode pelo menos `tests/unit`, `tests/security` e `tests/architecture` antes de considerar a mudanca pronta.

## 10. Corrigindo um achado

Os defeitos de [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md) não são pegos pela suíte. Comece por um teste que falhe pelo motivo descrito e só então corrija.
