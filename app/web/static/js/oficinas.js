// @ts-check

/**
 * static/js/oficinas.js
 * O que as telas precisam saber das oficinas (ADR-007): em quais a pessoa atua,
 * quais só consulta e as etiquetas ELT e ELE. Isto só decide o que mostrar; quem
 * barra o acesso é o servidor.
 *
 * Com uma só oficina ativa, nada de oficina aparece nas telas.
 *
 * As pills da barra superior estreitam as listas e os totais da tela em que aparecem. Pode
 * marcar mais de uma; com nenhuma ou todas marcadas, aparece tudo. A escolha vai em toda
 * leitura de `apiFetch` (app.js), e cada login começa sem nenhuma marcada.
 */

/**
 * @typedef {{sigla: string, nome: string}} Oficina
 * @typedef {"PANES" | "INSPECOES" | "INVENTARIO" | "VENCIMENTOS" | "PEDIDOS" | "CIENCIA"} Janela
 */

const Oficinas = (() => {
    const SELETOR = "saa29_oficina";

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

    /** @type {Promise<void> | null} */
    let conferencia = null;

    /**
     * Confere a sessão uma vez por página: o acesso pode ter mudado depois do login. As telas
     * do computador já fazem isso em auth_check.js; as do celular, não. Sem rede, vale a guardada.
     * @returns {Promise<void>}
     */
    function garantir() {
        conferencia ??= obterSessao() // app.js
            .then((dados) => { if (dados) guardarSessao(dados); }) // app.js
            .catch((e) => console.warn("Sessão não conferida:", e));
        return conferencia;
    }

    /** @returns {Oficina[]} Oficinas ativas no sistema. */
    const ativas = () => sessao().oficinas_ativas || [];

    /** @returns {boolean} true se há mais de uma oficina ativa. */
    const varias = () => ativas().length > 1;

    /** @returns {string[]} Siglas em que a pessoa atua. */
    const atua = () => sessao().oficinas || [];

    /**
     * @param {string} sigla
     * @returns {boolean} false se a pessoa só consulta os registros da oficina.
     */
    const podeAlterar = (sigla) => atua().includes(sigla);

    /**
     * Oficinas que a pessoa pode ver em uma janela, na ordem do cadastro.
     * @param {string} janela Vazio vale para qualquer uma.
     * @returns {Oficina[]}
     */
    function permitidas(janela) {
        const consultas = sessao().consultas || [];
        return ativas().filter((o) => atua().includes(o.sigla)
            || consultas.some((/** @type {any} */ c) => c.oficina === o.sigla && (!janela || c.janela === janela)));
    }

    /** @returns {Oficina[]} Opções do seletor desta página; vazio se ela não tem seletor. */
    function opcoesDoSeletor() {
        const seletor = document.getElementById("seletor-oficina");
        const opcoes = seletor ? permitidas(seletor.dataset.janela || "") : [];
        return opcoes.length > 1 ? opcoes : [];
    }

    /** @returns {string[]} Siglas marcadas no seletor; vazio sem nenhuma e nas telas sem ele. */
    function selecionadas() {
        const marcadas = (localStorage.getItem(SELETOR) || "").split(",");
        return opcoesDoSeletor().map((o) => o.sigla).filter((s) => marcadas.includes(s));
    }

    /**
     * Marca ou desmarca uma oficina e recarrega a tela.
     * @param {string} sigla
     * @returns {void}
     */
    function alternar(sigla) {
        const antes = selecionadas();
        const depois = antes.includes(sigla) ? antes.filter((s) => s !== sigla) : [...antes, sigla];
        localStorage.setItem(SELETOR, depois.join(","));
        window.location.reload();
    }

    /**
     * As permitidas, estreitadas pelo seletor.
     * @param {Janela} janela
     * @returns {Oficina[]}
     */
    function visiveis(janela) {
        const marcadas = selecionadas();
        return permitidas(janela).filter((o) => !marcadas.length || marcadas.includes(o.sigla));
    }

    /**
     * Nome no alto da tela e seletor. Quem atua em uma oficina só lê o nome dela.
     * @returns {void}
     */
    function montarBarra() {
        const titulo = document.getElementById("nome-sistema");
        const marcadas = selecionadas();
        const uma = [marcadas, atua()].find((siglas) => siglas.length === 1);
        if (titulo) titulo.textContent = `${uma ? nome(uma[0]) : "Manutenção"} A-29`;

        const seletor = document.getElementById("seletor-oficina");
        if (!seletor) return;
        const opcoes = opcoesDoSeletor();
        seletor.hidden = !opcoes.length;
        seletor.replaceChildren(...opcoes.map((o) => {
            const botao = document.createElement("button");
            botao.type = "button";
            botao.textContent = o.sigla;
            botao.title = o.nome;
            botao.dataset.oficina = o.sigla;
            botao.setAttribute("aria-pressed", String(marcadas.includes(o.sigla)));
            botao.addEventListener("click", () => alternar(o.sigla));
            return botao;
        }));
    }

    /**
     * @param {Janela} janela
     * @returns {boolean} true se a tela precisa dizer de qual oficina é cada registro.
     */
    const mostrarEtiquetas = (janela) => visiveis(janela).length > 1;

    /**
     * A mesma pergunta para um registro que pode ser de mais de uma, como a pane em conjunto.
     * @param {Janela} janela
     * @param {string[]} siglas
     * @returns {boolean}
     */
    const mostrarNoRegistro = (janela, siglas) => varias() && (mostrarEtiquetas(janela) || siglas.length > 1);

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

    /**
     * Uma caixa de marcar por oficina.
     * @param {HTMLElement} destino
     * @param {string[]} siglas
     * @param {string[]} [marcadas]
     * @returns {void}
     */
    function preencherCaixas(destino, siglas, marcadas = []) {
        destino.replaceChildren(...siglas.map((s) => {
            const rotulo = document.createElement("label");
            const caixa = document.createElement("input");
            caixa.type = "checkbox";
            caixa.value = s;
            caixa.checked = marcadas.includes(s);
            rotulo.append(caixa, ` ${nome(s)} (${s})`);
            return rotulo;
        }));
    }

    /**
     * @param {HTMLElement} destino
     * @returns {string[]} Siglas marcadas em `preencherCaixas`.
     */
    const caixasMarcadas = (destino) => [...destino.querySelectorAll("input:checked")]
        .map((c) => /** @type {HTMLInputElement} */ (c).value);

    return {
        JANELAS, garantir, ativas, varias, atua, podeAlterar, visiveis, selecionadas, montarBarra, mostrarEtiquetas, mostrarNoRegistro, nome,
        etiquetas, faixa, preencherSelect, preencherCaixas, caixasMarcadas,
    };
})();

Oficinas.montarBarra();
