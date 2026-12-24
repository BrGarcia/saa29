# LC-06 · Iniciar o servidor derrubava envios em andamento

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Cada processo do servidor, ao iniciar, marcava como falho todo envio em andamento.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Ao iniciar, só é recuperada a operação que ninguém mais conduz: a trava do sistema operacional diz se ainda há processo vivo. Um envio recente continua de onde parou.

## Verificação
`test_operacao_viva_nao_e_tomada_por_abandonada`, `test_a_trava_vale_entre_processos` e `test_queda_entre_tirar_e_por_devolve_o_manual_antigo`.
