// @ts-check

/**
 * Listas usadas na abertura, na edição e na atribuição de panes.
 * Depende de situacao_efetivo.js.
 */

/**
 * Primeiro os cinco que a oficina mais usa, depois os outros, por número.
 *
 * @param {HTMLSelectElement} select
 * @param {{id: string, codigo: string, descricao: string} | null} [atual] - Sistema
 *   já gravado. Entra na lista mesmo se estiver inativo, para não se perder ao salvar.
 * @param {string} [oficina] - Oficina de origem da pane; sem ela, valem as da pessoa.
 * @returns {Promise<void>}
 */
async function preencherSistemasAta(select, atual = null, oficina = "") {
    // @ts-ignore
    const sistemas = await apiFetch(`/panes/sistemas${oficina ? `?oficina=${encodeURIComponent(oficina)}` : ""}`);
    if (atual && !sistemas.some((s) => s.id === atual.id)) sistemas.push(atual);
    const grupo = (rotulo, itens) => {
        const g = document.createElement("optgroup");
        g.label = rotulo;
        g.append(...itens.map((s) => new Option(`${s.codigo} - ${s.descricao}`, s.id)));
        return g;
    };
    const usados = sistemas.filter((s) => s.mais_usado);
    const outros = sistemas.filter((s) => !s.mais_usado);
    select.replaceChildren(
        new Option("-- Sem sistema definido --", ""),
        ...(usados.length ? [grupo("Mais usados", usados)] : []),
        grupo(usados.length ? "Outros" : "Todos", outros),
    );
    select.value = atual ? atual.id : "";
}

/**
 * Oficinas da pane, para a lista e o detalhe. Vazio quando a tela não precisa dizer.
 *
 * @param {{oficinas: string[]}} pane
 * @returns {string} HTML
 */
function etiquetasDaPane(pane) {
    return Oficinas.mostrarNoRegistro("PANES", pane.oficinas) ? Oficinas.etiquetas(pane.oficinas) : "";
}

/**
 * Lista de militares, com a indisponibilidade de hoje ao lado do nome (LC-110).
 * Só avisa: a escolha continua livre.
 *
 * @param {HTMLSelectElement} select
 * @param {string} textoVazio
 * @param {string[]} oficinas - Só entra quem atua em uma delas.
 * @returns {Promise<void>}
 */
async function preencherResponsaveis(select, textoVazio, oficinas) {
    const [usuarios] = await Promise.all([
        // @ts-ignore
        apiFetch("/auth/usuarios"),
        // Sem o Calendário, a lista continua funcionando.
        // @ts-ignore
        carregarIndisponiveis().catch(() => {}),
    ]);
    select.replaceChildren(new Option(textoVazio, ""));
    usuarios
        .filter((u) => ["MANTENEDOR", "ENCARREGADO"].includes(u.funcao))
        .filter((u) => u.oficinas.some((o) => oficinas.includes(o)))
        .forEach((u) => {
            const nome = [u.posto, u.nome].filter(Boolean).join(" ") + (u.trigrama ? ` - ${u.trigrama}` : "");
            // @ts-ignore
            const { texto, indisponivel } = situacaoHoje(u);
            const opcao = new Option(indisponivel ? `${nome} (${texto})` : nome, u.id);
            if (indisponivel) opcao.dataset.situacao = texto;
            select.appendChild(opcao);
        });
    select.dispatchEvent(new Event("change"));
}

/**
 * @param {HTMLSelectElement} select
 * @param {HTMLElement} aviso
 * @returns {void}
 */
function ligarAvisoIndisponivel(select, aviso) {
    select.addEventListener("change", () => {
        const situacao = select.selectedOptions[0]?.dataset.situacao;
        aviso.hidden = !situacao;
        aviso.textContent = situacao ? `Indisponível hoje: ${situacao}. Você pode atribuir mesmo assim.` : "";
    });
}
