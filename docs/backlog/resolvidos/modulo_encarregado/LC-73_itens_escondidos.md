# LC-73 · Itens sumiam após 90 dias ou acima de 100

> **Etapa:** 8 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-08-encarregado-pedidos`

## Problema
Uma alteração sem ciência sumia da tela depois de 90 dias. Acima de 100 por categoria, a lista era cortada sem aviso, e o total contava só os 100.

## Solução
**Decisão do responsável (23/12/2026):** o item fica na tela até alguém dar ciência.

- Não há mais prazo.
- O total é o real. Acima de 100, a tela avisa: "Mostrando os 100 mais recentes de 131".
- O botão **Dar ciência em todos**, em cada categoria, pede confirmação e vale também para o que passa dos 100. O que for registrado depois de a tela ser carregada continua na lista.
- **Desfazer** também funciona para o lote, por 20 segundos.
- **Carga inicial:** instalação sem autor não aparece. Ela vem dos dados do SILOMS, e não há o que transcrever. Sem isso, a retirada do prazo traria de volta 724 itens de 10/08/2026.

## Verificação
`tests/unit/test_encarregado.py`: item com 400 dias, total acima do limite, carga inicial, lote e desfazer. Chrome, com 131 panes.
