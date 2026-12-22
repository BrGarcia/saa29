# LC-51 · Filtro instável e erro de remoção sem motivo

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
O filtro do Inventário fazia um pedido por letra e podia mostrar o resultado de uma busca anterior. Um erro na remoção aparecia só como "Erro ao remover equipamento".

## Solução
O filtro espera a digitação parar e descarta resposta atrasada. O erro de remoção mostra o motivo e atualiza a lista.

## Verificação
Chrome: digitar "cmfd" gera 1 pedido, em vez de 4, e mostra as 4 posições.
