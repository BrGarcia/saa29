# LC-36 · Horários 3 horas adiantados

> **Etapa:** 6 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-06-panes`

## Problema
A exportação gravava os horários em UTC. A tela de detalhes também mostrava 3 horas a mais.

## Solução
- A exportação, os detalhes e a API usam o horário da unidade.
- Os filtros por data seguem o dia da unidade, com o último dia por inteiro.
- O ano do código da pane (`001/26`) também: uma pane aberta em 31/12 às 22h pertence ao ano que está acabando.

## Verificação
`tests/unit/test_panes_regras.py`. Chrome: a hora de abertura é igual à do relógio.
