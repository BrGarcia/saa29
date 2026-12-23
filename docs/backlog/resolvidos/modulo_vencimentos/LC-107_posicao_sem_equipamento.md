# LC-107 · Posição sem equipamento não era reconhecida

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
A API chamava a posição vazia de `DESINSTALADO`, e a tela Vencimentos procurava `FALTANTE`. O aviso nunca aparecia.

## Solução
A tela usa `DESINSTALADO`, o mesmo nome do Inventário e do celular.

## Verificação
Chrome: a posição vazia mostra "DESINSTALADO".
