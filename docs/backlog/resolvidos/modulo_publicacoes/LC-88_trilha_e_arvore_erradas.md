# LC-88 · Trilha e árvore no lugar errado

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Abrir um documento pela busca deixava a trilha e a árvore em outro lugar.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Cada documento tem página própria, e a trilha é montada pelo servidor a partir do caminho dele. Não há mais árvore separada para sair de sincronia.

## Verificação
`tests/manuais/test_telas.py` e `test_nav_links.py`.
