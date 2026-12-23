# LC-54 · P/Ns com o mesmo nome genérico

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
Dois P/Ns com o mesmo nome genérico se sobrescreviam no cabeçalho da matriz, e só os controles do último apareciam.

## Solução
O cabeçalho soma os controles dos dois, sem repetir.

## Verificação
`tests/unit/test_vencimentos_regras.py`.
