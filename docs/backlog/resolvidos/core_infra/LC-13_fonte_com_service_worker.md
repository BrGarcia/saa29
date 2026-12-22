# LC-13 · Fonte barrada pela CSP com o Service Worker ativo

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
O Service Worker repassava todos os pedidos da página, inclusive o da fonte do Google. Feito por ele, o pedido segue a regra `connect-src` da CSP, que não autoriza esse endereço.

## Solução
O Service Worker deixou de intermediar o que não é arquivo do próprio sistema. A fonte volta a ser pedida pelo navegador, sob a regra que já a autoriza. A CSP não mudou.

## Verificação
Conferido no Chrome, em `/m/`, com o Service Worker ativo.
