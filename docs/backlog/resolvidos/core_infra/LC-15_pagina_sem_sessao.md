# LC-15 · Detalhes de pane e inspeção sem sessão mostravam JSON

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
Quem abria `/panes/{id}/detalhes` ou `/inspecoes/{id}/detalhes` sem sessão via um texto técnico (JSON 401), em vez da tela de login. O sistema separava página de API pelo começo do endereço, e essas duas páginas têm o mesmo começo da API.

## Solução
O tratamento de erros, em `app/shared/core/exceptions.py`, agora também olha se a rota devolve uma página. Se devolver, leva ao login. A API continua respondendo em JSON.

## Verificação
`tests/unit/test_core_base.py`: as duas páginas redirecionam, e `/panes/` e `/inspecoes/` seguem com 401.
