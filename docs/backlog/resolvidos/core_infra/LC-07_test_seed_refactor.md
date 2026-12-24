# LC-07 · `test_seed_refactor.py` apaga dados do banco configurado

> **Etapa:** 0 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-00-preparacao`

## Problema
Apesar do nome, o script não era um teste isolado. Ele apagava `slots_inventario` e `modelos_equipamento` do banco em uso, confirmava a operação e só depois tentava recriar os dados, o que falhava. Em uma cópia do banco local, restaram 1455 referências órfãs.

## Solução
O script foi movido para `docs/legacy/scripts/test_seed_refactor.py`, por decisão do responsável, como histórico. Só mover não bastava, porque ele ainda poderia ser executado. Por isso, ganhou uma trava no início: ao ser chamado, encerra com um aviso antes de abrir o banco.

Nenhum código, teste ou rotina do projeto usava o script.

## Verificação
`tests/architecture/test_repositorio_limpo.py` confirma, sem executar o script, que a trava é a primeira instrução do arquivo.
