# LC-99 · `cleanup_production.py` apaga todas as panes, inspeções e itens

> **Etapa:** 0 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-00-preparacao`

## Problema
O script dizia remover dados "de teste", mas apagava **todas** as panes, inspeções e itens de equipamento do banco configurado, sem pedir confirmação.

## Solução
O script foi movido para `docs/legacy/scripts/cleanup_production.py`, por decisão do responsável, como histórico. Só mover não bastava, porque ele ainda poderia ser executado. Por isso, ganhou uma trava no início: ao ser chamado, encerra com um aviso antes de abrir o banco.

Nenhum código, teste ou rotina do projeto usava o script.

## Verificação
`tests/architecture/test_repositorio_limpo.py` confirma, sem executar o script, que a trava é a primeira instrução do arquivo.
