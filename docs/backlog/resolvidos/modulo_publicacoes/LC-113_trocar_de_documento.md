# LC-113 · Explorador não trocava de documento

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Abrir um segundo PDF no explorador falhava, porque o código chamava uma função que saiu do PDF.js.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

O explorador saiu. Cada documento abre na sua página, e os links levam de um ao outro.

## Verificação
`tests/manuais/navegador/test_nav_links.py` segue links entre documentos.
