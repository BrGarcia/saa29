# LC-45 · Tela ignorava a ordem de exibição

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
A ordem definida em Configurações chegava certa do servidor, mas a tela do Inventário reordenava tudo por localização e nome.

## Solução
A tela usa a ordem do servidor: primeiro a definida em Configurações; sem ela, localização e nome, como antes.

## Verificação
Chrome: a posição com ordem 1 aparece no topo da lista.
