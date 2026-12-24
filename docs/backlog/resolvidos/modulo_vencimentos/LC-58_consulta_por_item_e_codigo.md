# LC-58 · Consulta por item ignorava a prorrogação

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
A consulta por item mostrava como vencido um item prorrogado. O código do tipo de controle aceitava espaços nas pontas, o que permitia repetir o mesmo código. A regra de um P/N com itens não pode ser excluída.

## Solução
- A consulta por item considera a prorrogação e informa o novo prazo.
- O código do controle é gravado sem espaços nas pontas e não pode ficar vazio.
- **O bloqueio da exclusão é proposital e foi mantido:** sem a regra, os vencimentos dos itens ficariam sem como dar baixa.

## Verificação
`tests/unit/test_vencimentos_regras.py`.
