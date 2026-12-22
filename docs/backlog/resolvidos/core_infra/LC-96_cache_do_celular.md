# LC-96 · Celular podia manter telas antigas

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
O Service Worker entregava sempre a cópia guardada dos arquivos e só a trocava quando alguém alterava à mão o número da versão no código.

## Solução
O arquivo agora vem primeiro do servidor, e a cópia guardada só é usada sem conexão. O servidor já evita baixar de novo o que não mudou. Não há mais versão para alterar à mão.

A correção foi feita junto com o LC-97 por estar no mesmo arquivo. O restante da versão mobile fica para a etapa 13.

## Verificação
Conferido no Chrome, com o Service Worker ativo em `/m/`.
