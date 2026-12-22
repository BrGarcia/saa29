# LC-22 · `run_app.py` abria outro banco

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
Sem `DATABASE_URL` no `.env`, o `run_app.py` usava `./var/db`, enquanto a aplicação, as migrations e os seeds usavam `./saa29_local.db`. O sistema podia abrir com um banco vazio ou antigo.

## Solução
O script deixou de ter um padrão próprio e usa o da aplicação.

## Verificação
Script executado com e sem `DATABASE_URL`: nos dois casos, informa o mesmo banco da aplicação.
