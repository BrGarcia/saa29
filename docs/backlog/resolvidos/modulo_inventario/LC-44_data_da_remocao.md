# LC-44 · Remoção aceita antes da instalação ou repetida

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
Era possível remover um item com data anterior à instalação, e remover de novo um item já removido, o que trocava a data e o autor.

## Solução
As duas situações são recusadas, com a data no aviso: "Este item já foi removido em 22/12/2026". A regra também vale quando a instalação em outra posição encerra a anterior.

A tela deixou de enviar a data. Vale o dia de hoje na unidade, definido no servidor; antes, depois das 21h, a remoção era gravada no dia seguinte.

## Verificação
`tests/unit/test_inventario_regras.py` e Chrome, removendo o mesmo item duas vezes.
