# LC-55 · Prorrogação aceita dias inválidos e não soma

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
A prorrogação aceitava zero ou número negativo de dias. Uma segunda prorrogação contava do vencimento original: dois pedidos de 30 dias davam 30, e não 60.

## Solução
**Decisão do responsável:** a nova prorrogação conta do prazo já estendido.

- **Soma:** vencimento em 01/03, mais 30 dias, mais 30 dias, resulta em 30/04.
- **Na tela:** a janela mostra o prazo atual e o novo antes de confirmar.
- **Cancelar:** volta a valer a prorrogação anterior, se houver. Antes, todas se perdiam. Assim, um erro na segunda não apaga a primeira.
- **Limites:** de 1 a 365 dias, com número de documento preenchido.

**Prorrogações já gravadas** não mudam. A próxima soma ao prazo que estiver valendo.

## Verificação
`tests/unit/test_vencimentos_regras.py` e Chrome, com duas prorrogações seguidas e cancelamento.
