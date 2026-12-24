# LC-11 · Respostas de erro saíam sem a CSP

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
O middleware que envia a CSP era o mais interno. As respostas geradas pelos outros, como a recusa do CSRF (403) e a de host inválido (400), saíam sem os cabeçalhos de segurança. O erro 500 também.

## Solução
- O middleware de segurança passou a ser o mais externo, em `app/bootstrap/main.py`.
- O erro 500 é respondido fora de todos os middlewares. Por isso, os cabeçalhos viraram a função `aplicar_headers_seguranca`, que o tratamento de erros também chama.

**A política em si não mudou.**

## Verificação
`tests/unit/test_core_base.py`: 200, 403, 404 e 500 com CSP. Os casos de 403 e 500 falhavam antes da correção.
