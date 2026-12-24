# LC-118 · Login pedido fora de hora ao trocar de página

> **Etapa:** 11 · **Resolvido em:** 24/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
O acesso vale 15 minutos e a tela o renova sozinha. Ao clicar em um link nesse instante, o navegador cortava a renovação. A página entendia o corte como fim de sessão, apagava o usuário local, pedia a saída e mostrava o login. Vem do RV-06 da [revisão dos achados](../../revisao_dos_achados_2026-12-23.md).

## Solução
- Conexão cortada não encerra a sessão. O login só aparece quando o servidor recusa a renovação.
- A renovação termina mesmo com a troca de página (`keepalive`).
- A conferência feita ao abrir cada tela (`auth_check.js`) tinha o mesmo defeito e segue a mesma regra.

O prazo de 15 minutos, as senhas e as permissões não mudaram.

## Verificação
Um teste no Chrome corta a conexão de propósito. Falha no código anterior e passa no atual. Antes, seguir um link entre manuais com o acesso vencido caía no login em 8 de 36 tentativas.
