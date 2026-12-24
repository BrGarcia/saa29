# LC-81 · Cada parte lida contava como um acesso

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
O registro de acesso gravava uma linha a cada parte lida do mesmo PDF.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Por decisão do responsável, a consulta aos manuais não é registrada. A tabela `publicacoes_acessos` foi removida. O histórico pessoal guarda uma linha por documento.

## Verificação
`tests/manuais/test_pessoal.py` e a migration `b8e4d2c6a913`.
