# LC-91 · Índice e banco fora de sincronia

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
O índice era gravado antes do banco, um relatório dentro do acervo virava "manual", e o nome `FIM1741` era fixo.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Não há mais cópia do catálogo no banco: o índice é a única fonte. Só é manual a pasta que tem PDF. Qualquer pasta `FIM_...` serve para os códigos de falha.

## Verificação
`tests/manuais/test_varredura.py` e `test_falhas.py`, que usa um `FIM_9999`.
