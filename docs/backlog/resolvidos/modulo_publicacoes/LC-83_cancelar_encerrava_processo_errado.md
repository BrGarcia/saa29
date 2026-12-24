# LC-83 · Cancelar podia encerrar o processo errado

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Cancelar encerrava o processo pelo número gravado, sem conferir se ainda era o mesmo, e deixava arquivos para trás.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Só o envio pode ser cancelado, e a pasta de preparo é apagada na hora. Depois que a troca começa, ela vai até o fim, e o caminho é voltar à revisão anterior. Nenhum processo é encerrado.

## Verificação
`tests/manuais/test_atualizacao.py` e `test_nav_atualizar.py`.
