# LC-76 · Paginação com total antigo

> **Etapa:** 8 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-08-encarregado-pedidos`

## Problema
A lista usava o total vindo dos cartões de resumo. Se ela chegasse antes, a paginação mostrava o total do filtro anterior.

## Solução
- A lista usa o total da própria resposta.
- A resposta atrasada de um filtro anterior é descartada.

## Verificação
Chrome, com 20 pedidos e as respostas do resumo e de uma busca atrasadas de propósito.
