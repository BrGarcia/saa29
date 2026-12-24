# LC-57 · P/N errado na carga de regras

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
A regra do MDP apontava para o P/N `MA902B-02`, que o cadastro inicial não cria. A regra nunca nascia.

## Solução
A carga usa `MA902B-01`. Ela só roda em banco novo de desenvolvimento.

**No banco atual nada muda:** o MDP segue sem regra. Se ele tiver controle periódico, cadastre em **Configurações**.

## Verificação
`tests/unit/test_vencimentos_regras.py`: todos os P/Ns das regras existem no cadastro inicial.
