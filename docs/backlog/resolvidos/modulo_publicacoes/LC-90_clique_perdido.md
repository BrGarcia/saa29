# LC-90 · Clique perdido durante o desenho da página

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
No visualizador antigo, mudar de página enquanto a anterior era desenhada não tinha efeito.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

O módulo novo usa o visualizador oficial do PDF.js, que cancela o desenho em curso e atende o último pedido.

## Verificação
`tests/manuais/navegador/test_nav_links.py`.
