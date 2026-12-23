# LC-66 · Aviso de duração não aparecia

> **Etapa:** 7 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-07-inspecoes`

## Problema
O aviso "Sem duração cadastrada" era escrito num campo de data, que o descartava.

## Solução
O aviso aparece abaixo do campo DPE, que fica vazio e pode ser preenchido à mão.

A cor e a contagem de dias da DPE também passaram a usar dias inteiros. Antes, a inspeção vencida só ficava vermelha a partir do meio-dia do dia seguinte.

## Verificação
Chrome, com um tipo sem duração.
