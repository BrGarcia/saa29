# LC-79 · Edição arquivada não podia voltar

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
A edição arquivada não podia ser reativada, e a mensagem mandava republicar, o que devolvia a mesma edição arquivada.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

O botão **Voltar a esta revisão** repõe o manual guardado.

## Verificação
`test_atualizar_e_desfazer` e `tests/manuais/navegador/test_nav_atualizar.py`.
