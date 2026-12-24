# LC-63 · Aeronave estocada voltava como disponível

> **Etapa:** 7 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-07-inspecoes`

## Problema
Ao concluir ou cancelar a inspeção de uma aeronave `ESTOCADA`, ela ficava `DISPONIVEL`.

## Solução
O sistema guarda a situação anterior (`aeronaves.status_anterior_inspecao`) e devolve a aeronave a `ESTOCADA` quando a última inspeção termina, mesmo que ela tenha sido inativada e reativada nesse período.

As demais situações seguem a RN-15, porque as panes podem mudar durante a inspeção.

**Observação:** a tela não oferece aeronave estocada ao abrir inspeção. O caso só ocorria pela API.

## Verificação
`tests/unit/test_inspecoes_regras.py`: com e sem pane, com duas inspeções e com inativação no meio.
