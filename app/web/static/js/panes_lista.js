// @ts-check

/**
 * @typedef {Object} PaneListDTO
 * @property {string} id
 * @property {string} codigo
 * @property {string} descricao
 * @property {string} status
 * @property {boolean} ativo
 * @property {string} data_abertura
 * @property {string} [observacao_conclusao]
 * @property {{matricula: string}} [aeronave]
 * @property {{papel: string, trigrama?: string}[]} responsaveis
 * @property {string[]} oficinas - Oficinas que estão com a pane.
 * @property {boolean} pode_atuar
 */

const paginacao = { skip: 0, limit: 25, total: 0 };

// Carregamento de Panes
/**
 * @returns {Promise<void>}
 */
async function loadPanes() {
    const body = document.getElementById('panes-table-body');
    if (!body) return;
    
    /** @type {HTMLInputElement | null} */
    const filterText = document.querySelector('#filter-text');
    /** @type {HTMLSelectElement | null} */
    const filterStatus = document.querySelector('#filter-status');
    const txt = filterText ? filterText.value : '';
    const sts = filterStatus ? filterStatus.value : '';
    const aeronaveId = new URLSearchParams(window.location.search).get('aeronave_id');

    let query = `/panes/?skip=${paginacao.skip}&limit=${paginacao.limit}`;
    if (txt) query += `&texto=${encodeURIComponent(txt)}`;
    if (aeronaveId) query += `&aeronave_id=${encodeURIComponent(aeronaveId)}`;
    
    if (sts === 'EXCLUIDAS') {
        query += `&excluidas=true`;
    } else if (sts === 'PASSADAS') {
        query += `&passadas=true`;
    } else if (sts) {
        query += `&status=${sts}`;
    }

    try {
        /** @type {PaneListDTO[]} */
        // @ts-ignore
        const panes = await apiFetch(query, { aoReceberTotal: (total) => { paginacao.total = total; } });

        // A última página pode esvaziar depois de excluir ou concluir uma pane.
        if (panes.length === 0 && paginacao.skip > 0 && paginacao.total > 0) {
            paginacao.skip = Math.floor((paginacao.total - 1) / paginacao.limit) * paginacao.limit;
            return loadPanes();
        }
        // @ts-ignore
        renderizarPaginacao(paginacao, loadPanes);
        body.innerHTML = '';

        if (panes.length === 0) {
            body.innerHTML = `<tr><td colspan="6" style="padding: 2rem; text-align: center; color: var(--text-secondary);">Nenhum registro encontrado.</td></tr>`;
            return;
        }

        panes.forEach(pane => {
            let badgeClass = "badge-aberta";
            if(pane.status === "RESOLVIDA") badgeClass = "badge-resolvida";
            if(!pane.ativo) badgeClass = "badge-resolvida"; 
            
            const obsConclusao = pane.observacao_conclusao || "Sem ação corretiva registrada.";
            const statusName = pane.ativo ? (pane.status || "").replace("_", " ") : "EXCLUIDA";
            const matriculaAeronave = pane.aeronave?.matricula || "59XX";
            const responsavelMantenedor = (pane.responsaveis || []).find(r => r.papel === "MANTENEDOR");
            const responsavelFallback = (pane.responsaveis || []).find(r => r.trigrama);
            const responsavelTrigrama = responsavelMantenedor?.trigrama || responsavelFallback?.trigrama || "--";
            
            const responsavelBadge = responsavelTrigrama === "--"
                ? "--"
                : `<span class="badge" style="background: var(--bg-tertiary); color: var(--text-secondary); border: 1px solid var(--border-color); font-family: monospace; font-size: 0.75rem;">${escapeHtml(responsavelTrigrama)}</span>`;
            
            // @ts-ignore
            const showAdminActions = pane.pode_atuar && (window.hasPermission ? window.hasPermission('ENCARREGADO') : false);

            const secoes = pane.oficinas.filter(s => Oficinas.ativas().some(o => o.sigla === s));

            const tr = document.createElement("tr");
            tr.style.borderBottom = "1px solid var(--border-color)";
            tr.dataset.id = pane.id;
            if (etiquetasDaPane(pane)) Oficinas.faixa(tr, pane.oficinas);
            
            // @ts-ignore
            tr.innerHTML = `
                <td style="padding: 1rem; font-weight: 500;">${escapeHtml(matriculaAeronave)}</td>
                <td style="padding: 0.5rem 1rem;"><div class="oficina-pilha">${Oficinas.etiquetas(secoes)}</div></td>
                <td style="padding: 1rem; max-width: 250px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="${escapeHtml(pane.codigo)}">${escapeHtml(pane.descricao)}</td>
                <td style="padding: 1rem;"><span class="badge ${badgeClass}" title="${escapeHtml(obsConclusao)}">${escapeHtml(statusName)}</span></td>
                <td style="padding: 1rem; color: var(--text-secondary); font-size: 0.85rem;">${responsavelBadge}</td>
                <td style="padding: 1rem; text-align: center; display: flex; gap: 0.5rem; justify-content: center;">
                    <button class="btn-icon btn-view" style="color: var(--primary-color);" title="Visualizar">
                        <svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" /></svg>
                    </button>
                    ${showAdminActions && pane.ativo ? `<button class="btn-icon btn-edit" style="color: var(--status-warning);" title="Editar"><svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" /></svg></button>` : ''}
                    ${showAdminActions && pane.ativo ? `<button class="btn-icon btn-delete" style="color: var(--status-danger);" title="Excluir"><svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg></button>` : ''}
                    ${showAdminActions && !pane.ativo ? `<button class="btn-icon btn-restore" style="color: var(--status-ok);" title="Restaurar"><svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg></button>` : ''}
                </td>
            `;
            
            tr.addEventListener('click', () => window.location.href = `/panes/${pane.id}/detalhes`);
            
            // Event listeners para botões internos para parar propagação
            const btnEdit = tr.querySelector('.btn-edit');
            if(btnEdit) btnEdit.addEventListener('click', (e) => { e.stopPropagation(); openEditPaneModal(pane.id); });
            
            const btnDelete = tr.querySelector('.btn-delete');
            if(btnDelete) btnDelete.addEventListener('click', (e) => { e.stopPropagation(); softDeletePane(pane.id); });
            
            const btnRestore = tr.querySelector('.btn-restore');
            if(btnRestore) btnRestore.addEventListener('click', (e) => { e.stopPropagation(); restorePane(pane.id); });

            body.appendChild(tr);
        });
    } catch (e) {
        console.error("Erro na busca de panes:", e);
        // @ts-ignore
        body.innerHTML = `<tr><td colspan="6" style="padding: 2rem; text-align: center; color: var(--status-danger);">Falha na comunicação com a API: ${escapeHtml(e.message)}</td></tr>`;
    }
}

/**
 * @returns {Promise<void>}
 */
async function openSelecaoAeronaveModal() {
    const modalSelecao = document.getElementById('modal-selecao-aeronave');
    const gridAeronaves = document.getElementById('grid-aeronaves');
    if(!modalSelecao || !gridAeronaves) return;
    
    modalSelecao.style.display = 'flex';
    gridAeronaves.innerHTML = '<p style="grid-column: span 5; text-align: center; color: var(--text-secondary);">Carregando frota...</p>';
    try {
        /** @type {Aeronave[]} */
        // @ts-ignore
        const frota = await apiFetch("/aeronaves/?limit=100");
        const frotaAtiva = frota.filter(f => f.status !== 'INATIVA'); 
        
        gridAeronaves.innerHTML = '';
        frotaAtiva.forEach(f => {
            let colorVar = 'var(--status-warning)';
            let bgVar = 'rgba(245, 158, 11, 0.1)';
            let shadowColor = 'rgba(245, 158, 11, 0.2)';

            if (f.status === 'DISPONIVEL' || f.status === 'OPERACIONAL') {
                colorVar = 'var(--status-ok)';
                bgVar = 'rgba(16, 185, 129, 0.1)';
                shadowColor = 'rgba(16, 185, 129, 0.2)';
            } else if (f.status === 'INSPEÇÃO' || f.status === 'INSPECAO') {
                colorVar = 'var(--primary-color)';
                bgVar = 'rgba(59, 130, 246, 0.1)';
                shadowColor = 'rgba(59, 130, 246, 0.2)';
            } else if (f.status === 'ESTOCADA') {
                colorVar = 'var(--text-secondary)';
                bgVar = 'rgba(100, 116, 139, 0.1)';
                shadowColor = 'rgba(100, 116, 139, 0.2)';
            }

            const btn = document.createElement("button");
            btn.className = "btn-icon";
            // @ts-ignore
            btn.style = `
                display: flex; flex-direction: column; align-items: center; justify-content: center;
                background: ${bgVar}; border: 2px solid ${colorVar};
                border-radius: var(--radius-md); padding: 1rem; width: 100%; aspect-ratio: 1/1;
                transition: all 0.2s; color: var(--text-primary);
            `;
            btn.innerHTML = `<span style="font-weight: 700; font-family: monospace; font-size: 1.1rem; color: ${colorVar}">${escapeHtml(f.matricula)}</span>`;

            btn.addEventListener('mouseover', () => {
                btn.style.transform = 'translateY(-3px)';
                btn.style.boxShadow = `0 4px 12px ${shadowColor}`;
                btn.style.background = bgVar.replace('0.1', '0.2');
            });
            btn.addEventListener('mouseout', () => {
                btn.style.transform = 'translateY(0)';
                btn.style.boxShadow = 'none';
                btn.style.background = bgVar;
            });

            btn.addEventListener('click', () => openNuevaPaneModal(f.id, f.matricula));
            gridAeronaves.appendChild(btn);
        });
        if (frotaAtiva.length === 0) {
            gridAeronaves.innerHTML = '<p style="grid-column: span 5; text-align: center; color: var(--text-secondary);">Nenhuma aeronave disponível.</p>';
        }

    } catch(e) { 
        console.error(e);
        gridAeronaves.innerHTML = '<p style="grid-column: span 5; text-align: center; color: var(--status-danger);">Falha ao carregar frota.</p>';
    }
}

/**
 * @returns {void}
 */
function closeSelecaoAeronaveModal() {
    const modal = document.getElementById('modal-selecao-aeronave');
    if(modal) modal.style.display = 'none';
}

/**
 * @param {string} aeronaveId
 * @param {string} matricula
 * @returns {Promise<void>}
 */
async function openNuevaPaneModal(aeronaveId, matricula) {
    closeSelecaoAeronaveModal();
    const modal = document.getElementById('modal-nova-pane');
    if(modal) modal.style.display = 'flex';
    
    /** @type {HTMLSelectElement | null} */
    const aeronaveSelect = document.querySelector('#aeronaveSelect');
    /** @type {HTMLSelectElement | null} */
    const mantenedorResponsavelSelect = document.querySelector('#mantenedorResponsavelSelect');
    if(!aeronaveSelect || !mantenedorResponsavelSelect) return;
    
    // Hydrate aeronaves combo box (pre-select)
    try {
        /** @type {Aeronave[]} */
        // @ts-ignore
        const frota = await apiFetch("/aeronaves/?limit=100");
        aeronaveSelect.innerHTML = `<option value="">-- Selecionar Aeronave --</option>`;
        frota.forEach(f => {
            const opt = document.createElement("option");
            opt.value = f.id;
            opt.innerText = `${f.matricula} (S/N: ${f.serial_number})`;
            if(f.id === aeronaveId) opt.selected = true;
            aeronaveSelect.appendChild(opt);
        });
    } catch(e) { console.error(e) }

    const origem = /** @type {HTMLSelectElement} */ (document.getElementById('oficinaInput'));
    Oficinas.preencherSelect(origem, Oficinas.atua(), Oficinas.atua().length > 1 ? "-- Escolha a oficina --" : undefined);
    const [escolhida, outra] = Oficinas.selecionadas();
    if (escolhida && !outra && Oficinas.podeAlterar(escolhida)) origem.value = escolhida;
    // @ts-ignore
    document.getElementById('oficinaCampo').hidden = !Oficinas.varias();
    await mudouOficinaDaPane();
}

/** Oficinas da pane que está sendo aberta: a de origem e as marcadas em conjunto. */
const oficinasDaNovaPane = () => [
    /** @type {HTMLSelectElement} */ (document.getElementById('oficinaInput')).value,
    ...Oficinas.caixasMarcadas(/** @type {HTMLElement} */ (document.getElementById('conjuntoCaixas'))),
].filter(Boolean);

/**
 * A oficina de origem decide a lista de ATA, com quem a pane pode ser em conjunto e quem pode recebê-la.
 * @returns {Promise<void>}
 */
async function mudouOficinaDaPane() {
    const origem = /** @type {HTMLSelectElement} */ (document.getElementById('oficinaInput')).value;
    const sistema = /** @type {HTMLSelectElement} */ (document.getElementById('sistemaInput'));
    const escolhido = sistema.value;
    Oficinas.preencherCaixas(
        /** @type {HTMLElement} */ (document.getElementById('conjuntoCaixas')),
        Oficinas.ativas().map((o) => o.sigla).filter((s) => s !== origem),
    );
    try {
        await preencherSistemasAta(sistema, null, origem);
        sistema.value = escolhido;
    } catch (e) { console.error("Falha ao carregar sistemas", e); }
    await atualizarResponsaveisDaNovaPane();
}

/** @returns {Promise<void>} */
async function atualizarResponsaveisDaNovaPane() {
    const select = /** @type {HTMLSelectElement} */ (document.getElementById('mantenedorResponsavelSelect'));
    const escolhido = select.value;
    try {
        await preencherResponsaveis(select, "-- Não atribuir responsável --", oficinasDaNovaPane());
        if ([...select.options].some((o) => o.value === escolhido)) select.value = escolhido;
    } catch (e) { console.error(e); }
}

/**
 * @returns {void}
 */
function closeNovaPaneModal() {
    const modal = document.getElementById('modal-nova-pane');
    if(modal) modal.style.display = 'none';
    const form = document.getElementById('formNovaPane');
    // @ts-ignore
    if(form) form.reset();
}

/**
 * @param {string} paneId
 * @returns {Promise<void>}
 */
async function openEditPaneModal(paneId) {
    try {
        // Primeiro carregamos os dados da pane (específico)
        // @ts-ignore
        const pane = await apiFetch(`/panes/${paneId}`);
        
        /** @type {HTMLSelectElement | null} */
        const editSelect = document.querySelector('#editSistemaInput');
        if(!editSelect) return;
        
        // Depois carregamos a lista de Sistemas (geral)
        // @ts-ignore
        await preencherSistemasAta(editSelect, pane.sistema_ata);
        
        /** @type {HTMLInputElement | null} */
        const editPaneId = document.querySelector('#editPaneId');
        if(editPaneId) editPaneId.value = pane.id;
        
        /** @type {HTMLTextAreaElement | null} */
        const editDescricaoInput = document.querySelector('#editDescricaoInput');
        if(editDescricaoInput) editDescricaoInput.value = pane.descricao || "";
        
        const modal = document.getElementById('modal-editar-pane');
        if(modal) modal.style.display = 'flex';
    } catch(e) {
        console.error("Erro ao abrir modal de edição:", e);
        // @ts-ignore
        showToast("Falha ao buscar dados da pane.", "error");
    }
}

/**
 * @returns {void}
 */
function closeEditPaneModal() {
    const modal = document.getElementById('modal-editar-pane');
    if(modal) modal.style.display = 'none';
    const form = document.getElementById('formEditarPane');
    // @ts-ignore
    if(form) form.reset();
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function handleSalvarEdicao(e) {
    e.preventDefault();
    /** @type {HTMLInputElement | null} */
    const editPaneId = document.querySelector('#editPaneId');
    const paneId = editPaneId ? editPaneId.value : "";
    
    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector('#btnAtualizarPane');
    
    /** @type {HTMLSelectElement | null} */
    const editSistemaInput = document.querySelector('#editSistemaInput');
    
    /** @type {HTMLTextAreaElement | null} */
    const editDescricaoInput = document.querySelector('#editDescricaoInput');
    
    const payload = {
        sistema_ata_id: (editSistemaInput && editSistemaInput.value) || null,
        descricao: editDescricaoInput ? editDescricaoInput.value.trim() : ""
    };

    if(btn) {
        btn.disabled = true;
        btn.innerText = "Salvando...";
    }

    try {
        // @ts-ignore
        await apiFetch(`/panes/${paneId}`, {
            method: "PUT",
            body: payload
        });
        // @ts-ignore
        showToast("Ocorrência atualizada!", "success");
        closeEditPaneModal();
        loadPanes();
    } catch(err) {
        // Erro já tratado no apiFetch
    } finally {
        if(btn) {
            btn.disabled = false;
            btn.innerText = "Salvar Alterações";
        }
    }
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function handleCriarPane(e) {
    e.preventDefault();
    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector('#btnSalvarPane');
    /** @type {HTMLSelectElement | null} */
    const aeronaveSelect = document.querySelector('#aeronaveSelect');
    /** @type {HTMLSelectElement | null} */
    const mantenedorResponsavelSelect = document.querySelector('#mantenedorResponsavelSelect');

    if(!aeronaveSelect || !mantenedorResponsavelSelect) return;

    if(btn) {
        btn.disabled = true;
        btn.innerText = "Registrando...";
    }

    /** @type {HTMLSelectElement | null} */
    const sistemaInput = document.querySelector('#sistemaInput');
    let sistema = sistemaInput ? sistemaInput.value : "";
    
    /** @type {HTMLTextAreaElement | null} */
    const descricaoInput = document.querySelector('#descricaoInput');
    let descricao = descricaoInput ? descricaoInput.value.trim() : "";
    
    if(!descricao) descricao = "Aguardando relato.";

    const payload = {
        aeronave_id: aeronaveSelect.value,
        sistema_ata_id: sistema || null,
        descricao: descricao,
        oficina: oficinasDaNovaPane()[0],
        em_conjunto_com: oficinasDaNovaPane().slice(1),
        mantenedor_responsavel_id: mantenedorResponsavelSelect.value || undefined
    };

    try {
        // @ts-ignore
        const pane = await apiFetch("/panes/", {
            method: "POST",
            body: payload
        });
        
        // Upload Foto se existir
        /** @type {HTMLInputElement | null} */
        const fileInput = document.querySelector('#fotoInput');
        if(fileInput && fileInput.files && fileInput.files.length > 0) {
            const formData = new FormData();
            formData.append("arquivo", fileInput.files[0]);

            try {
                // @ts-ignore
                await apiFetch(`/panes/${pane.id}/anexos`, {
                method: "POST",
                body: formData
                });
            } catch (err) {
                // @ts-ignore
                const errMsg = err?.message || "Erro no envio";
                // @ts-ignore
                showToast(`Pane criada, mas o anexo falhou: ${errMsg}`, "warning");
                closeNovaPaneModal();
                loadPanes();
                return; 
            }
        }

        // @ts-ignore
        showToast("Relato de Pane Registrado!", "success");
        closeNovaPaneModal();
        loadPanes();
    } catch(err) {
        // Toast já mostrado via apiFetch
    } finally {
        if(btn) {
            btn.disabled = false;
            btn.innerText = "Cadastrar Pane";
        }
    }
}

/**
 * @param {string} id
 * @returns {Promise<void>}
 */
async function softDeletePane(id) {
    if(!confirm("Atenção: A pane será inativada e constará na lixeira de Excluídas. Deseja prosseguir?")) return;
    try {
        // @ts-ignore
        await apiFetch(`/panes/${id}`, { method: 'DELETE' });
        // @ts-ignore
        showToast("Pane removida com sucesso.", "success");
        loadPanes();
    } catch(e) {}
}

/**
 * @param {string} id
 * @returns {Promise<void>}
 */
async function restorePane(id) {
    if(!confirm("Deseja restaurar esta pane para o estado ativo?")) return;
    try {
        // @ts-ignore
        await apiFetch(`/panes/${id}/restaurar`, { method: 'POST' });
        // @ts-ignore
        showToast("Pane restaurada com sucesso.", "success");
        loadPanes();
    } catch(e) {}
}

// Initialization and Event Listeners
document.addEventListener("DOMContentLoaded", () => {
    /** @type {HTMLInputElement | null} */
    const filterText = document.querySelector('#filter-text');
    /** @type {HTMLSelectElement | null} */
    const filterStatus = document.querySelector('#filter-status');
    const btnRegistrar = document.getElementById('btn-registrar-pane');
    /** @type {HTMLSelectElement | null} */
    const responsavelSelect = document.querySelector('#mantenedorResponsavelSelect');
    const avisoIndisponivel = document.getElementById('aviso-indisponivel');
    // Filtro novo volta à primeira página.
    const filtrar = () => {
        paginacao.skip = 0;
        loadPanes();
    };
    const formNovaPane = document.getElementById('formNovaPane');
    const formEditarPane = document.getElementById('formEditarPane');

    if (filterText) {
        let filtroTimeout;
        filterText.addEventListener("input", () => {
            clearTimeout(filtroTimeout);
            filtroTimeout = setTimeout(filtrar, 250);
        });
    }
    if (filterStatus) {
        filterStatus.addEventListener("change", filtrar);
    }
    if (btnRegistrar) {
        btnRegistrar.addEventListener('click', openSelecaoAeronaveModal);
    }
    if (responsavelSelect && avisoIndisponivel) {
        // @ts-ignore
        ligarAvisoIndisponivel(responsavelSelect, avisoIndisponivel);
    }
    if (formNovaPane) {
        formNovaPane.addEventListener('submit', handleCriarPane);
    }
    document.getElementById('oficinaInput')?.addEventListener('change', mudouOficinaDaPane);
    document.getElementById('conjuntoCaixas')?.addEventListener('change', atualizarResponsaveisDaNovaPane);
    if (filterStatus && Oficinas.varias()) {
        filterStatus.add(new Option("PASSADAS A OUTRA OFICINA", "PASSADAS"));
    }
    if (formEditarPane) {
        formEditarPane.addEventListener('submit', handleSalvarEdicao);
    }

    // Handlers para fechar modais (CSP compliant)
    document.getElementById('btn-close-modal-selecao')?.addEventListener('click', closeSelecaoAeronaveModal);
    document.getElementById('btn-close-modal-nova-pane')?.addEventListener('click', closeNovaPaneModal);
    document.getElementById('btn-cancelar-nova-pane')?.addEventListener('click', closeNovaPaneModal);
    document.getElementById('btn-close-modal-editar-pane')?.addEventListener('click', closeEditPaneModal);
    document.getElementById('btn-cancelar-editar-pane')?.addEventListener('click', closeEditPaneModal);

    // @ts-ignore
    window.closeSelecaoAeronaveModal = closeSelecaoAeronaveModal;
    // @ts-ignore
    window.closeNovaPaneModal = closeNovaPaneModal;
    // @ts-ignore
    window.closeEditPaneModal = closeEditPaneModal;
    // @ts-ignore
    window.openEditPaneModal = openEditPaneModal;
    // @ts-ignore
    window.softDeletePane = softDeletePane;
    // @ts-ignore
    window.restorePane = restorePane;

    loadPanes();

    // Atalho "Registrar pane" do Dashboard. Sai do endereço para um F5 não reabrir.
    const parametros = new URLSearchParams(window.location.search);
    if (parametros.get('action') === 'new') {
        parametros.delete('action');
        window.history.replaceState(null, '', `/panes${parametros.size ? `?${parametros}` : ''}`);
        openSelecaoAeronaveModal();
    }
});
