# LC-40 · Campo `papel` obrigatório e ignorado

> **Etapa:** 6 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-06-panes`

## Problema
A API exigia o papel do responsável, mas gravava a função do cadastro.

## Solução
O campo saiu do pedido. O papel gravado continua sendo a função do militar. Um cliente antigo que ainda o envie, como a tela do celular, funciona sem mudança.

## Verificação
`tests/unit/test_panes_regras.py`.
