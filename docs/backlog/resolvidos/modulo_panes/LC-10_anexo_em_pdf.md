# LC-10 · Anexo em PDF não abria

> **Etapa:** 6 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-06-panes`

## Problema
A janela de visualização usava `<iframe>`, que o sistema proíbe em todas as páginas (`X-Frame-Options: DENY`). O PDF ficava em branco, sem aviso.

## Solução
O PDF é desenhado na própria janela, página por página, com o PDF.js que o módulo Publicações já usa. A CSP não mudou.

- A janela ganhou o botão **Baixar**, para PDF e foto.
- Se o arquivo não puder ser mostrado, uma mensagem orienta a baixá-lo.

## Verificação
Chrome: PDF de duas páginas anexado, aberto, fechado e reaberto, sem aviso de CSP no console.
