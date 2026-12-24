# LC-49 · Item com vencimentos não pode ser excluído

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
Todo número de série novo recebe os controles de vencimento do seu P/N. Como item com controle não pode ser excluído, na prática quase nenhum pode.

## Solução
**A proteção é proposital e foi mantida:** excluir apagaria o histórico de vencimentos da peça.

A mensagem passou a explicar isso e a indicar o caminho: marcar o item como `REMOVIDO`. Nenhuma tela oferece hoje a exclusão de item; o aviso aparece para quem usa a API.

## Verificação
`tests/unit/test_gestao_inventario.py`, que já cobria a recusa.
