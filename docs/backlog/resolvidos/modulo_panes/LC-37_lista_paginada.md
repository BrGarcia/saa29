# LC-37 · Lista parava em 50 registros

> **Etapa:** 6 · **Em andamento desde:** 22/12/2026 · **Branch:** `fix/etapa-06-panes`

## Problema
A lista de panes mostrava 50 registros, sem avisar que havia mais.

## Solução
- A lista mostra 25 panes por página, com "Mostrando 1–25 de 70 registros".
- O componente é o de Pedidos, que passou a ser comum (`paginacao.js`).
- A busca ignora acentos.

**Falta:**

- [ ] Usar o mesmo componente na lista de inspeções (etapa 7)

## Verificação
`tests/unit/test_panes_regras.py`: páginas sem repetição e total conforme os filtros. Chrome, com 70 panes.
