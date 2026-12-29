# LC-09 · Prévia da foto no celular

> **Etapa:** 13 · **Corrigido em:** 28/12/2026 · **Branch:** `fix/etapa-13-mobile` · **Validação do responsável:** 28/12/2026

## Problema
A prévia usava um endereço `blob:`, que a CSP bloqueia. A imagem aparecia quebrada, embora a foto fosse enviada.

## Solução
`panes_mobile.js` lê a foto como `data:`, já autorizado. A CSP não mudou.

## Verificação
No Chrome, em tamanho de celular: `test_lc09_previa_da_foto_aparece`. Falta conferir em um aparelho.
