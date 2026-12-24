# LC-77 · Falha no processamento deixava o envio preso

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Um erro na indexação encerrava o processo e o envio ficava "processando" para sempre, sem mensagem.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Toda falha encerra a operação com o motivo no histórico da tela **Atualizar**. Se o processo morrer, a tela percebe e arruma o acervo sem reiniciar o servidor.

## Verificação
`test_falha_ao_por_o_novo_devolve_o_antigo` e `test_a_tela_tambem_recupera_sem_reiniciar_o_servidor`.
