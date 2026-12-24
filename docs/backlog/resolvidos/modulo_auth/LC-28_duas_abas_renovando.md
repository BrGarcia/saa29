# LC-28 · Duas abas renovando juntas derrubavam o usuário

> **Etapa:** 2 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-02-auth`

## Problema
Cada renovação troca a permissão guardada no navegador. Com duas abas abertas, a segunda enviava a permissão que a primeira tinha acabado de trocar. O sistema entendia como roubo e encerrava **todas** as sessões do usuário.

## Solução
- O reenvio em até 30 segundos recebe a resposta 409, "já renovada por outra aba". Nenhum acesso é entregue e nenhuma sessão é encerrada. A aba espera um instante e repete o pedido com os cookies novos.
- Depois de 30 segundos, o reenvio continua sendo tratado como roubo.

## Verificação
`tests/security/test_sessao.py` e `test_refresh_token_rotacao.py`: dentro e fora da tolerância. Conferido também no Chrome, com duas abas.
