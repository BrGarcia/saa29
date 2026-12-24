# LC-112 · Vencimentos no Calendário

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
O Calendário mostrava o efetivo e as inspeções, mas não o dia em que os itens vencem.

## Solução
- **Um evento por aeronave e dia,** com a lista dos itens. A cor mostra a situação: vermelho para vencido, laranja para a vencer, azul para prorrogado e cinza para os demais.
- **Dashboard:** o quadro da semana mostra os itens, e o clique abre Vencimentos já filtrado pela aeronave.
- **Calendário:** nova fonte "Vencimentos", que pode ser desligada. O dia com mais de 4 eventos ganhou o botão "+N no dia".
- **Nada é gravado:** o evento é calculado na hora e acompanha a execução ou a prorrogação do item.

Item sem execução registrada não tem data e, por isso, não aparece no Calendário. Ele conta como vencido no Dashboard.

## Verificação
`tests/unit/test_vencimentos_regras.py` e Chrome, no Dashboard e no Calendário.
