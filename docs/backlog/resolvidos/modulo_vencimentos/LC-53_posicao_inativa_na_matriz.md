# LC-53 · Posição inativa na matriz

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
Uma posição inativada continuava na matriz e deixava a aeronave como "INCOMPLETA".

## Solução
A matriz, o Dashboard, os PDFs da inspeção e o Calendário usam só posições ativas.

## Verificação
`tests/unit/test_vencimentos_regras.py`.
