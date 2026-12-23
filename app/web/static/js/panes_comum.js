// @ts-check

/**
 * Listas usadas na abertura, na edição e na atribuição de panes.
 * Depende de situacao_efetivo.js.
 */

/**
 * @param {HTMLSelectElement} select
 * @param {{id: string, codigo: string, descricao: string} | null} [atual] - Sistema
 *   já gravado. Entra na lista mesmo se estiver inativo, para não se perder ao salvar.
 * @returns {Promise<void>}
 */
async function preencherSistemasAta(select, atual = null) {
    // @ts-ignore
    const sistemas = await apiFetch("/panes/sistemas");
    if (atual && !sistemas.some((s) => s.id === atual.id)) sistemas.push(atual);
    select.replaceChildren(
        new Option("-- Sem sistema definido --", ""),
        ...sistemas.map((s) => new Option(`${s.codigo} - ${s.descricao}`, s.id)),
    );
    select.value = atual ? atual.id : "";
}

/**
 * Lista de militares, com a indisponibilidade de hoje ao lado do nome (LC-110).
 * Só avisa: a escolha continua livre.
 *
 * @param {HTMLSelectElement} select
 * @param {string} textoVazio
 * @returns {Promise<void>}
 */
async function preencherResponsaveis(select, textoVazio) {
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
