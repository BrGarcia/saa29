# LC-64 · Cancelamento e lançamento sem autor

> **Etapa:** 7 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-07-inspecoes`

## Problema
O cancelamento não registrava autor nem data. Qualquer usuário podia lançar uma tarefa em nome de outro pela API, sem registro de quem lançou.

## Solução
**Decisão do responsável (22/12/2026):** um militar pode lançar a tarefa feita por outro.

- O cancelamento grava autor, trigrama e data. A tela e os PDFs mostram quem concluiu ou cancelou, e quando.
- A janela da tarefa tem o campo **Executado por**, já preenchido com o usuário logado.
- O sistema grava também quem lançou (`inspecao_tarefas.lancado_por_id`). Quando não é o executor, a tela mostra "lançado por".
- Corrigir só o executor mantém a data da execução.
- A observação continua editável depois que o executor deixa o efetivo.
- A etiqueta da tarefa avulsa mostrava o trigrama de quem abriu a inspeção, como se fosse o autor. Agora mostra "EXTRA".

**Migration:** `d1f6b3c80a27`. Registros antigos ficam sem esses dados.

## Verificação
`tests/unit/test_inspecoes_regras.py` e Chrome, como Encarregado e Inspetor. Migration testada em cópia do banco, na ida e na volta.
