# PDF.js dos anexos das panes

Usado só por `pdf_anexo.js`. Os manuais usam outra cópia, com o visualizador completo, em `app/web/static/vendor/pdfjs/`.

Vendorizado (não via CDN) porque a CSP do projeto é `script-src 'self'` —
`docs/methodology/CSP.md` documenta o motivo e o delta necessário para o
worker.

| | |
|---|---|
| Pacote | `pdfjs-dist` |
| Versão | `6.2.108` |
| Licença | Apache-2.0 (`LICENSE-pdfjs.txt`, verbatim do pacote npm) |
| Origem | `https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-6.2.108.tgz`, `package/build/` |
| Arquivos | `pdf.min.mjs` (API principal, ES module) + `pdf.worker.min.mjs` (worker de parsing/renderização, carregado via `GlobalWorkerOptions.workerSrc`) |

Não inclui `cmaps/` nem `standard_fonts/` (usados para CJK e substituição de
fontes não embutidas). Um PDF que dependa disso pode aparecer com uma fonte
parecida, e não a exata. Se isso acontecer na prática, adicionar
`package/web/cmaps/` e `package/build/standard_fonts/` do mesmo tarball.

## Atualizar a versão

1. Baixar `https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-<versao>.tgz`.
2. Extrair `package/build/pdf.min.mjs`, `package/build/pdf.worker.min.mjs` e
   `package/LICENSE` (renomeado para `LICENSE-pdfjs.txt`).
3. Atualizar a tabela acima.
4. Testar a abertura de um anexo em PDF numa pane antes de commitar — mudança de major
   version do pdfjs-dist já quebrou API pública em versões passadas.
