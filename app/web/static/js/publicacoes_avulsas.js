/**
 * app/web/static/js/publicacoes_avulsas.js
 * Cadastro e busca de publicações avulsas (BO/BS/NPO/BT).
 *
 * `snippetSeguro` escapa tudo e só então troca os sentinelas por `<mark>`: a ementa é
 * digitada pelo usuário e vai direto para o trecho da busca.
 */
(function () {
    "use strict";

    const URL_API = "/publicacoes/api/avulsas";

    const filtroNumero = document.getElementById("av-filtro-numero");
    const filtroAno = document.getElementById("av-filtro-ano");
    const filtroTipo = document.getElementById("av-filtro-tipo");
    const filtroAta = document.getElementById("av-filtro-ata");
    const filtroTexto = document.getElementById("av-filtro-texto");
    const botaoBusca = document.getElementById("av-busca-btn");
    const botaoNovo = document.getElementById("av-novo-btn");
    const resultadosMeta = document.getElementById("av-resultados-meta");
    const resultadosLista = document.getElementById("av-resultados-lista");

    const modalForm = document.getElementById("modal-avulsa");
    const form = document.getElementById("form-avulsa");
    const modalDetalhe = document.getElementById("modal-avulsa-detalhe");

    if (!resultadosLista) return; // página não é esta

    function snippetSeguro(bruto) {
        return escapeHtml(bruto)
            .replaceAll("\x02", "<mark>")
            .replaceAll("\x03", "</mark>");
    }

    function montarUrlBusca() {
        const params = new URLSearchParams({ limit: "100" });
        if (filtroNumero.value.trim()) params.set("numero", filtroNumero.value.trim());
        if (filtroAno.value) params.set("ano", filtroAno.value);
        if (filtroTipo.value) params.set("tipo", filtroTipo.value);
        if (filtroAta.value.trim()) params.set("ata", filtroAta.value.trim());
        if (filtroTexto.value.trim()) params.set("texto", filtroTexto.value.trim());
        return `${URL_API}?${params.toString()}`;
    }

    function renderResultado(item) {
        const div = document.createElement("div");
        div.className = "card";
        div.style.marginBottom = "0.5rem";
        div.style.cursor = "pointer";
        const snippetHtml = item.snippet
            ? `<div style="margin-top:0.35rem; color:var(--text-secondary);">${snippetSeguro(item.snippet)}</div>`
            : "";
        div.innerHTML = `
            <div style="display:flex; justify-content:space-between; gap:0.5rem; flex-wrap:wrap;">
                <strong>${escapeHtml(item.tipo)} ${escapeHtml(item.numero)}/${item.ano}</strong>
                <span style="color:var(--text-secondary); font-size:0.85rem;">${escapeHtml(NOME_STATUS[item.status])}</span>
            </div>
            <div>${escapeHtml(item.titulo)}</div>
            ${snippetHtml}
        `;
        div.addEventListener("click", () => abrirDetalhe(item.id));
        return div;
    }

    async function buscar() {
        resultadosLista.innerHTML = "";
        resultadosMeta.textContent = "Buscando…";
        try {
            const resposta = await apiFetch(montarUrlBusca());
            const mostrados = resposta.results.length;
            resultadosMeta.textContent = `${resposta.total} resultado(s)` +
                (mostrados < resposta.total ? `; mostrando os ${mostrados} mais recentes` : "");
            if (resposta.results.length === 0) {
                resultadosLista.innerHTML =
                    '<div class="card" style="text-align:center; color:var(--text-secondary);">Nenhum resultado.</div>';
                return;
            }
            resposta.results.forEach((item) => resultadosLista.appendChild(renderResultado(item)));
        } catch (e) {
            resultadosMeta.textContent = "";
        }
    }

    // --- Cadastro e edição ---

    const NOME_STATUS = { VIGENTE: "Vigente", SUBSTITUIDO: "Substituída", CANCELADO: "Cancelada" };
    const campo = (id) => document.getElementById(id);
    let editandoId = null; // null: cadastro
    let opcoesCarregadas = null;

    /** Sistemas ATA e aeronaves, buscados uma vez, ao abrir o formulário. */
    function carregarOpcoes() {
        opcoesCarregadas ??= Promise.all([
            apiFetch("/panes/sistemas"),
            apiFetch("/aeronaves/?limit=100&incluir_inativas=true"),
        ]).then(([sistemas, aeronaves]) => {
            for (const s of sistemas) campo("av-ata").add(new Option(`${s.codigo} · ${s.descricao}`, s.id));
            for (const a of aeronaves) {
                const rotulo = document.createElement("label");
                const caixa = document.createElement("input");
                caixa.type = "checkbox";
                caixa.value = a.id;
                rotulo.append(caixa, ` ${a.matricula}`);
                campo("av-aeronaves").append(rotulo);
            }
        }).catch((erro) => {
            opcoesCarregadas = null; // tenta de novo na próxima abertura
            throw erro;
        });
        return opcoesCarregadas;
    }

    async function carregarSucessoras(atual) {
        const { results } = await apiFetch(`${URL_API}?limit=100`);
        const lista = campo("av-sucessora");
        lista.replaceChildren(new Option("Escolha a publicação nova", ""));
        for (const p of results) {
            if (p.id !== atual.id) lista.add(new Option(`${p.tipo} ${p.numero}/${p.ano} · ${p.titulo}`, p.id));
        }
        if (atual.substituida_por_id && ![...lista.options].some((o) => o.value === atual.substituida_por_id)) {
            lista.add(new Option(atual.substituida_por, atual.substituida_por_id));
        }
        lista.value = atual.substituida_por_id || "";
    }

    function mostrarSucessora() {
        const substituida = Boolean(editandoId) && campo("av-status").value === "SUBSTITUIDO";
        campo("av-campo-sucessora").hidden = !substituida;
        campo("av-sucessora").required = substituida;
    }

    async function abrirFormulario(avulsa = null) {
        try {
            await carregarOpcoes();
            if (avulsa) await carregarSucessoras(avulsa);
        } catch (e) {
            return; // apiFetch já notificou
        }
        form.reset();
        editandoId = avulsa ? avulsa.id : null;
        campo("modal-avulsa-titulo").textContent = avulsa ? "Editar publicação avulsa" : "Cadastrar publicação avulsa";
        campo("av-campo-status").hidden = !avulsa;
        if (avulsa) {
            for (const nome of ["tipo", "numero", "ano", "emissor", "titulo", "ementa", "status"]) {
                campo(`av-${nome}`).value = avulsa[nome];
            }
            campo("av-data-emissao").value = avulsa.data_emissao;
            campo("av-data-recebimento").value = avulsa.data_recebimento;
            campo("av-ata").value = avulsa.sistema_ata_id || "";
            const marcadas = new Set(avulsa.aplicabilidade.map((a) => a.id));
            campo("av-aeronaves").querySelectorAll("input").forEach((x) => (x.checked = marcadas.has(x.value)));
            campo("av-sucessora").value = avulsa.substituida_por_id || "";
        }
        mostrarSucessora();
        modalForm.style.display = "flex";
    }

    function fecharModalCadastro() {
        modalForm.style.display = "none";
    }

    async function salvarAvulsa(e) {
        e.preventDefault();
        const dados = {
            tipo: campo("av-tipo").value,
            numero: campo("av-numero").value,
            ano: parseInt(campo("av-ano").value, 10),
            emissor: campo("av-emissor").value,
            data_emissao: campo("av-data-emissao").value,
            data_recebimento: campo("av-data-recebimento").value,
            titulo: campo("av-titulo").value,
            ementa: campo("av-ementa").value,
            sistema_ata_id: campo("av-ata").value || null,
            aplicabilidade: [...campo("av-aeronaves").querySelectorAll("input:checked")].map((x) => x.value),
        };
        if (editandoId) {
            dados.status = campo("av-status").value;
            if (dados.status === "SUBSTITUIDO") dados.substituida_por_id = campo("av-sucessora").value;
        }
        const editada = editandoId;
        const botao = campo("btn-salvar-avulsa");
        botao.disabled = true;
        try {
            await apiFetch(editada ? `${URL_API}/${editada}` : URL_API, {
                method: editada ? "PATCH" : "POST",
                body: dados,
            });
            showToast(editada ? "Publicação atualizada." : "Publicação cadastrada.", "success");
            fecharModalCadastro();
            buscar();
            if (editada) abrirDetalhe(editada);
        } catch (e) {
            // apiFetch já notificou o erro.
        } finally {
            botao.disabled = false;
        }
    }

    // --- Detalhe / anexos ---

    let avulsaAtualId = null;
    let avulsaAtual = null;
    let favoritoAtualId = null;
    const btnFavoritar = document.getElementById("btn-favoritar-avulsa");
    const iconeFavoritar = document.getElementById("icone-favoritar-avulsa");

    function marcarIconeFavorito(ativo) {
        iconeFavoritar.setAttribute("fill", ativo ? "currentColor" : "none");
    }

    async function carregarEstadoFavorito(id) {
        try {
            const favoritos = await apiFetch("/publicacoes/api/favoritos");
            const existente = favoritos.find((f) => f.avulsa_id === id);
            favoritoAtualId = existente ? existente.id : null;
            marcarIconeFavorito(!!existente);
        } catch (e) {
            // Favoritos são um extra — não bloqueiam a leitura da publicação.
        }
    }

    async function alternarFavoritoAvulsa() {
        if (!avulsaAtualId) return;
        try {
            if (favoritoAtualId) {
                await apiFetch(`/publicacoes/api/favoritos/${favoritoAtualId}`, { method: "DELETE" });
                favoritoAtualId = null;
                marcarIconeFavorito(false);
            } else {
                const criado = await apiFetch("/publicacoes/api/favoritos", {
                    method: "POST",
                    body: { avulsa_id: avulsaAtualId },
                });
                favoritoAtualId = criado.id;
                marcarIconeFavorito(true);
            }
        } catch (e) {
            // apiFetch já notificou.
        }
    }

    async function abrirDetalhe(id) {
        avulsaAtualId = id;
        try {
            const avulsa = await apiFetch(`${URL_API}/${id}`);
            avulsaAtual = avulsa;
            const aplicacao = avulsa.aplicabilidade.map((a) => a.matricula).join(", ") || "Frota inteira";
            const situacao = NOME_STATUS[avulsa.status] + (avulsa.substituida_por ? ` por ${avulsa.substituida_por}` : "");
            document.getElementById("detalhe-avulsa-titulo").textContent =
                `${avulsa.tipo} ${avulsa.numero}/${avulsa.ano}`;
            document.getElementById("detalhe-avulsa-corpo").innerHTML = `
                <p><strong>${escapeHtml(avulsa.titulo)}</strong></p>
                <p>${escapeHtml(avulsa.ementa)}</p>
                <p style="color:var(--text-secondary); font-size:0.85rem;">
                    Emissor: ${escapeHtml(avulsa.emissor)} · Recebido em ${avulsa.data_recebimento.split("-").reverse().join("/")} ·
                    Situação: ${escapeHtml(situacao)}
                </p>
                <p><strong>Aplica-se a:</strong> ${escapeHtml(aplicacao)}</p>
            `;
            const listaAnexos = document.getElementById("detalhe-avulsa-anexos");
            listaAnexos.innerHTML = avulsa.anexos.length
                ? ""
                : '<p style="color:var(--text-secondary);">Sem anexos.</p>';
            avulsa.anexos.forEach((anexo) => {
                const link = document.createElement("a");
                link.href = `/publicacoes/avulsas/${avulsa.id}/anexo/${anexo.id}`;
                link.target = "_blank";
                link.textContent = anexo.nome_original;
                link.style.display = "block";
                listaAnexos.appendChild(link);
            });

            // O `data-role` do botão de upload/exclusão já foi resolvido por
            // auth_check.js no carregamento da página (o elemento existe no
            // DOM desde o início, só o modal que o envolve estava oculto) —
            // não precisa reprocessar nada aqui.
            modalDetalhe.style.display = "flex";
            carregarEstadoFavorito(id);
        } catch (e) {
            // apiFetch já notificou.
        }
    }

    function fecharModalDetalhe() {
        modalDetalhe.style.display = "none";
        avulsaAtualId = null;
    }

    async function enviarAnexo() {
        const input = document.getElementById("input-novo-anexo");
        if (!avulsaAtualId || !input.files.length) {
            showToast("Selecione um arquivo.", "info");
            return;
        }
        const formData = new FormData();
        formData.append("arquivo", input.files[0]);
        try {
            await apiFetch(`${URL_API}/${avulsaAtualId}/anexos`, {
                method: "POST",
                body: formData,
            });
            showToast("Anexo enviado.", "success");
            input.value = "";
            abrirDetalhe(avulsaAtualId);
        } catch (e) {
            // apiFetch já notificou (inclui 413 de limite excedido e 422 de tipo inválido).
        }
    }

    async function excluirAvulsa() {
        if (!avulsaAtualId) return;
        if (!window.confirm("Excluir esta publicação? Ela sai das buscas.")) return;
        try {
            await apiFetch(`${URL_API}/${avulsaAtualId}`, { method: "DELETE" });
            showToast("Publicação excluída.", "success");
            fecharModalDetalhe();
            buscar();
        } catch (e) {
            // apiFetch já notificou.
        }
    }

    // --- Wiring ---

    botaoBusca.addEventListener("click", buscar);
    filtroTexto.addEventListener("keydown", (e) => {
        if (e.key === "Enter") buscar();
    });
    botaoNovo.addEventListener("click", () => abrirFormulario());
    campo("av-status").addEventListener("change", mostrarSucessora);
    campo("btn-editar-avulsa").addEventListener("click", () => {
        const avulsa = avulsaAtual;
        fecharModalDetalhe();
        abrirFormulario(avulsa);
    });
    document.getElementById("btn-close-modal-avulsa").addEventListener("click", fecharModalCadastro);
    document.getElementById("btn-cancel-modal-avulsa").addEventListener("click", fecharModalCadastro);
    form.addEventListener("submit", salvarAvulsa);

    document.getElementById("btn-close-modal-detalhe").addEventListener("click", fecharModalDetalhe);
    document.getElementById("btn-upload-anexo").addEventListener("click", enviarAnexo);
    document.getElementById("btn-excluir-avulsa").addEventListener("click", excluirAvulsa);
    btnFavoritar.addEventListener("click", alternarFavoritoAvulsa);

    buscar();
})();
