# LC-32 · Sistema ATA inexistente gerava erro 500

> **Etapa:** 6 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-06-panes`

## Problema
Criar ou editar uma pane com um sistema ATA inexistente só falhava no banco, com erro interno.

## Solução
O código é conferido antes. Se não existir ou estiver inativo, a resposta é `404`, "Sistema ATA não encontrado." Uma pane com sistema desativado depois pode ser salva sem perdê-lo.

## Verificação
`tests/unit/test_panes_regras.py`, na criação e na edição.
