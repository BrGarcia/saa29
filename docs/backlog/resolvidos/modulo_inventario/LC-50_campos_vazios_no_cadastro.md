# LC-50 · Cadastro aceitava texto vazio

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
Posição, P/N e número de série aceitavam só espaços. Descrição e ordem de exibição, depois de preenchidas, não podiam ser apagadas. O histórico aceitava pedir qualquer quantidade de linhas.

## Solução
Texto vazio é recusado com o nome do campo. Descrição e ordem podem ser apagadas no formulário. O histórico devolve até 200 linhas por consulta.

## Verificação
`tests/unit/test_inventario_regras.py` e Chrome, apagando a descrição de uma posição.
