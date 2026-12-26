let editingAeronaveId = null;
let statusOriginal = null;

const AJUDA_STATUS = {
    "INSPEÇÃO": "Muda ao encerrar a inspeção. Antes disso, só é possível inativar.",
    "INATIVA": "Se houver inspeção ativa, a aeronave é reativada em INSPEÇÃO.",
};

async function loadFrota() {
    const body = document.getElementById('frota-table-body');
    const searchInput = document.getElementById('filter-text');
    if(!body || !searchInput) return;
    
    const search = searchInput.value;

    try {
        const data = await apiFetch(`/aeronaves/?limit=100&incluir_inativas=true`);
        body.innerHTML = '';
        
        const filtered = data.filter(d => d.matricula.includes(search));

        if (filtered.length === 0) {
            body.innerHTML = `<tr><td colspan="4" style="padding: 2rem; text-align: center; color: var(--text-secondary);">Nenhuma aeronave encontrada.</td></tr>`;
            return;
        }

        filtered.forEach(acft => {
            const tr = document.createElement("tr");
            tr.style.borderBottom = "1px solid var(--border-color)";
            
            // O Encarregado muda só a situação; os demais dados são do Administrador.
            const canEdit = window.hasPermission('ENCARREGADO');
            const tituloEditar = window.hasPermission('ADMINISTRADOR') ? 'Editar Aeronave' : 'Mudar Situação';
            
            const etiquetas = Oficinas.mostrarEtiquetas("PANES") && acft.oficinas_com_pane.length
                ? ` <span title="Oficinas com pane aberta">${Oficinas.etiquetas(acft.oficinas_com_pane)}</span>` : '';
            const emOutra = acft.pendencia_em_outra_oficina
                ? '<small class="pendencia-outra">Há pendência em outra oficina</small>' : '';

            tr.innerHTML = `
                <td style="padding: 1rem; font-weight: 600; font-size: 1.1rem; color: var(--primary-color)">${escapeHtml(acft.matricula)}</td>
                <td style="padding: 1rem;">${escapeHtml(acft.serial_number)}</td>
                <td style="padding: 1rem;">
                    <span class="badge ${mapStatusAcftBadge(acft.status)}" style="border: 1px solid rgba(255,255,255,0.1)">${escapeHtml(acft.status)}</span>${etiquetas}${emOutra}
                </td>
                <td style="padding: 1rem; display: flex; gap: 0.5rem; align-items: center;">
                    <button class="btn-icon btn-ver-panes" style="color: var(--primary-color); display: flex; justify-content: center; align-items: center; cursor: pointer; background: transparent; border: none; padding: 0.25rem;" title="Ver Panes">
                        <svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" /></svg>
                    </button>
                    ${canEdit ? `
                    <button class="btn-icon btn-editar-aeronave" style="color: var(--status-warning); display: flex; justify-content: center; align-items: center; cursor: pointer; background: transparent; border: none; padding: 0.25rem;" title="${tituloEditar}">
                        <svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" /></svg>
                    </button>` : ''}
                </td>
            `;
            
            tr.querySelector('.btn-ver-panes').addEventListener('click', () => verPanes(acft.id));
            if (canEdit) {
                tr.querySelector('.btn-editar-aeronave').addEventListener('click', () => openEditarAeronave(acft));
            }

            
            body.appendChild(tr);
        });
    } catch (e) {
        console.error(e);
        if(body) body.innerHTML = `<tr><td colspan="4" style="padding: 2rem; text-align: center; color: var(--status-danger);">Falha ao acessar registros.</td></tr>`;
    }
}

function openEditarAeronave(acft) {
    const admin = window.hasPermission('ADMINISTRADOR');
    editingAeronaveId = acft.id;
    document.querySelector("#modal-aeronave h3").innerText = admin ? "Editar Aeronave" : "Mudar Situação";
    document.getElementById("btnSalvarAcft").innerText = "Salvar";
    document.getElementById("matriculaInput").value = acft.matricula || "";
    document.getElementById("matriculaInput").disabled = !admin;
    document.getElementById("snInput").value = acft.serial_number || "";
    document.getElementById("snInput").disabled = !admin;
    statusOriginal = acft.status;
    const select = document.getElementById("statusInput");
    select.value = acft.status;
    // INSPEÇÃO nunca é escolhida à mão; durante a inspeção, só dá para inativar.
    for (const opcao of select.options) {
        opcao.disabled = opcao.value === "INSPEÇÃO" || (acft.status === "INSPEÇÃO" && opcao.value !== "INATIVA");
    }
    document.getElementById("statusAjuda").textContent = AJUDA_STATUS[acft.status] || "";
    document.getElementById("modal-aeronave").style.display = "flex";
}

function closeModalFrota() {
    editingAeronaveId = null;
    statusOriginal = null;
    document.getElementById("modal-aeronave").style.display = "none";
    document.getElementById("formAeronave").reset();
}

async function salvarAeronave(e) {
    e.preventDefault();
    const matricula = document.getElementById("matriculaInput").value;
    const status = document.getElementById("statusInput").value;
    // Só envia a situação se ela mudou: a lista pode estar desatualizada, e
    // reenviar o valor antigo desfaria o que o sistema calculou.
    const mudouStatus = Boolean(status) && status !== statusOriginal;

    if (mudouStatus && status === "INATIVA") {
        const aviso = statusOriginal === "INSPEÇÃO"
            ? "\n\nA inspeção continua aberta e volta a valer se a aeronave for reativada." : "";
        if (!confirm(`Inativar a aeronave ${matricula}? Ela sai da frota em uso.${aviso}`)) return;
    }

    const btn = document.getElementById("btnSalvarAcft");
    btn.disabled = true;
    try {
        if (window.hasPermission('ADMINISTRADOR')) {
            await apiFetch(`/aeronaves/${editingAeronaveId}`, {
                method: "PUT",
                body: { matricula, serial_number: document.getElementById("snInput").value }
            });
        }
        let final = status;
        if (mudouStatus) {
            final = (await apiFetch(`/aeronaves/${editingAeronaveId}/status`, {
                method: "PATCH",
                body: { status }
            })).status;
        }
        if (final === status) {
            showToast("Aeronave atualizada.", "success");
        } else {
            showToast(`Aeronave ${matricula} reativada em ${final}, porque há inspeção ativa.`, "info");
        }
        closeModalFrota();
    } catch (err) {
        console.error(err); // apiFetch já mostrou o motivo
    } finally {
        btn.disabled = false;
        loadFrota();
    }
}

function verPanes(aeronaveId) {
    window.location.href = `/panes?aeronave_id=${aeronaveId}`;
}

function mapStatusAcftBadge(status) {
    if (!status) return '';
    switch (status.toUpperCase()) {
        case 'DISPONIVEL':
        case 'OPERACIONAL': return 'badge-resolvida'; // Verde
        case 'INDISPONIVEL': return 'badge-pesquisa'; // Amarelo/Laranja
        case 'INSPEÇÃO': return 'badge-inspecao';    // Azul
        case 'ESTOCADA': return 'badge-estocada'; // Cinza
        case 'INATIVA': return 'badge-aberta';       // Vermelho
        default: return '';
    }
}

window.closeModalFrota = closeModalFrota;
window.loadFrota = loadFrota;

document.addEventListener("DOMContentLoaded", () => {
    loadFrota();
    const form = document.getElementById('formAeronave');
    if(form) form.addEventListener('submit', salvarAeronave);

    const btnSearch = document.getElementById('btn-search-frota');
    if(btnSearch) btnSearch.addEventListener('click', loadFrota);
    
    // Handlers para fechar modais (CSP compliant)
    document.getElementById('btn-close-modal-frota')?.addEventListener('click', closeModalFrota);
    document.getElementById('btn-cancelar-modal-frota')?.addEventListener('click', closeModalFrota);
});
