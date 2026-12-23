# PDF.js oficial (visualizador completo)

Visualizador das telas de manuais (`/manuais/doc/...`), aberto numa moldura.

- **Versão:** 6.5.438, distribuição *legacy*: <https://github.com/mozilla/pdf.js/releases/tag/v6.5.438>
- **SHA-256 do zip:** `55138aa33b5f1f6f68809895338b947f395f344eb6381d424b2420d6daa6a844`
- **Retirados:** arquivos `.map`, `debugger.*`, o PDF de exemplo e os idiomas fora `pt-BR` e `en-US`.
- **Nenhum arquivo foi alterado.** Os ajustes do SAA29 ficam em `app/web/static/js/manuais/` e em `app/web/static/css/manuais_visualizador.css`.

Para atualizar: baixar o zip *legacy*, conferir o SHA-256, repetir as retiradas, trocar os dados acima e abrir, na tela, um manual, um link entre PDFs, a impressão e as miniaturas.

O diretório `app/web/static/js/pdfjs/` é o do módulo antigo de publicações e sai com ele (etapa 10.6).
