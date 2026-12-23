# LC-61 · Exportação cortada em 200 inspeções

> **Etapa:** 7 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-07-inspecoes`

## Problema
A exportação pedia 1000 linhas, mas o serviço cortava em 200, sem avisar.

## Solução
A exportação traz todas as inspeções do filtro, com as datas no fuso da unidade. A lista continua limitada a 200 por página.

## Verificação
`tests/unit/test_inspecoes_regras.py`, com 205 inspeções.
