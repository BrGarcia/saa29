# LC-92 · Manuais no celular

> **Etapa:** 13 · **Corrigido em:** 28/12/2026 · **Branch:** `fix/etapa-13-mobile` · **Validação do responsável:** 28/12/2026

## Problema
O menu do celular abria os manuais com o cabeçalho do computador, sem volta para a Linha de Voo.

## Solução
Em telas de até 600 px, o cabeçalho dá lugar ao link "← Linha de Voo" (`_catalogo.html` e `manuais.css`). Vale para todas as telas de catálogo. As de leitura já não tinham o cabeçalho.

## Verificação
No Chrome, em tamanho de celular: `test_lc92_manuais_sem_o_cabecalho_do_computador`. Falta conferir em um aparelho.
