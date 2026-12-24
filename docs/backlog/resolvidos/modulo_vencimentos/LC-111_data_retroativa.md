# LC-111 · Execução com data retroativa

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
O sistema recusava data anterior à última execução. O prazo da bateria do ELT, porém, conta da fabricação: uma bateria de ago/2024 precisa ser lançada em 31/08/2024, mesmo instalada em dezembro de 2026.

## Solução
**Decisão do responsável:** todos que registram execução podem usar data anterior, informando o motivo.

- Ao escolher uma data anterior à última execução, a janela avisa, pede o motivo e muda o botão para "Confirmar data anterior".
- O novo vencimento aparece antes de confirmar, para qualquer data.
- O histórico guarda a data, o motivo, quem lançou e quando. O motivo aparece para o Encarregado, na tela de ciência.
- Só o controle escolhido muda. Lançar o TLV não altera o CRI do mesmo item.

Pelo celular, a data anterior continua recusada, com a orientação de usar a tela Vencimentos.

## Verificação
`tests/unit/test_vencimentos_regras.py` e Chrome, como Mantenedor: TLV do ELT de 22/12/2026 para 31/08/2024, com novo vencimento em 31/08/2029.
