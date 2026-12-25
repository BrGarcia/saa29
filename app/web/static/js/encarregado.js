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

    const totalEl = document.getElementById("enc-total");
    if (!totalEl) return; // página não é esta

    const undoBar = document.getElementById("enc-undo-bar");
    const undoTexto = document.getElementById("enc-undo-texto");
    const undoBtn = document.getElementById("enc-undo-btn");

    /** @type {string[]} Ciências que o botão Desfazer retira. */
    let ultimasCiencias = [];
    let undoTimeout = null;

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

    function renderCard(item) {
        const div = document.createElement("div");
        div.className = "enc-card";
        div.dataset.categoria = item.categoria;
        div.dataset.evento = item.evento;
        div.dataset.registroId = item.registro_id;

        const meta = [escapeHtml(item.responsavel_trigrama || "—"), formatarData(item.data_evento)];

        const detalheHtml = item.detalhe
            ? `<div class="enc-card-detalhe">${escapeHtml(item.detalhe)}</div>`
            : "";
        const botaoHtml = podeDarCiencia(item.oficina)
            ? `<button type="button" class="enc-btn-visto" data-action="visto" aria-label="Dar ciência" title="Dar ciência">${iconeCheck()}</button>`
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
            ${botaoHtml}
        `;
        return div;
    }

    function renderCategoria(secao, itens, total, oficina) {
        const container = secao.querySelector(".enc-cards");
        const contador = secao.querySelector(".enc-categoria-contador");
        const botaoTodos = secao.querySelector('[data-action="visto-todos"]');

        botaoTodos.hidden = total === 0 || !podeDarCiencia(oficina);
        botaoTodos.dataset.total = String(total);

        container.innerHTML = "";
        contador.textContent = String(total);
        contador.classList.toggle("tem-pendencia", total > 0);

        if (itens.length === 0) {
            container.innerHTML = '<div class="estado-vazio">Nenhuma alteração pendente de ciência.</div>';
            return;
        }
        if (total > itens.length) {
            const aviso = document.createElement("div");
            aviso.className = "enc-aviso-corte";
            aviso.textContent = `Mostrando os ${itens.length} mais recentes de ${total}. `
                + "Os demais aparecem conforme estes recebem ciência.";
            container.appendChild(aviso);
        }
        itens.forEach((item) => container.appendChild(renderCard(item)));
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

    async function darCiencia(cardEl) {
        const categoria = cardEl.dataset.categoria;
        const evento = cardEl.dataset.evento;
        const registroId = cardEl.dataset.registroId;
        const tituloEl = cardEl.querySelector(".enc-card-titulo");
        const tituloItem = tituloEl ? tituloEl.textContent : "";

        try {
            const ciencia = await apiFetch("/api/v1/encarregado/ciencia", {
                method: "POST",
                body: { categoria, evento, registro_id: registroId },
            });
            cardEl.classList.add("enc-card-saindo");
            mostrarUndo([ciencia.id], `Ciência registrada: ${tituloItem}`, 8000);
            setTimeout(carregar, 220);
        } catch (e) {
            // apiFetch já notificou o erro.
        }
    }

    async function darCienciaEmTodos(botao) {
        const { total, nome } = botao.dataset;
        const { categoria } = botao.closest("[data-categoria]").dataset;
        const { oficina, consultadoEm } = botao.closest("[data-oficina]").dataset;
        const deQuem = Oficinas.mostrarEtiquetas("CIENCIA") ? `${nome} da ${Oficinas.nome(oficina)}` : nome;
        const quantos = total === "1" ? "1 item" : `${total} itens`;
        if (!confirm(`Dar ciência em tudo de ${deQuem}?\n\n${quantos}, inclusive os que não aparecem na tela.`)) return;

        botao.disabled = true;
        try {
            const { ids } = await apiFetch("/api/v1/encarregado/ciencia/lote", {
                method: "POST",
                body: { categoria, oficina, ate: consultadoEm },
            });
            const feito = ids.length === 1 ? "1 item" : `${ids.length} itens`;
            if (ids.length) mostrarUndo(ids, `Ciência registrada em ${feito} de ${deQuem}.`, 20000);
            await carregar();
        } catch (e) {
            // apiFetch já notificou o erro.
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
