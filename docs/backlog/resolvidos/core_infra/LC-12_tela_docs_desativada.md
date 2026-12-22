# LC-12 · Tela `/docs` incompatível com a CSP

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
As telas `/docs` e `/redoc` carregam scripts de fora e usam script inline, o que a CSP proíbe. Elas tendiam a abrir em branco. Além disso, `/openapi.json`, com a lista completa de rotas, ficava público **mesmo em produção**, sem login.

## Solução
As três rotas foram desativadas, por decisão do responsável. A lista de rotas está em `docs/architecture/referencia-api.md`. A CSP não foi afrouxada.

## Verificação
`tests/unit/test_core_base.py`: as três respondem 404.
