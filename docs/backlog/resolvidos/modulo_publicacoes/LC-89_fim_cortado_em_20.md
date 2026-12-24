# LC-89 · Resultados do FIM cortados em 20

> **Etapa:** 10.5 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
A lista de procedimentos por ATA parava em 20, sem aviso.

## Solução
Os detalhes da pane mostram todos os do ATA, com o total. O ATA 34, por exemplo, tem 58.

Também foi corrigida a ligação das mensagens que cobrem vários procedimentos: `AVIONICS` passou de 26 para 157.

## Verificação
`test_pane_lista_todos_os_procedimentos_do_ata`, `test_mensagem_que_cobre_varios_procedimentos_mostra_todos` e `test_nav_pane.py`.
