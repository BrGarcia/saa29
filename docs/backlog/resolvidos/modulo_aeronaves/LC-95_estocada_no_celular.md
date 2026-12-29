# LC-95 · Aeronave estocada no celular

> **Etapa:** 13 · **Corrigido em:** 28/12/2026 · **Branch:** `fix/etapa-13-mobile` · **Validação do responsável:** 28/12/2026

## Problema
A aeronave ESTOCADA era contada e filtrada como disponível.

## Solução
`frota_mobile.js` a trata à parte: contador e filtro próprios, que só aparecem quando há alguma, e fim da lista. A tela da frota, que ficava mais larga que o celular, também foi ajustada (`mobile.css`).

## Verificação
No Chrome, em tamanho de celular: `test_lc95_estocada_nao_conta_como_disponivel`. Falta conferir em um aparelho.
