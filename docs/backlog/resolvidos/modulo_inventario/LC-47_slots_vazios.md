# LC-47 · Posição inativa contava como vazia

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
O total de posições do painel do celular incluía as inativas e aumentava o número de "slots vazios".

## Solução
A conta usa só posições ativas, tanto no total quanto nas ocupadas.

## Verificação
`tests/unit/test_inventario_regras.py`.
