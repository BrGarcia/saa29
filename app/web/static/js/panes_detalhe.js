// @ts-check

/**
 * @typedef {Object} PaneDetalheDTO
 * @property {string} id
 * @property {string} codigo
 * @property {string} [sistema_ata_id]
 * @property {{id: string, descricao: string, codigo: string}} [sistema_ata]
 * @property {{trigrama?: string}[]} responsaveis
 * @property {string} descricao
 * @property {{posto: string, nome: string}} [criador]
 * @property {string} data_abertura
 * @property {{matricula: string}} [aeronave]
 * @property {string} [comentarios]
 * @property {boolean} ativo
 * @property {string} status
 * @property {string} [observacao_conclusao]
 * @property {{posto?: string, nome?: string, trigrama?: string, username?: string}} [concluido_por]
 * @property {string[]} oficinas - Oficinas que estão com a pane.
 * @property {string} [oficina_resolveu]
 * @property {boolean} pode_atuar
 * @property {{de: string[], para: string[], motivo: string, trigrama?: string, created_at: string}[]} mudancas
 */

/**
 * @typedef {Object} AnexoDTO
 * @property {string} id
 * @property {string} tipo
 * @property {string} caminho_arquivo - "processando" ou "ERRO" enquanto não há arquivo.
 */

let ehGestorGlobal = false;
/** @type {string | null} */
let PANE_ID = null;
let paneSomenteLeitura = false;
/** Sistema ATA gravado na pane, para a janela de edição. */
/** @type {PaneDetalheDTO["sistema_ata"] | null} */
let sistemaAtual = null;
/** @type {{trigrama?: string}[]} */
let responsaveis = [];
/** @type {string[]} */
let oficinasDaPane = [];

/**
 * @returns {void}
 */
function mostrarResponsaveis() {
    const campo = document.getElementById("det-responsaveis");
    if (campo) campo.textContent = responsaveis.map((r) => r.trigrama || "S/T").join(", ") || "Nenhum";
}

/**
 * @returns {void}
 */
function acaoBloqueadaPaneInativa() {
    // @ts-ignore
    showToast("Pane só para consulta.", "info");
}

/**
 * Etiquetas, mudanças de oficina e a escolha de quem resolveu, na pane em conjunto.
 *
 * @param {PaneDetalheDTO} pane
 * @returns {void}
 */
function mostrarOficinas(pane) {
    oficinasDaPane = pane.oficinas;
    const etiquetas = document.getElementById("det-oficinas");
    if (etiquetas) etiquetas.innerHTML = etiquetasDaPane(pane);

    const aviso = document.getElementById("det-consulta-alerta");
    if (aviso) {
        aviso.hidden = pane.pode_atuar || !pane.ativo;
        aviso.textContent = `Esta pane está com ${pane.oficinas.map(Oficinas.nome).join(" e ")}. Você só consulta.`;
    }

    const cartao = document.getElementById("card-mudancas");
    const lista = document.getElementById("lista-mudancas");
    if (cartao && lista) {
        cartao.hidden = !pane.mudancas.length;
        lista.replaceChildren(...pane.mudancas.map((m) => {
            const item = document.createElement("li");
            const quando = new Date(m.created_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
            const texto = document.createElement("p");
            texto.textContent = m.motivo;
            const rodape = document.createElement("small");
            rodape.textContent = `${m.de.join(" e ")} → ${m.para.join(" e ")} · ${m.trigrama || "S/T"} · ${quando}`;
            item.append(texto, rodape);
            return item;
        }));
    }

    const quemResolveu = /** @type {HTMLSelectElement | null} */ (document.querySelector("#oficina-resolveu"));
    if (quemResolveu) {
        const minhas = pane.oficinas.filter((o) => Oficinas.atua().includes(o));
        quemResolveu.hidden = pane.status !== "ABERTA" || !pane.ativo || minhas.length < 2;
        Oficinas.preencherSelect(quemResolveu, minhas, "Resolvida por...");
    }
}

/**
 * @returns {Promise<void>}
 */
async function carregarDetalhe() {
    try {
        /** @type {PaneDetalheDTO} */
        // @ts-ignore
        const pane = await apiFetch(`/panes/${PANE_ID}`);
        paneSomenteLeitura = !pane.ativo || !pane.pode_atuar;
        mostrarOficinas(pane);

        // Textos base e Cabeçalho (Matrícula)
        const detId = document.getElementById("det-id");
        if(detId) detId.innerText = pane.codigo;
        
        const detSistema = document.getElementById("det-sistema");
        if(detSistema) {
            detSistema.innerText = pane.sistema_ata ? pane.sistema_ata.descricao : "Não especificado";
        }
        sistemaAtual = pane.sistema_ata || null;
        responsaveis = pane.responsaveis;
        mostrarResponsaveis();

        // M3 (módulo publicacoes): procedimentos do FIM do ATA da pane.
        carregarProcedimentosFimDaPane(pane.sistema_ata ? pane.sistema_ata.codigo : null);
        
        const detDescricao = document.getElementById("det-descricao");
        if(detDescricao) detDescricao.innerText = pane.descricao;

        // Relator
        const relator = pane.criador;
        const detRelator = document.getElementById("det-relator");
        if (detRelator) {
            if (relator) {
                const postoNome = [relator.posto, relator.nome].filter(Boolean).join(" ");
                detRelator.innerText = postoNome;
            } else {
                detRelator.innerText = "Não registrado";
            }
        }

        // Formatar Data e Hora
        const detData = document.getElementById("det-data");
        if (detData) {
            if (pane.data_abertura) {
                const dObj = new Date(pane.data_abertura);
                const fullDate = dObj.toLocaleString('pt-BR', {
                    day: '2-digit', month: '2-digit', year: 'numeric',
                    hour: '2-digit', minute: '2-digit'
                });
                detData.innerText = fullDate;
            } else {
                detData.innerText = "--";
            }
        }

        // Popula a matrícula da aeronave no cabeçalho
        const matricula = pane.aeronave?.matricula || "59XX";
        const detMatricula = document.getElementById("det-matricula");
        if(detMatricula) detMatricula.innerText = `Aeronave ${matricula}`;

        // Botões de fluxo e Status badge
        /** @type {HTMLButtonElement | null} */
        const btnConc = document.querySelector("#btn-concluir");
        /** @type {HTMLButtonElement | null} */
        const btnDelegar = document.querySelector("#btn-delegar");
        /** @type {HTMLButtonElement | null} */
        const btnEditOcorrencia = document.querySelector("#btn-edit-ocorrencia");
        const btnMudarOficina = document.getElementById("btn-mudar-oficina");
        const spanSts = document.getElementById("det-status");
        /** @type {HTMLFormElement | null} */
        const formUp = document.querySelector("#formUpload");

        /** @type {HTMLTextAreaElement | null} */
        const resInput = document.querySelector("#resolucao-texto");
        const resStatus = document.getElementById("status-resolucao-salva");
        const divAssinatura = document.getElementById("det-assinatura");
        /** @type {HTMLTextAreaElement | null} */
        const comInput = document.querySelector("#comentarios-texto");
        const alertaInativa = document.getElementById("det-inativa-alerta");
        /** @type {HTMLButtonElement | null} */
        const btnSalvarComentarios = document.querySelector("#btn-salvar-comentarios");

        if(btnConc) btnConc.style.display = "none";
        if(btnDelegar) btnDelegar.style.display = "none";
        if(btnEditOcorrencia) btnEditOcorrencia.style.display = "none";
        if(btnMudarOficina) btnMudarOficina.hidden = true;
        if(formUp) formUp.style.display = "flex";
        if(resInput) resInput.disabled = false;
        if(resStatus) resStatus.style.display = "none";
        if(divAssinatura) divAssinatura.style.display = "none";
        if(alertaInativa) alertaInativa.style.display = "none";
        if(btnSalvarComentarios) {
            btnSalvarComentarios.style.display = "inline-flex";
            btnSalvarComentarios.disabled = false;
        }
        if(comInput) {
            comInput.value = pane.comentarios || "";
            comInput.disabled = false;
        }

        const localUserJson = localStorage.getItem("saa29_user");
        const localUser = localUserJson ? JSON.parse(localUserJson) : {};
        // @ts-ignore
        ehGestorGlobal = window.hasPermission ? window.hasPermission('ENCARREGADO') : false;

        let bClass = "badge-aberta";
        let statusLabel = (pane.status || "").replace("_", " ");
        if (paneSomenteLeitura) {
            if (!pane.ativo || pane.status === "RESOLVIDA") bClass = "badge-resolvida";
            if (!pane.ativo) statusLabel = "EXCLUIDA";
            if(formUp) formUp.style.display = "none";
            if(resInput) {
                resInput.disabled = true;
                resInput.value = pane.observacao_conclusao || "";
            }
            if(comInput) comInput.disabled = true;
            if(btnSalvarComentarios) btnSalvarComentarios.style.display = "none";
            if(alertaInativa && !pane.ativo) alertaInativa.style.display = "block";
        } else if (pane.status === "RESOLVIDA") {
            bClass = "badge-resolvida";
            if(formUp) formUp.style.display = "none";
            if(resInput) resInput.disabled = true;
        } else if (pane.status === "ABERTA") {
            if(btnConc) btnConc.style.display = "block";
            if(btnDelegar) btnDelegar.style.display = "block";
            if(ehGestorGlobal && btnEditOcorrencia) btnEditOcorrencia.style.display = "block";
            // @ts-ignore
            const podeMudar = ehGestorGlobal || window.hasPermission("INSPETOR");
            if(btnMudarOficina) btnMudarOficina.hidden = !(podeMudar && Oficinas.varias());
            if(resInput) resInput.value = pane.observacao_conclusao || "";
        }

        // Quem só consulta também vê quem concluiu.
        if (pane.ativo && pane.status === "RESOLVIDA") {
            if (pane.observacao_conclusao && resInput && resStatus) {
                resInput.value = pane.observacao_conclusao;
                resStatus.style.display = "block";
                resStatus.innerText = "Ação Corretiva Finalizada e Assinada.";
            }

            if (pane.concluido_por && divAssinatura) {
                divAssinatura.style.display = "block";
                const u = pane.concluido_por;
                const postoNome = [u.posto, u.nome].filter(Boolean).join(" ");
                // @ts-ignore
                divAssinatura.innerHTML = `<strong>Finalizado por:</strong> ${escapeHtml(postoNome)} (${escapeHtml(u.trigrama || u.username || '')})`
                    + (pane.oficina_resolveu && etiquetasDaPane(pane) ? ` ${Oficinas.etiquetas([pane.oficina_resolveu])}` : '');
            }
        }

        if(spanSts) spanSts.innerHTML = `<span class="badge ${bClass}">${statusLabel}</span>`;

        carregarAnexos();

    } catch (e) {
        console.error(e);
        // @ts-ignore
        if (e.status === 404) mostrarRegistroNaoEncontrado("Pane não encontrada", "/panes", "Voltar para Panes");
    }
}

/**
 * @returns {Promise<void>}
 */
async function handleSalvarComentarios() {
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    /** @type {HTMLTextAreaElement | null} */
    const comInput = document.querySelector("#comentarios-texto");
    const comentarios = comInput ? comInput.value.trim() : "";
    
    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector("#btn-salvar-comentarios");
    const statusMsg = document.getElementById("status-comentarios-salvo");

    if(btn) {
        btn.disabled = true;
        btn.innerText = "Salvando...";
    }
    if(statusMsg) statusMsg.style.display = "none";

    try {
        // @ts-ignore
        await apiFetch(`/panes/${PANE_ID}`, {
            method: "PUT",
            body: { comentarios: comentarios }
        });

        // @ts-ignore
        showToast("Observações salvas com sucesso!", "success");
        if(statusMsg) {
            statusMsg.style.display = "block";
            setTimeout(() => { statusMsg.style.display = "none"; }, 3000);
        }
    } catch (e) {
        console.error(e);
        // @ts-ignore
        showToast("Erro ao salvar observações.", "error");
    } finally {
        if(btn) {
            btn.disabled = false;
            btn.innerText = "Salvar Comentário";
        }
    }
}

/**
 * @returns {Promise<void>}
 */
async function handleConcluirDireto() {
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    /** @type {HTMLTextAreaElement | null} */
    const resInput = document.querySelector("#resolucao-texto");
    const obs = resInput ? resInput.value.trim() : "";
    
    if (!obs) {
        // @ts-ignore
        showToast("Por favor, descreva a ação corretiva antes de concluir.", "error");
        if(resInput) resInput.focus();
        return;
    }
    const quemResolveu = /** @type {HTMLSelectElement | null} */ (document.querySelector("#oficina-resolveu"));
    if (quemResolveu && !quemResolveu.hidden && !quemResolveu.value) {
        // @ts-ignore
        showToast("Diga qual oficina resolveu a pane.", "error");
        quemResolveu.focus();
        return;
    }

    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector("#btn-concluir");
    if(btn) {
        btn.disabled = true;
        btn.innerText = "Processando...";
    }

    try {
        // @ts-ignore
        await apiFetch(`/panes/${PANE_ID}/concluir`, {
            method: "POST",
            body: { observacao_conclusao: obs, oficina: quemResolveu?.value || null }
        });

        // @ts-ignore
        showToast("Pane finalizada com sucesso!", "success");
        carregarDetalhe();
    } catch (e) {
        if(btn) {
            btn.disabled = false;
            btn.innerText = "Concluir e Assinar";
        }
    }
}

/**
 * @returns {void}
 */
function openConcluirModal() { 
    const modal = document.getElementById("modal-concluir");
    if(modal) modal.style.display = "flex"; 
}

/**
 * @returns {void}
 */
function closeConcluirModal() { 
    const modal = document.getElementById("modal-concluir");
    if(modal) modal.style.display = "none"; 
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function enviarConclusao(e) {
    e.preventDefault();
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    /** @type {HTMLTextAreaElement | null} */
    const obsInput = document.querySelector("#obsConclusao");
    const obs = obsInput ? obsInput.value : "";
    try {
        // @ts-ignore
        await apiFetch(`/panes/${PANE_ID}/concluir`, {
            method: "POST",
            body: { observacao_conclusao: obs }
        });

        // @ts-ignore
        showToast("Pane finalizada e assinada.", "success");
        closeConcluirModal();
        carregarDetalhe();
    } catch (e) { }
}

/**
 * @returns {Promise<void>}
 */
async function openDelegarModal() {
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    const modal = document.getElementById("modal-delegar");
    if(modal) modal.style.display = "flex";
    
    /** @type {HTMLSelectElement | null} */
    const select = document.querySelector("#mantenedorSelect");
    if(!select) return;
    
    select.innerHTML = '<option value="">Carregando...</option>';
    try {
        // @ts-ignore
        await preencherResponsaveis(select, "-- Selecione o militar --", oficinasDaPane);
    } catch (e) {
        select.innerHTML = '<option value="">Falha ao carregar o efetivo.</option>';
    }
}

/**
 * @returns {void}
 */
function closeDelegarModal() { 
    const modal = document.getElementById("modal-delegar");
    if(modal) modal.style.display = "none"; 
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function enviarDelegacao(e) {
    e.preventDefault();
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    /** @type {HTMLSelectElement | null} */
    const select = document.querySelector("#mantenedorSelect");
    const mantId = select ? select.value : "";
    if (!mantId) return;

    try {
        // @ts-ignore
        const novo = await apiFetch(`/panes/${PANE_ID}/responsaveis`, {
            method: "POST",
            body: { usuario_id: mantId }
        });
        responsaveis.push(novo);
        mostrarResponsaveis();
        // @ts-ignore
        showToast("Pane delegada com sucesso.", "success");
        closeDelegarModal();
    } catch (e) { }
}

/**
 * @returns {void}
 */
function abrirMudarOficina() {
    Oficinas.preencherCaixas(
        /** @type {HTMLElement} */ (document.getElementById("mudar-caixas")),
        Oficinas.ativas().map((o) => o.sigla),
        oficinasDaPane,
    );
    /** @type {HTMLElement} */ (document.getElementById("modal-mudar-oficina")).style.display = "flex";
}

/**
 * @returns {void}
 */
function fecharMudarOficina() {
    /** @type {HTMLElement} */ (document.getElementById("modal-mudar-oficina")).style.display = "none";
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function salvarMudancaDeOficina(e) {
    e.preventDefault();
    const oficinas = Oficinas.caixasMarcadas(/** @type {HTMLElement} */ (document.getElementById("mudar-caixas")));
    if (!oficinas.length) {
        // @ts-ignore
        showToast("Marque com qual oficina a pane fica.", "error");
        return;
    }
    const motivo = /** @type {HTMLTextAreaElement} */ (document.getElementById("mudar-motivo"));
    try {
        // @ts-ignore
        await apiFetch(`/panes/${PANE_ID}/oficinas`, { method: "POST", body: { oficinas, motivo: motivo.value } });
        // @ts-ignore
        showToast(`A pane agora está com ${oficinas.map(Oficinas.nome).join(" e ")}.`, "success");
        motivo.value = "";
        fecharMudarOficina();
        // Quem passou a pane adiante pode deixar de vê-la; aí a tela diz que ela não foi encontrada.
        carregarDetalhe();
    } catch (err) { }
}

/**
 * @returns {Promise<void>}
 */
async function openEditarModal() {
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    
    /** @type {HTMLSelectElement | null} */
    const editSistema = document.querySelector("#editSistema");
    if(!editSistema) return;
    
    editSistema.innerHTML = '<option value="">Carregando...</option>';
    
    try {
        // @ts-ignore
        await preencherSistemasAta(editSistema, sistemaAtual);
    } catch(e) {
        // Sem a lista, salvar retiraria o sistema da pane.
        return;
    }

    /** @type {HTMLTextAreaElement | null} */
    const editDescricao = document.querySelector("#editDescricao");
    const detDescricao = document.getElementById("det-descricao");
    if(editDescricao && detDescricao) editDescricao.value = detDescricao.innerText;
    
    const modal = document.getElementById("modal-editar");
    if(modal) modal.style.display = "flex";
}

/**
 * @returns {void}
 */
function closeEditarModal() { 
    const modal = document.getElementById("modal-editar");
    if(modal) modal.style.display = "none"; 
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function salvarEdicao(e) {
    e.preventDefault();
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    /** @type {HTMLSelectElement | null} */
    const editSistema = document.querySelector("#editSistema");
    const sistema = editSistema ? editSistema.value : "";
    
    /** @type {HTMLTextAreaElement | null} */
    const editDescricao = document.querySelector("#editDescricao");
    const descricao = editDescricao ? editDescricao.value : "";

    try {
        // @ts-ignore
        await apiFetch(`/panes/${PANE_ID}`, {
            method: "PUT",
            body: { sistema_ata_id: sistema || null, descricao: descricao }
        });
        // @ts-ignore
        showToast("Dados atualizados com sucesso.", "success");
        closeEditarModal();
        carregarDetalhe();
    } catch (e) { }
}

/** @type {ReturnType<typeof setTimeout> | undefined} */
let esperaDosAnexos;

/**
 * @param {number} [espera] Tempo até conferir de novo, se houver foto em processamento.
 * @returns {Promise<void>}
 */
async function carregarAnexos(espera = 1500) {
    try {
        /** @type {AnexoDTO[]} */
        // @ts-ignore
        const anexos = await apiFetch(`/panes/${PANE_ID}/anexos`);
        const lista = document.getElementById("lista-anexos");
        if(!lista) return;
        
        lista.innerHTML = "";

        if (anexos.length === 0) {
            lista.innerHTML = `<p style="font-size: 0.85rem; color: var(--text-secondary); text-align: center;">Sem arquivos vinculados.</p>`;
            return;
        }

        anexos.forEach(ax => {
            const div = document.createElement("div");
            div.style.display = "flex";
            div.style.alignItems = "center";
            div.style.justifyContent = "space-between";
            div.style.padding = "0.5rem";
            div.style.background = "var(--bg-primary)";
            div.style.borderRadius = "var(--radius-md)";
            div.style.fontSize = "0.85rem";
            div.style.border = "1px solid var(--border-color)";

            let btnExcluir = '';
            if (ehGestorGlobal && !paneSomenteLeitura) {
                btnExcluir = `
                    <button type="button" class="btn-icon btn-excluir-anexo" style="color: var(--status-error); width: 28px; height: 28px; background: transparent;" title="Excluir Anexo">
                        <svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>
                    </button>
                `;
            }

            div.innerHTML = `
               <span style="font-family: monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 140px;" title="Anexo_${ax.id}">
                   📎 Anexo_${ax.id.substring(0, 4)}
               </span>
               <div style="display: flex; gap: 0.25rem; align-items: center;">
                   <button type="button" class="badge btn-abrir-anexo" style="background: var(--bg-tertiary); color: var(--text-primary); cursor: pointer; border: none; font-size: 0.7rem;">VISUALIZAR</button>
                   ${btnExcluir}
               </div>
           `;
            
            /** @type {HTMLButtonElement | null} */
            const btnAbrir = div.querySelector('.btn-abrir-anexo');
            if(btnAbrir) btnAbrir.addEventListener('click', () => abrirAnexo(ax.id, ax.tipo));
            // A foto é comprimida depois do envio: até lá não há o que abrir (LC-119).
            const situacao = { processando: "PROCESSANDO", ERRO: "FALHOU" }[ax.caminho_arquivo];
            if (btnAbrir && situacao) {
                btnAbrir.disabled = true;
                btnAbrir.textContent = situacao;
            }
            
            const btnExcluirTrigger = div.querySelector('.btn-excluir-anexo');
            if(btnExcluirTrigger) {
                btnExcluirTrigger.addEventListener('click', () => handleExcluirAnexo(ax.id));
            }

            lista.appendChild(div);
        });
        clearTimeout(esperaDosAnexos);
        if (anexos.some(ax => ax.caminho_arquivo === "processando")) {
            esperaDosAnexos = setTimeout(() => carregarAnexos(Math.min(espera * 1.5, 30000)), espera);
        }
    } catch (e) { }
}

/**
 * @param {string} anexoId
 * @returns {Promise<void>}
 */
async function handleExcluirAnexo(anexoId) {
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    if (!confirm("Deseja realmente excluir este anexo?")) return;
    try {
        // @ts-ignore
        await apiFetch(`/panes/${PANE_ID}/anexos/${anexoId}`, { method: "DELETE" });
        // @ts-ignore
        showToast("Anexo removido com sucesso.", "success");
        carregarAnexos();
    } catch (e) {
        console.error(e);
        // @ts-ignore
        showToast("Erro ao excluir anexo.", "error");
    }
}

/**
 * @returns {void}
 */
function closeAnexoModal() {
    const modalAnexo = document.getElementById("modal-anexo");
    if(modalAnexo) modalAnexo.style.display = "none";
    // @ts-ignore
    if (window.currentAnexoUrl) {
        // @ts-ignore
        URL.revokeObjectURL(window.currentAnexoUrl);
        // @ts-ignore
        window.currentAnexoUrl = null;
    }
    const content = document.getElementById("anexo-content");
    if(content) content.innerHTML = "";
}

/**
 * @param {string} anexoId
 * @param {string} tipoAnexo
 * @returns {Promise<void>}
 */
async function abrirAnexo(anexoId, tipoAnexo) {
    const modalAnexo = document.getElementById("modal-anexo");
    const anexoContent = document.getElementById("anexo-content");
    if(!modalAnexo || !anexoContent) return;
    
    modalAnexo.style.display = "flex";
    anexoContent.innerHTML = '<p style="color: var(--text-secondary); text-align: center;">Carregando arquivo...</p>';

    try {
        const downloadUrl = `/panes/${PANE_ID}/anexos/${anexoId}/download`;
        /** @type {HTMLAnchorElement | null} */
        const linkBaixar = document.querySelector("#anexo-baixar");
        if (linkBaixar) linkBaixar.href = downloadUrl;

        if (tipoAnexo === "IMAGEM") {
            anexoContent.innerHTML = `<img src="${downloadUrl}" style="max-width: 100%; max-height: 80vh; object-fit: contain; box-shadow: 0 10px 30px rgba(0,0,0,0.5);">`;
        } else if (tipoAnexo === "DOCUMENTO") {
            const { mostrarPdf } = await import("/static/js/pdf_anexo.js");
            await mostrarPdf(downloadUrl, anexoContent);
        } else {
            anexoContent.innerHTML = `
                <div style="text-align: center; color: var(--text-primary);">
                    <p style="margin-bottom: 1.5rem;">O arquivo não pode ser visualizado diretamente no navegador.</p>
                    <a href="${downloadUrl}" download="anexo" class="btn btn-primary" target="_blank">Baixar Arquivo</a>
                </div>
            `;
        }
    } catch (e) {
        console.error(e);
        // O botão "Baixar" continua disponível na janela.
        anexoContent.textContent = "Não foi possível mostrar o arquivo. Use o botão Baixar.";
    }
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function handleUpload(e) {
    e.preventDefault();
    if (paneSomenteLeitura) {
        acaoBloqueadaPaneInativa();
        return;
    }
    /** @type {HTMLInputElement | null} */
    const input = document.querySelector("#arquivoInput");
    if (!input || !input.files || input.files.length === 0) return;

    const formData = new FormData();
    formData.append("arquivo", input.files[0]);

    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector("#btnUpload");
    if(btn) btn.disabled = true;

    try {
        // @ts-ignore
        await apiFetch(`/panes/${PANE_ID}/anexos`, {
            method: "POST",
            body: formData
        });

        // @ts-ignore
        showToast("Evidência anexada.", "success");
        input.value = "";
        carregarAnexos();
    } catch (err) {
        // @ts-ignore
        showToast(err.message, "error");
    } finally {
        if(btn) btn.disabled = false;
    }
}

// Global scope exposed functions
// @ts-ignore
window.openConcluirModal = openConcluirModal;
// @ts-ignore
window.closeConcluirModal = closeConcluirModal;
// @ts-ignore
window.openDelegarModal = openDelegarModal;
// @ts-ignore
window.closeDelegarModal = closeDelegarModal;
// @ts-ignore
window.openEditarModal = openEditarModal;
// @ts-ignore
window.closeEditarModal = closeEditarModal;
// @ts-ignore
window.closeAnexoModal = closeAnexoModal;
// @ts-ignore
window.handleConcluirDireto = handleConcluirDireto;
// @ts-ignore
window.handleSalvarComentarios = handleSalvarComentarios;

// ---------------------------------------------------------------- procedimentos do FIM

const FIM_NAO_LIDO = "Os códigos de falha do FIM ainda não foram lidos.";

/** @typedef {{codigo: string, assunto: string, url: string|null, mensagens: string[]}} ProcedimentoFim */

/**
 * Texto simples, sem HTML: o conteúdo vem dos PDFs.
 * @param {string} texto
 * @returns {HTMLElement}
 */
function recadoFim(texto) {
    const p = document.createElement("p");
    p.className = "fim-recado";
    p.textContent = texto;
    return p;
}

/**
 * @param {ProcedimentoFim} proc
 * @returns {HTMLElement}
 */
function linhaDoProcedimento(proc) {
    const linha = document.createElement(proc.url ? "a" : "div");
    linha.className = "fim-linha";
    if (proc.url) {
        /** @type {HTMLAnchorElement} */ (linha).href = proc.url;
        /** @type {HTMLAnchorElement} */ (linha).target = "_blank";
        /** @type {HTMLAnchorElement} */ (linha).rel = "noopener";
    }
    const codigo = document.createElement("strong");
    codigo.textContent = proc.codigo;
    linha.append(codigo, ` ${proc.assunto}${proc.url ? "" : " (sem PDF no acervo)"}`);
    if (proc.mensagens.length) {
        const mensagens = document.createElement("small");
        const resto = proc.mensagens.length - 6;
        mensagens.textContent = proc.mensagens.slice(0, 6).join(", ") + (resto > 0 ? ` e mais ${resto}` : "");
        linha.append(mensagens);
    }
    return linha;
}

/**
 * Todos os procedimentos do capítulo ATA da pane, sem corte (LC-89).
 *
 * @param {string | null} ataCodigo
 * @returns {Promise<void>}
 */
async function carregarProcedimentosFimDaPane(ataCodigo) {
    const titulo = document.getElementById("fim-ata-titulo");
    const lista = document.getElementById("fim-ata-lista");
    if (!titulo || !lista) return;
    if (!ataCodigo) {
        titulo.textContent = "";
        lista.replaceChildren(recadoFim("Sem sistema ATA definido na pane."));
        return;
    }
    lista.replaceChildren(recadoFim("Carregando…"));
    try {
        // @ts-ignore
        const r = await apiFetch(`/manuais/api/falhas?ata=${encodeURIComponent(ataCodigo)}`);
        titulo.textContent = `Todos do ATA ${ataCodigo} (${r.procedimentos.length})`;
        if (!r.disponivel) lista.replaceChildren(recadoFim(FIM_NAO_LIDO));
        else if (!r.procedimentos.length) lista.replaceChildren(recadoFim("O FIM não traz procedimento para este ATA."));
        else lista.replaceChildren(...r.procedimentos.map(linhaDoProcedimento));
    } catch (e) {
        lista.replaceChildren(recadoFim("Não foi possível carregar os procedimentos."));
    }
}

/**
 * Procedimentos da mensagem de falha digitada; sem uma igual, as que começam com ela.
 *
 * @returns {Promise<void>}
 */
async function buscarFimPorMensagemNaPane() {
    const input = /** @type {HTMLInputElement | null} */ (document.getElementById("fim-mensagem-input"));
    const resultados = document.getElementById("fim-mensagem-resultados");
    if (!input || !resultados) return;

    const mensagem = input.value.trim();
    if (!mensagem) {
        // @ts-ignore
        showToast("Digite a mensagem exibida na aeronave.", "info");
        return;
    }
    resultados.replaceChildren(recadoFim("Buscando…"));
    const busca = new URLSearchParams({ q: mensagem }).toString();
    try {
        // @ts-ignore
        const r = await apiFetch(`/manuais/api/falhas?${busca}`);
        resultados.replaceChildren(...r.procedimentos.map(linhaDoProcedimento));
        if (r.sugestoes.length) {
            resultados.append(recadoFim("Mensagens que começam assim:"));
            for (const sugestao of r.sugestoes) {
                const botao = document.createElement("button");
                botao.type = "button";
                botao.className = "btn btn-outline fim-sugestao";
                botao.textContent = sugestao;
                botao.addEventListener("click", () => {
                    input.value = sugestao;
                    buscarFimPorMensagemNaPane();
                });
                resultados.append(botao);
            }
        } else if (!r.disponivel) {
            resultados.append(recadoFim(FIM_NAO_LIDO));
        } else if (!r.procedimentos.length) {
            resultados.append(recadoFim("O FIM não traz procedimento para esta mensagem."));
        }
        const tudo = document.createElement("a");
        tudo.href = `/manuais/busca?${busca}`;
        tudo.target = "_blank";
        tudo.rel = "noopener";
        tudo.className = "fim-tudo";
        tudo.textContent = "Ver nos manuais, com as tarefas do AMM, diagramas e peças";
        resultados.append(tudo);
    } catch (e) {
        resultados.replaceChildren();
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const paneData = document.getElementById("pane-data");
    PANE_ID = paneData ? paneData.getAttribute("data-pane-id") : null;
    
    if(!PANE_ID) {
        console.error("PANE_ID não encontrado no DOM");
        // @ts-ignore
        showToast("Erro ao carregar ID da Pane.", "error");
        return;
    }
    carregarDetalhe();

    // Bind button events
    const btnConcluir = document.getElementById('btn-concluir');
    if(btnConcluir) btnConcluir.addEventListener('click', handleConcluirDireto);

    const btnSalvarCom = document.getElementById('btn-salvar-comentarios');
    if(btnSalvarCom) btnSalvarCom.addEventListener('click', handleSalvarComentarios);

    const btnDelegar = document.getElementById('btn-delegar');
    if(btnDelegar) btnDelegar.addEventListener('click', openDelegarModal);

    const selectDelegar = /** @type {HTMLSelectElement | null} */ (document.getElementById('mantenedorSelect'));
    const avisoIndisponivel = document.getElementById('aviso-indisponivel');
    // @ts-ignore
    if (selectDelegar && avisoIndisponivel) ligarAvisoIndisponivel(selectDelegar, avisoIndisponivel);

    const btnEditOcorr = document.getElementById('btn-edit-ocorrencia');
    if(btnEditOcorr) btnEditOcorr.addEventListener('click', openEditarModal);

    document.getElementById("btn-mudar-oficina")?.addEventListener("click", abrirMudarOficina);
    document.getElementById("btn-cancel-mudar-oficina")?.addEventListener("click", fecharMudarOficina);
    document.getElementById("formMudarOficina")?.addEventListener("submit", salvarMudancaDeOficina);

    const btnFimMensagem = document.getElementById('fim-mensagem-btn');
    if(btnFimMensagem) btnFimMensagem.addEventListener('click', buscarFimPorMensagemNaPane);
    const inputFimMensagem = document.getElementById('fim-mensagem-input');
    if(inputFimMensagem) inputFimMensagem.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') buscarFimPorMensagemNaPane();
    });
    
    // Bind form events
    const formUpload = document.getElementById('formUpload');
    if(formUpload) formUpload.addEventListener('submit', handleUpload);
    
    const formConcluir = document.getElementById('formConcluir');
    if(formConcluir) formConcluir.addEventListener('submit', enviarConclusao);
    
    const formDelegar = document.getElementById('formDelegar');
    if(formDelegar) formDelegar.addEventListener('submit', enviarDelegacao);
    
    const formEditar = document.getElementById('formEditar');
    if(formEditar) formEditar.addEventListener('submit', salvarEdicao);

    // Handlers para fechar modais (CSP compliant)
    document.getElementById('btn-cancel-modal-concluir')?.addEventListener('click', closeConcluirModal);
    document.getElementById('btn-cancel-modal-editar')?.addEventListener('click', closeEditarModal);
    document.getElementById('btn-cancel-modal-delegar')?.addEventListener('click', closeDelegarModal);
    document.getElementById('btn-close-modal-anexo')?.addEventListener('click', closeAnexoModal);
});
