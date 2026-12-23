# LC-94 · Busca não ignorava acentos

> **Etapas:** 1 a 10 · **Resolvido em:** 23/12/2026 · **Branch final:** `feature/etapa-10-manuais-a29`

## Problema
No SQLite, `lower` e `LIKE` só tratam letras sem acento. Procurar "ELÉTRICO" não encontrava "elétrico", e "inspecao" não encontrava "Inspeção".

## Solução
**Base criada nesta etapa,** em `app/shared/core/db_utils.py`: a função `sem_acento` é publicada no SQLite a cada conexão, e `contem_texto(coluna, termo)` monta a busca. Nenhum dado gravado muda.

**Adotada nas buscas**, cada uma na sua etapa:

- [x] Equipamentos (4), na etapa 4
- [x] Panes (6), na etapa 6
- [x] Pedidos (8), na etapa 8
- [x] Publicações avulsas (10.2)
- [x] Manuais (10.2): o índice do módulo novo já ignora acento

A busca do módulo antigo de manuais não foi alterada, porque ele sai na etapa 10.6.

## Verificação
`tests/unit/test_core_base.py`: com e sem acento, maiúsculas, `%` digitado pelo usuário, valor vazio e a conexão real da aplicação. `tests/unit/test_publicacoes_avulsas.py`: título e ementa com e sem acento.
