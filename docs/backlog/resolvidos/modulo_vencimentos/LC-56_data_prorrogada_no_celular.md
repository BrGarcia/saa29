# LC-56 · Data prorrogada no celular

> **Etapa:** 13 · **Corrigido em:** 28/12/2026 · **Branch:** `fix/etapa-13-mobile` · **Validação do responsável:** 28/12/2026

## Problema
O item prorrogado mostrava só a data original, já substituída.

## Solução
`vencimentos_mobile.js` mostra "prorrogado até" com a data nova e deixa a original como referência.

## Verificação
No Chrome, em tamanho de celular: `test_lc56_prorrogado_mostra_a_data_nova`. Falta conferir em um aparelho.
