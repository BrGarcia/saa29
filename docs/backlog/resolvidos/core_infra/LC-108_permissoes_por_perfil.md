# LC-108 · Permissões diferentes da matriz de perfis

> **Etapas:** 3, 4 e 7 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-07-inspecoes`

## Problema
A matriz antiga de permissões e a API divergiam em quatro pontos. Faltava o responsável dizer qual valia.

## Solução
Decisões do responsável, em 22/12/2026:

| Ação | Decisão | Etapa |
|---|---|:-:|
| Ativar ou inativar aeronave | O Inspetor **não** pode, para evitar mudança acidental | 3 |
| Ajustar número de série no inventário | O Mantenedor **pode**, inclusive transferir de outra aeronave | 4 |
| Executar tarefa do checklist | O Inspetor **pode**. O nome de quem executou fica registrado | 7 |
| Gerenciar tipos e catálogo de inspeção | Fica como está: a API aceita Encarregado e Administrador, e a tela, em Configurações, abre só para o Administrador | 7 |

A matriz atual está em [`RBAC.md`](../../../architecture/RBAC.md).

## Verificação
Testes das etapas 3 e 4 e `tests/unit/test_inspecoes_regras.py`, com o Inspetor. Chrome, como Inspetor.
