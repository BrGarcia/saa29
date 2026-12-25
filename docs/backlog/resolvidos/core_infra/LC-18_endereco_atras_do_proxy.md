# LC-18 · Endereço de quem acessa, atrás do nginx

> **Etapa:** 12 · **Resolvido em:** 24/12/2026 · **Branch:** `feature/oficinas-bet-bei` (etapa 7 das oficinas)

## Problema
Atrás do nginx, todos chegavam com o endereço dele. O limite de tentativas de login valia para o grupo inteiro, e a auditoria gravava sempre o mesmo endereço.

## Solução
- O sistema usa o endereço informado pelo nginx, e só por ele: `TRUSTED_PROXIES` diz de onde o nginx fala. O que o visitante escreve por conta própria é ignorado.
- No `docker-compose.yml`, a porta 8000 só atende o próprio servidor. De fora, entra-se pelo nginx.

A contagem de tentativas continua separada em cada processo: com dois, o limite real é até o dobro. Aceitável para o uso do esquadrão.

## Verificação
`tests/unit/test_hospedagem.py`: pelo nginx, com endereço inventado e direto na porta.
