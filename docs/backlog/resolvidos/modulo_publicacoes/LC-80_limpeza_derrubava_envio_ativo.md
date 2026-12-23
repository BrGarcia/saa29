# LC-80 · Limpeza derrubava envio ativo

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Um envio com mais de 60 minutos era derrubado quando outro usuário começava o dele, mesmo recebendo partes.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Cada parte recebida renova o prazo do envio. Enquanto ele está ativo, outro pedido recebe 409 com o nome de quem está atualizando.

## Verificação
`test_envio_abandonado_nao_trava_o_acervo` e `test_uma_operacao_por_vez`.
