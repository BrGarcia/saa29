# LC-02 · Situação de vencimento diferente em cada tela

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
O Dashboard, a Ordem de Inspeção e o checklist impressos liam a coluna `status`, que só muda quando alguém registra uma execução. Um item vencido havia 500 dias aparecia como em dia. O Dashboard ainda contava itens fora de aeronave, e o número de prorrogados era sempre zero.

## Solução
**Decisão do responsável:** a prorrogação avisa faltando 7 dias, tempo para pedir outra. O aviso de 30 dias não serve aqui, porque a prorrogação costuma durar 30 ou 60 dias.

A situação passou a sair de uma única função, `calcular_status_vencimento`, usada pela tela Vencimentos, pelo Dashboard, pelos dois PDFs, pelo Calendário e pela consulta por item:

| Situação | Quando |
|---|---|
| `VENCIDO` | O prazo passou ou não há execução registrada |
| `VENCENDO` | Faltam 30 dias ou menos; com prorrogação ativa, 7 dias ou menos |
| `PRORROGADO` | Prorrogação ativa com mais de 7 dias pela frente |
| `OK` | Demais casos |

- **Aeronave só com itens prorrogados:** aparece como OK e passa a "vencendo" nos últimos 7 dias.
- **PDFs:** mostram o prazo que está valendo, já com a prorrogação.
- **Dashboard:** conta os mesmos itens da tela Vencimentos: instalados, em posição ativa e em aeronave não inativa.

## Verificação
`tests/unit/test_vencimentos_regras.py`: a mesma frota de teste conferida na matriz, no Dashboard e no texto dos dois PDFs. No Chrome, os contadores da tela e do Dashboard são iguais.
