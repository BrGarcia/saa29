/* Impressão com rodapé de cópia não controlada.
 *
 * O PDF.js imprime desenhando cada página como imagem num div.printedPage dentro de
 * #printContainer e só então chama a impressão do navegador. Um observador acrescenta a cada
 * página, assim que ela entra, a linha
 *
 *   CÓPIA NÃO CONTROLADA — … · manual · revisão · arquivo · impresso em dd/mm/aaaa hh:mm · página N de M
 *
 * (o aviso vem de config/manuais/impressao.toml; vazio = rodapé desligado). O estilo — a página encolhe
 * alguns milímetros para o rodapé não cobrir o conteúdo — está em
 * manuais_visualizador.css.
 *
 * Ctrl/Cmd+P com o foco na barra do sistema imprimiria a moldura cortada: vai para a
 * impressão do visualizador.
 */
(() => {
  "use strict";

  const quadro = document.getElementById("quadro");
  if (!quadro) return;
  const dados = document.body.dataset;
  const aviso = dados.rodape || "";
  let app = null;
  let momento = null; // data e hora desta impressão: a mesma em todas as páginas

  const dois = (x) => String(x).padStart(2, "0");
  function quando(d) {
    return `${dois(d.getDate())}/${dois(d.getMonth() + 1)}/${d.getFullYear()} ${dois(d.getHours())}:${dois(d.getMinutes())}`;
  }

  function texto(n, total) {
    return [
      aviso,
      dados.manual,
      dados.revisao,
      dados.nome,
      `impresso em ${quando(momento || new Date())}`,
      `página ${n} de ${total}`,
    ]
      .filter(Boolean)
      .join(" · ");
  }

  function vigiar(janela) {
    const recipiente = janela.document.getElementById("printContainer");
    if (!recipiente || !aviso) return;
    new janela.MutationObserver((mudancas) => {
      for (const m of mudancas) {
        for (const no of m.addedNodes) {
          if (!(no instanceof janela.HTMLElement) || !no.classList.contains("printedPage")) continue;
          if (no.querySelector(".rodape-impressao")) continue;
          const n = [...recipiente.children].indexOf(no) + 1;
          const linha = janela.document.createElement("div");
          linha.className = "rodape-impressao";
          linha.textContent = texto(n, app?.pagesCount || n);
          no.append(linha);
        }
      }
    }).observe(recipiente, { childList: true });
  }

  document.addEventListener("webviewerloaded", (evento) => {
    const janela = evento.detail?.source;
    if (!janela || janela !== quadro.contentWindow) return;
    app = janela.PDFViewerApplication;
    if (aviso) document.documentElement.dataset.rodapeImpressao = "1";
    app.initializedPromise.then(() => {
      vigiar(janela);
      app.eventBus.on("beforeprint", () => (momento = new Date()));
      app.eventBus.on("afterprint", () => (momento = null));
    });
  });

  // Ctrl/Cmd+P fora da moldura: a impressão do documento, não a da página do sistema.
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "p") {
      if (!app?.triggerPrinting) return;
      e.preventDefault();
      app.triggerPrinting();
    }
  });
})();
