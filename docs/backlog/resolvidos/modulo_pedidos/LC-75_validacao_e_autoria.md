# LC-75 · Validação e autoria nos pedidos

> **Etapa:** 8 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-08-encarregado-pedidos`

## Problema
Os pedidos aceitavam campos só com espaços e aeronave inativa sem aviso. A observação não podia ser apagada, a exclusão e a restauração não guardavam o autor, e as datas usavam UTC.

## Solução
**Decisão do responsável (23/12/2026):** aceitar pedido para aeronave inativa, com aviso. O material pode ser justamente para reativá-la.

- Campo obrigatório só com espaços é recusado: "não pode ficar em branco".
- As aeronaves inativas aparecem na lista, marcadas "(inativa)", com o aviso no formulário.
- A observação pode ser apagada na edição.
- A exclusão e a restauração guardam autor e data. A tela mostra também a data do atendimento e do cancelamento.
- A data do pedido é o dia da unidade, e os horários saem no fuso local.

**Migration:** `e5a7c2f91b46`. Pedidos excluídos antes ficam sem esses dados.

## Verificação
`tests/unit/test_pedidos.py` e Chrome, como Encarregado e Inspetor. Migration testada em cópia do banco, na ida e na volta.
