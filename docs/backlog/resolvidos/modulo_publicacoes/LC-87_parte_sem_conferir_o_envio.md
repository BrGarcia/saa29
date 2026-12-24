# LC-87 · Parte aceita sem conferir o envio

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
O endereço que recebia as partes não conferia se o envio existia nem se ainda estava aberto.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

O endereço saiu. O novo só aceita partes de um envio aberto, de arquivos aprovados e na posição certa.

## Verificação
`test_pedacos_fora_do_lugar_sao_recusados` e `test_mantenedor_nao_atualiza`.
