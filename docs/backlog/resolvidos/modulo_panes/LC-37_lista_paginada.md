# LC-37 · Lista parava em 50 registros

> **Etapas:** 6 e 7 · **Resolvido em:** 22/12/2026 · **Branches:** `fix/etapa-06-panes` e `fix/etapa-07-inspecoes`

## Problema
As listas de panes e de inspeções mostravam 50 registros, sem avisar que havia mais.

## Solução
- A lista mostra 25 panes por página, com "Mostrando 1–25 de 70 registros".
- O componente é o de Pedidos, que passou a ser comum (`paginacao.js`).
- A busca ignora acentos.
- **Na etapa 7:** a lista de inspeções usa o mesmo componente, com 24 por página.

## Verificação
`tests/unit/test_panes_regras.py`: páginas sem repetição e total conforme os filtros. `tests/unit/test_inspecoes_regras.py`: o mesmo, com 205 inspeções. Chrome, com 70 panes e 58 inspeções.
