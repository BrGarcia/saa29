// @ts-check

/**
 * static/js/oficinas.js
 * O que as telas precisam saber das oficinas (ADR-007): em quais a pessoa atua,
 * quais só consulta e as etiquetas BET e BEI. Isto só decide o que mostrar; quem
 * barra o acesso é o servidor.
 *
 * Com uma só oficina ativa, nada de oficina aparece nas telas.
 */

/**
 * @typedef {{sigla: string, nome: string}} Oficina
 * @typedef {"PANES" | "INSPECOES" | "INVENTARIO" | "VENCIMENTOS" | "PEDIDOS" | "CIENCIA"} Janela
 */

const Oficinas = (() => {
    /** @type {Record<Janela, string>} */
    const JANELAS = {
        PANES: "Panes",
        INSPECOES: "Inspeções",
        INVENTARIO: "Inventário",
        VENCIMENTOS: "Vencimentos",
        PEDIDOS: "Pedidos",
        CIENCIA: "Ciência",
    };

    /** @returns {any} Dados da sessão guardados por `guardarSessao` (app.js). */
    function sessao() {
        try {
            return JSON.parse(localStorage.getItem("saa29_user") || "{}");
        } catch (e) {
            return {};
        }
    }

    /** @returns {Oficina[]} Oficinas ativas no sistema. */
    const ativas = () => sessao().oficinas_ativas || [];

    /** @returns {boolean} true se há mais de uma oficina ativa. */
    const varias = () => ativas().length > 1;

    /** @returns {string[]} Siglas em que a pessoa atua. */
    const atua = () => sessao().oficinas || [];

    /**
     * Oficinas que a pessoa vê em uma janela, na ordem do cadastro.
     * @param {Janela} janela
     * @returns {Oficina[]}
     */
    function visiveis(janela) {
        const consultas = sessao().consultas || [];
        return ativas().filter((o) => atua().includes(o.sigla)
            || consultas.some((/** @type {any} */ c) => c.oficina === o.sigla && c.janela === janela));
    }

    /**
     * @param {Janela} janela
     * @returns {boolean} true se a tela precisa dizer de qual oficina é cada registro.
     */
    const mostrarEtiquetas = (janela) => visiveis(janela).length > 1;

    /**
     * @param {string | null | undefined} sigla
     * @returns {string}
     */
    const nome = (sigla) => ativas().find((o) => o.sigla === sigla)?.nome || sigla || "Sem oficina";

    /**
     * Etiquetas em pill, só com contorno. Sigla desconhecida usa a cor neutra.
     * @param {(string | null | undefined)[]} siglas
     * @returns {string} HTML
     */
    function etiquetas(siglas) {
        return siglas.map((s) => s
            ? `<span class="oficina-pill" data-oficina="${escapeHtml(s)}" title="${escapeHtml(nome(s))}">${escapeHtml(s)}</span>`
            : '<span class="oficina-pill">Sem oficina</span>').join(" ");
    }

    /**
     * Faixa lateral com a cor da oficina. Com duas, metade de cada cor.
     * @param {HTMLElement} elemento Linha de tabela ou cartão.
     * @param {(string | null | undefined)[]} siglas
     * @returns {void}
     */
    function faixa(elemento, siglas) {
        const doCadastro = siglas.filter(Boolean);
        if (!doCadastro.length) return;
        elemento.classList.add("oficina-faixa");
        elemento.dataset.oficina = String(doCadastro[0]);
        elemento.dataset.oficinaOutra = String(doCadastro[1] || doCadastro[0]);
    }

    /**
     * Enche um `<select>` com oficinas.
     * @param {HTMLSelectElement} select
     * @param {string[]} siglas
     * @param {string} [vazio] Texto da opção em branco; sem ele, não há opção em branco.
     * @returns {void}
     */
    function preencherSelect(select, siglas, vazio) {
        const opcoes = siglas.map((s) => new Option(`${s} - ${nome(s)}`, s));
        select.replaceChildren(...(vazio === undefined ? [] : [new Option(vazio, "")]), ...opcoes);
    }

    return { JANELAS, ativas, varias, atua, visiveis, mostrarEtiquetas, nome, etiquetas, faixa, preencherSelect };
})();
