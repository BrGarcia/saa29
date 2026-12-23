# LC-94 · Busca não ignorava acentos

> **Etapa:** 1 · **Em andamento desde:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
No SQLite, `lower` e `LIKE` só tratam letras sem acento. Procurar "ELÉTRICO" não encontrava "elétrico", e "inspecao" não encontrava "Inspeção".

## Solução
**Base criada nesta etapa,** em `app/shared/core/db_utils.py`: a função `sem_acento` é publicada no SQLite a cada conexão, e `contem_texto(coluna, termo)` monta a busca. Nenhum dado gravado muda.

**Falta adotar nas buscas**, cada uma na sua etapa:

- [x] Equipamentos (4), na etapa 4
- [x] Panes (6), na etapa 6
- [x] Pedidos (8), na etapa 8
- [ ] Publicações (10)

## Verificação
`tests/unit/test_core_base.py`: com e sem acento, maiúsculas, `%` digitado pelo usuário, valor vazio e a conexão real da aplicação.
