# LC-14 · Textos inseridos na tela sem proteção

> **Etapa:** 1 · **Em andamento desde:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
Várias telas colocam dados do banco em `innerHTML` ou em atributos sem tratar o texto. A CSP impede que um script execute, mas não que um texto com `<` ou aspas desmonte a página.

A função comum `escapeHtml` também tinha uma falha: não tratava aspas, e por isso não protegia atributos.

## Solução
**Base corrigida nesta etapa:** `escapeHtml`, em `app.js`, passou a tratar aspas. A regra do projeto é usar `textContent` e `createElement`; quando o HTML for montado como texto, todo dado passa por `escapeHtml`.

**Falta corrigir as telas**, cada uma na sua etapa:

- [x] `aeronaves.js` (3), na etapa 3
- [x] `inventario.js` e prévia da planilha em `configuracoes.js` (4), na etapa 4
- [x] `vencimentos.js` (5), na etapa 5
- [ ] `inspecoes.js` e `inspecao_detalhe.js` (7)

## Verificação
Conferido no Chrome: um texto com `<`, `"` e `'` aparece igual ao digitado, no corpo e em atributo.
