# LC-72 · Troca no mesmo dia não mostrava o serial que saiu

> **Etapa:** 8 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-08-encarregado-pedidos`

## Problema
A tela procurava uma remoção de um dia anterior ao da instalação. A troca grava as duas na mesma data, e o cartão mostrava "— → SN novo".

## Solução
- Vale o último item removido da posição até o **momento** em que o novo foi registrado, e não mais o dia.
- Remoções antigas, sem o momento gravado, continuam pelo dia.

## Verificação
`tests/unit/test_encarregado.py`, com duas trocas seguidas no mesmo dia. Chrome, com trocas feitas pelo Mantenedor.
