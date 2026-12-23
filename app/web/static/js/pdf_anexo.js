/**
 * Mostra um PDF anexado, página por página, em <canvas> (LC-10).
 *
 * `X-Frame-Options: DENY` impede qualquer <iframe>, mesmo do próprio sistema.
 * O PDF.js é o mesmo do módulo Publicações; a CSP não muda.
 */
import { GlobalWorkerOptions, getDocument } from "/static/js/pdfjs/pdf.min.mjs";

GlobalWorkerOptions.workerSrc = "/static/js/pdfjs/pdf.worker.min.mjs";

/**
 * @param {string} url
 * @param {HTMLElement} destino
 * @returns {Promise<void>}
 */
export async function mostrarPdf(url, destino) {
    const carga = getDocument({ url });
    try {
        const documento = await carga.promise;
        const caixa = document.createElement("div");
        caixa.className = "anexo-pdf";
        destino.replaceChildren(caixa);

        for (let numero = 1; numero <= documento.numPages; numero++) {
            if (!caixa.isConnected) return; // a janela foi fechada
            const pagina = await documento.getPage(numero);
            const largura = caixa.clientWidth * (window.devicePixelRatio || 1);
            const viewport = pagina.getViewport({ scale: largura / pagina.getViewport({ scale: 1 }).width });
            const canvas = document.createElement("canvas");
            canvas.width = viewport.width;
            canvas.height = viewport.height;
            caixa.appendChild(canvas);
            await pagina.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;
        }
    } finally {
        carga.destroy(); // o PDF.js 6 não tem mais `documento.destroy()`
    }
}
