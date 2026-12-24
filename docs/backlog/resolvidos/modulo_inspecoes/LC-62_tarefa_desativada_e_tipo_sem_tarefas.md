# LC-62 · Tarefa desativada e tipo sem tarefas

> **Etapa:** 7 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-07-inspecoes`

## Problema
A abertura copiava tarefas desativadas no catálogo. Um tipo sem tarefas era recusado quando escolhido sozinho e entrava sem aviso quando combinado com outro.

## Solução
**Decisão do responsável (22/12/2026):** só avisar, sem bloquear.

- Tarefa desativada não entra em inspeção nova. As inspeções já abertas não mudam.
- O tipo sem tarefas aparece como "sem tarefas" na lista, com um aviso abaixo dela. Hoje são ESP, PMAINT, PPANE e ARMAZ.
- A inspeção pode ser aberta, receber tarefas depois e ser concluída mesmo sem nenhuma. A confirmação lembra que não há tarefas.

## Verificação
`tests/unit/test_inspecoes_regras.py` e Chrome, com o tipo ESP.
