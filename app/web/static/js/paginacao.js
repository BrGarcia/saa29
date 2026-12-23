// @ts-check

/**
 * Paginação das listas, com "Mostrando 1–25 de 80 registros" (LC-37).
 * Usa os elementos #pagination-info e #pagination-controls da página.
 *
 * @param {{skip: number, limit: number, total: number}} estado
 * @param {() => void} recarregar - Busca a lista de novo, já com `estado.skip` mudado.
 * @returns {void}
 */
function renderizarPaginacao(estado, recarregar) {
    const info = document.getElementById("pagination-info");
    const controles = document.getElementById("pagination-controls");
    if (!info || !controles) return;

    const totalPaginas = Math.max(1, Math.ceil(estado.total / estado.limit));
    const paginaAtual = Math.floor(estado.skip / estado.limit) + 1;

    const inicio = estado.total === 0 ? 0 : estado.skip + 1;
    const fim = Math.min(estado.skip + estado.limit, estado.total);
    info.textContent = `Mostrando ${inicio}–${fim} de ${estado.total} registros`;

    /**
     * @param {string} texto
     * @param {number} pagina
     * @param {string} rotulo
     */
    const botao = (texto, pagina, rotulo) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "page-btn" + (texto === String(paginaAtual) ? " active" : "");
        btn.textContent = texto;
        btn.setAttribute("aria-label", rotulo);
        btn.disabled = pagina < 1 || pagina > totalPaginas;
        btn.addEventListener("click", () => {
            estado.skip = (pagina - 1) * estado.limit;
            recarregar();
        });
        return btn;
    };

    const janela = 5;
    const fimJanela = Math.min(totalPaginas, Math.max(1, paginaAtual - 2) + janela - 1);
    const inicioJanela = Math.max(1, fimJanela - janela + 1);

    controles.replaceChildren(botao("‹", paginaAtual - 1, "Página anterior"));
    for (let p = inicioJanela; p <= fimJanela; p++) {
        controles.appendChild(botao(String(p), p, `Página ${p}`));
    }
    controles.appendChild(botao("›", paginaAtual + 1, "Próxima página"));
}
