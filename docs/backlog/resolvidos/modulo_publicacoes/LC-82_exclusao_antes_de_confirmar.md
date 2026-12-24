# LC-82 · Exclusão apagava arquivos antes de confirmar

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Excluir a edição apagava os arquivos antes de o banco confirmar, e excluir a vigente fazia a busca cair num índice antigo.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Retirar um manual só o move para os guardados, e dá para voltar. Apagar de vez vale só para o que já está guardado e pede confirmação. O índice em uso é um só.

## Verificação
`test_retirar_so_manuais_do_acervo` e `test_apagar_uma_revisao_guardada`.
