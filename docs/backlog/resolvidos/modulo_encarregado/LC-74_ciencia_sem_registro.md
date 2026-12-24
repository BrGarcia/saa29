# LC-74 · Ciência aceita para registro inexistente

> **Etapa:** 8 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-08-encarregado-pedidos`

## Problema
`dar_ciencia` gravava qualquer identificador e qualquer combinação de evento e categoria.

## Solução
- Evento que não pertence à categoria: recusado (`409`).
- Alteração que não existe ou deixou de valer, como uma pane excluída: `404`, com a orientação de atualizar a página.
- Repetir a ciência continua sem dar erro.

## Verificação
`tests/unit/test_encarregado.py`.
