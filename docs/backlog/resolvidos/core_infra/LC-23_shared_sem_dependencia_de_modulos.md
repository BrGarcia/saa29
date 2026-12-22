# LC-23 · Parte comum dependia dos módulos

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
`app/shared` é a base usada por todos os módulos, mas `helpers.py` importava Usuários e Aeronaves, invertendo a dependência. O `seed.py` escrevia mensagens com `print`, que não chegam ao log.

## Solução
As três buscas foram para o serviço do módulo dono (`auth/service.py` e `aeronaves/service.py`), e `helpers.py` foi removido. O `seed.py` passou a usar o log.

## Verificação
`tests/unit/test_core_base.py`: falha se `app/shared` voltar a importar um módulo.
