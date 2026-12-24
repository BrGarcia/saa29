# LC-84 · Envio aberto em outra aba parecia interrompido

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
O envio ativo em outra aba aparecia como interrompido, e uma resposta incompleta do armazenamento causava erro obscuro no fim.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

A situação vem sempre do servidor, igual em todas as abas, com quem iniciou e o andamento. As partes vão para o próprio SAA29, que diz o que ainda falta.

## Verificação
`test_andamento_para_todos`, `test_arquivo_em_pedacos_repetidos_chega_inteiro` e `test_nav_atualizar.py`.
