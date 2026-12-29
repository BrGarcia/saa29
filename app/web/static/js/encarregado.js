/**
 * app/web/static/js/encarregado.js
 * Ciência de Alterações — lista pendências (RN-ENC-01/02), registra e desfaz
 * ciência (RN-ENC-03/04), de um item ou de uma categoria inteira. Módulo é read-only sobre os dados de origem: a
 * única escrita é POST/DELETE em /api/v1/encarregado/ciencia.
 *
 * Quem vê mais de uma oficina tem um bloco para cada: a consulta, o corte de 100 itens e o
 * "Dar ciência em todos" são sempre de uma por vez.
 */
(function () {
    "use strict";

    const CATEGORIAS = ["PANES", "INSPECAO", "INVENTARIO", "VENCIMENTOS"];

    // MotivoMovimentacao (app/shared/core/enums.py)
    const MOTIVOS = [
        ["RETIRADA_TEMPORARIA", "Retirada temporária"],
        ["TROCA_EXPERIMENTAL", "Troca experimental"],
        ["PANE_CONFIRMADA", "Pane confirmada"],
        ["CORRECAO_SN", "Correção de S/N"],
    ];

    const totalEl = document.getElementById("enc-total");
    if (!totalEl) return; // página não é esta

    const undoBar = document.getElementById("enc-undo-bar");
    const undoTexto = document.getElementById("enc-undo-texto");
    const undoBtn = document.getElementById("enc-undo-btn");

    /** @type {string[]} Ciências que o botão Desfazer retira. */
    let ultimasCiencias = [];
    let undoTimeout = null;

    /**
     * Cartões já montados, por alteração. A lista é recarregada a cada ciência; reaproveitar o
     * cartão mantém o que foi escrito nele, inclusive depois do Desfazer.
     * @type {Map<string, {el: HTMLElement, conteudo: string}>}
     */
    const cartoes = new Map();

    function podeDarCiencia(oficina) {
        // ADMINISTRADOR também passa: window.hasPermission trata ADMINISTRADOR
        // como acesso total independente do papel exigido (auth_check.js).
        return typeof window.hasPermission === "function" && window.hasPermission("ENCARREGADO")
            && Oficinas.podeAlterar(oficina);
    }

    /** O bloco da oficina, criado na primeira vez. O título só aparece se houver mais de uma. */
    function blocoDa(oficina, varias) {
        const area = document.getElementById("enc-oficinas");
        let bloco = area.querySelector(`.enc-oficina[data-oficina="${CSS.escape(oficina)}"]`);
        if (bloco) return bloco;
        bloco = document.getElementById("enc-modelo").content.firstElementChild.cloneNode(true);
        bloco.dataset.oficina = oficina;
        const titulo = bloco.querySelector(".enc-oficina-titulo");
        titulo.hidden = !varias;
        titulo.innerHTML = `${escapeHtml(Oficinas.nome(oficina))} ${Oficinas.etiquetas([oficina])}`;
        area.appendChild(bloco);
        return bloco;
    }

    function formatarData(iso) {
        if (!iso) return "—";
        const d = new Date(iso);
        if (Number.isNaN(d.getTime())) return iso;
        return d.toLocaleString("pt-BR", {
            day: "2-digit", month: "2-digit", year: "numeric",
            hour: "2-digit", minute: "2-digit",
        });
    }

    function iconeCheck() {
        return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            + 'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            + '<path d="M20 6L9 17l-5-5"></path></svg>';
    }

    function camposHtml(categoria) {
        const opcoes = MOTIVOS.map(([valor, nome]) => `<option value="${valor}">${nome}</option>`).join("");
        const motivo = categoria === "INVENTARIO"
            ? `<select class="form-input" data-campo="motivo" aria-label="Motivo (opcional)">
                   <option value="">Motivo (opcional)</option>${opcoes}
               </select>`
            : "";
        return `
            <div class="enc-card-anotacao">
                ${motivo}
                <input class="form-input" type="text" data-campo="observacao" maxlength="500" autocomplete="off"
                    placeholder="Observação (opcional)" aria-label="Observação (opcional)">
            </div>`;
    }

    /** O que foi preenchido no cartão. Em branco vai como `null`. */
    function anotacaoDe(cardEl) {
        const valor = (campo) => cardEl.querySelector(`[data-campo="${campo}"]`)?.value.trim() || null;
        return { motivo: valor("motivo"), observacao: valor("observacao") };
    }

    function cartaoDe(item) {
        const chave = `${item.evento}:${item.registro_id}`;
        const conteudo = JSON.stringify(item);
        const antigo = cartoes.get(chave);
        if (antigo?.conteudo === conteudo) return antigo.el;
        const el = renderCard(item);
        if (antigo) {
            const escrito = anotacaoDe(antigo.el);
            el.querySelectorAll("[data-campo]").forEach((c) => { c.value = escrito[c.dataset.campo] || ""; });
        }
        cartoes.set(chave, { el, conteudo });
        return el;
    }

    /** Deixa no container só `nos`, nesta ordem, sem mexer nos que já estão no lugar: tirar da
     * página o cartão em edição tiraria o cursor do campo. */
    function sincronizar(container, nos) {
        const ficam = new Set(nos);
        [...container.children].forEach((no) => { if (!ficam.has(no)) no.remove(); });
        nos.forEach((no, i) => {
            if (container.children[i] !== no) container.insertBefore(no, container.children[i] || null);
        });
    }

    function renderCard(item) {
        const podeDar = podeDarCiencia(item.oficina);
        const div = document.createElement("div");
        div.className = podeDar ? "enc-card com-acao" : "enc-card";
        div.dataset.categoria = item.categoria;
        div.dataset.evento = item.evento;
        div.dataset.registroId = item.registro_id;

        const meta = [escapeHtml(item.responsavel_trigrama || "—"), formatarData(item.data_evento)];

        const detalheHtml = item.detalhe
            ? `<div class="enc-card-detalhe">${escapeHtml(item.detalhe)}</div>`
            : "";
        const acaoHtml = podeDar
            ? `${camposHtml(item.categoria)}
            <button type="button" class="enc-btn-visto" data-action="visto" aria-label="Dar ciência" title="Dar ciência">${iconeCheck()}</button>`
            : "";

        div.innerHTML = `
            <div class="enc-card-main">
                <div class="enc-card-linha1">
                    <span class="enc-card-aeronave">${escapeHtml(item.aeronave_matricula || "—")}</span>
                    <span class="enc-card-titulo">${escapeHtml(item.titulo)}</span>
                </div>
                ${detalheHtml}
                <div class="enc-card-meta">${meta.join(" · ")}</div>
            </div>
            ${acaoHtml}
        `;
        return div;
    }

    function renderCategoria(secao, itens, total, oficina) {
        const container = secao.querySelector(".enc-cards");
        const contador = secao.querySelector(".enc-categoria-contador");
        const botaoTodos = secao.querySelector('[data-action="visto-todos"]');

        botaoTodos.hidden = total === 0 || !podeDarCiencia(oficina);
        botaoTodos.dataset.total = String(total);
        const ajuda = secao.querySelector(".enc-ajuda");
        if (ajuda) ajuda.hidden = botaoTodos.hidden;

        contador.textContent = String(total);
        contador.classList.toggle("tem-pendencia", total > 0);

        if (itens.length === 0) {
            container.innerHTML = '<div class="estado-vazio">Nenhuma alteração pendente de ciência.</div>';
            return;
        }
        const nos = itens.map(cartaoDe);
        if (total > itens.length) {
            const aviso = document.createElement("div");
            aviso.className = "enc-aviso-corte";
            aviso.textContent = `Mostrando os ${itens.length} mais recentes de ${total}. `
                + "Os demais aparecem conforme estes recebem ciência.";
            nos.unshift(aviso);
        }
        sincronizar(container, nos);
    }

    /** @returns {Promise<number>} Total pendente na oficina. */
    async function carregarOficina(oficina, varias) {
        const bloco = blocoDa(oficina, varias);
        const secoes = CATEGORIAS.map((c) => bloco.querySelector(`.enc-categoria[data-categoria="${c}"]`));
        try {
            const resposta = await apiFetch(`/api/v1/encarregado/pendentes?oficina=${encodeURIComponent(oficina)}`);
            // Momento da consulta que está na tela. O lote não vai além dele.
            bloco.dataset.consultadoEm = resposta.consultado_em;
            secoes.forEach((secao) => {
                const categoria = secao.dataset.categoria;
                renderCategoria(
                    secao,
                    resposta.itens_por_categoria[categoria] || [],
                    resposta.totais_por_categoria[categoria] || 0,
                    oficina,
                );
            });
            return resposta.total;
        } catch (e) {
            secoes.forEach((secao) => {
                secao.querySelector(".enc-cards").innerHTML = '<div class="estado-vazio">Falha ao carregar.</div>';
            });
            return 0;
        }
    }

    async function carregar() {
        await Oficinas.garantir();
        const oficinas = Oficinas.visiveis("CIENCIA").map((o) => o.sigla);
        const totais = await Promise.all(oficinas.map((o) => carregarOficina(o, oficinas.length > 1)));
        totalEl.textContent = String(totais.reduce((soma, n) => soma + n, 0));
    }

    function esconderUndo() {
        undoBar.style.display = "none";
        ultimasCiencias = [];
        clearTimeout(undoTimeout);
    }

    function mostrarUndo(ids, texto, duracaoMs) {
        ultimasCiencias = ids;
        undoTexto.textContent = texto;
        undoBar.style.display = "flex";
        clearTimeout(undoTimeout);
        undoTimeout = setTimeout(esconderUndo, duracaoMs);
    }

    /** 404 e 409: a lista da tela ficou velha. Em falha de rede, ela fica como está. */
    function recarregarSeMudou(erro) {
        if (erro.status === 404 || erro.status === 409) carregar();
    }

    async function darCiencia(cardEl) {
        const categoria = cardEl.dataset.categoria;
        const evento = cardEl.dataset.evento;
        const registroId = cardEl.dataset.registroId;
        const tituloEl = cardEl.querySelector(".enc-card-titulo");
        const tituloItem = tituloEl ? tituloEl.textContent : "";

        try {
            const ciencia = await apiFetch("/api/v1/encarregado/ciencia", {
                method: "POST",
                body: { categoria, evento, registro_id: registroId, ...anotacaoDe(cardEl) },
            });
            cardEl.classList.add("enc-card-saindo");
            mostrarUndo(ciencia.ids, `Ciência registrada: ${tituloItem}`, 8000);
            setTimeout(carregar, 220);
        } catch (e) {
            recarregarSeMudou(e); // apiFetch já notificou o erro.
        }
    }

    async function darCienciaEmTodos(botao) {
        const { total, nome } = botao.dataset;
        const { categoria } = botao.closest("[data-categoria]").dataset;
        const { oficina, consultadoEm } = botao.closest("[data-oficina]").dataset;
        const deQuem = Oficinas.mostrarEtiquetas("CIENCIA") ? `${nome} da ${Oficinas.nome(oficina)}` : nome;
        const quantos = total === "1" ? "1 item" : `${total} itens`;
        const anotacoes = [...botao.closest(".enc-categoria").querySelectorAll(".enc-card")]
            .map((el) => ({ evento: el.dataset.evento, registro_id: el.dataset.registroId, ...anotacaoDe(el) }))
            .filter((a) => a.motivo || a.observacao);
        const escritos = anotacoes.length ? `\n\nPreenchidos: ${anotacoes.length}. Os demais ficam sem motivo e sem observação.` : "";
        if (!confirm(`Dar ciência em tudo de ${deQuem}?\n\n${quantos}, inclusive os que não aparecem na tela.${escritos}`)) return;

        botao.disabled = true;
        try {
            const { ids, itens } = await apiFetch("/api/v1/encarregado/ciencia/lote", {
                method: "POST",
                body: { categoria, oficina, ate: consultadoEm, anotacoes },
            });
            const feito = itens === 1 ? "1 item" : `${itens} itens`;
            if (ids.length) mostrarUndo(ids, `Ciência registrada em ${feito} de ${deQuem}.`, 20000);
            await carregar();
        } catch (e) {
            recarregarSeMudou(e); // apiFetch já notificou o erro.
        } finally {
            botao.disabled = false;
        }
    }

    async function desfazerUltima() {
        if (!ultimasCiencias.length) return;
        try {
            await apiFetch("/api/v1/encarregado/ciencia/lote/desfazer", {
                method: "POST",
                body: { ids: ultimasCiencias },
            });
            showToast("Ciência desfeita.", "success");
            esconderUndo();
            cartoes.forEach(({ el }) => el.classList.remove("enc-card-saindo"));
            await carregar();
        } catch (e) {
            // apiFetch já notificou o erro.
        }
    }

    document.getElementById("enc-oficinas").addEventListener("click", (e) => {
        const botao = e.target.closest("[data-action]");
        if (botao?.dataset.action === "visto") darCiencia(botao.closest(".enc-card"));
        if (botao?.dataset.action === "visto-todos") darCienciaEmTodos(botao);
    });

    if (undoBtn) undoBtn.addEventListener("click", desfazerUltima);

    // auth_check.js só popula localStorage["saa29_user"] (usado por
    // podeDarCiencia -> window.hasPermission) no seu próprio listener de
    // DOMContentLoaded. Como esta IIFE roda durante o parsing do <script>,
    // chamar carregar() direto aqui poderia, em tese, renderizar os cards
    // antes desse listener rodar. Adiar para DOMContentLoaded garante que
    // o fetch de /auth/me (registrado antes, em auth_check.js) já foi
    // iniciado quando o nosso começa.
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", carregar);
    } else {
        carregar();
    }
})();
