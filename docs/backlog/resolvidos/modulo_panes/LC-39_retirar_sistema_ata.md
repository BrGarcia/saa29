# LC-39 · Não era possível retirar o sistema ATA

> **Etapa:** 6 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-06-panes`

## Problema
Escolher "nenhum" na edição era ignorado, e o sistema antigo continuava na pane.

## Solução
A opção "Sem sistema definido" retira o sistema. Quem não altera o campo não perde o dado. Continua valendo só para pane aberta e para Encarregado, Inspetor e Administrador.

## Verificação
`tests/unit/test_panes_regras.py` e Chrome, como Encarregado.
