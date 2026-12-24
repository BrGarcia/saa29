# LC-59 · Matriz sem formato declarado

> **Etapa:** 5 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-05-vencimentos`

## Problema
A rota `/vencimentos/matriz` não declarava o formato da resposta, e o modelo escrito para ela não era usado.

## Solução
A rota usa `MatrizVencimentosOut`, que passou a incluir a periodicidade de cada controle.

## Verificação
`tests/unit/test_vencimentos_regras.py` valida a resposta com o modelo.
