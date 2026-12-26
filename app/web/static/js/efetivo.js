// @ts-check

/**
 * @typedef {Object} EfetivoUsuario
 * @property {string} id
 * @property {string} nome
 * @property {string} username
 * @property {string} posto
 * @property {string} funcao
 * @property {string} [trigrama]
 * @property {string} [especialidade]
 * @property {string} [ramal]
 * @property {boolean} ativo
 * @property {string[]} oficinas
 * @property {{oficina: string, janela: string}[]} consultas
 */

/** @type {EfetivoUsuario[]} */
let usuariosCache = [];
let isAdmin = false;

// A especialidade é a formação do militar; a oficina é onde ele trabalha.
const ESPECIALIDADES = { BET: "BET - Eletrônica", BEI: "BEI - Eletricidade e Instrumentos" };
/** @type {Record<string, string>} */
const OFICINA_DA_ESPECIALIDADE = { BET: "ELT", BEI: "ELE" };

/**
 * @param {HTMLSelectElement | null} select
 * @param {string | null | undefined} atual Valor do cadastro, mantido mesmo fora da lista.
 * @returns {void}
 */
function preencherEspecialidades(select, atual) {
    if (!select) return;
    const opcoes = Object.entries(ESPECIALIDADES).map(([valor, texto]) => new Option(texto, valor));
    if (atual && !(atual in ESPECIALIDADES)) opcoes.push(new Option(atual, atual));
    select.replaceChildren(new Option("Não informada", ""), ...opcoes);
    select.value = atual || "";
}

/**
 * Monta "Atua em" e "Só consulta". Com uma só oficina ativa não há o que escolher.
 * @param {string} id
 * @param {string[]} oficinas
 * @param {{oficina: string, janela: string}[]} consultas
 * @returns {void}
 */
function montarAcesso(id, oficinas, consultas) {
    const caixa = document.getElementById(id);
    if (!caixa) return;
    if (!Oficinas.varias()) {
        caixa.replaceChildren();
        return;
    }
    const marca = (/** @type {boolean} */ sim) => sim ? "checked" : "";
    caixa.innerHTML = `
        <fieldset class="acesso-oficinas">
            <legend>Atua em</legend>
            ${Oficinas.ativas().map((o) => `<label><input type="checkbox" data-atua="${escapeHtml(o.sigla)}" ${marca(oficinas.includes(o.sigla))}> ${escapeHtml(o.nome)}</label>`).join("")}
            ${Oficinas.ativas().map((o) => `
                <div data-consulta-de="${escapeHtml(o.sigla)}">
                    <p>Só consulta na ${escapeHtml(o.nome)}:</p>
                    ${Object.entries(Oficinas.JANELAS).map(([janela, texto]) => `<label><input type="checkbox" data-janela="${janela}" ${marca(consultas.some((c) => c.oficina === o.sigla && c.janela === janela))}> ${texto}</label>`).join("")}
                </div>`).join("")}
        </fieldset>`;
    caixa.querySelectorAll("[data-atua]").forEach((el) => el.addEventListener("change", () => mostrarConsultas(caixa)));
    mostrarConsultas(caixa);
}

/**
 * Quem atua na oficina já vê tudo dela: a consulta só faz sentido nas outras.
 * @param {HTMLElement} caixa
 * @returns {void}
 */
function mostrarConsultas(caixa) {
    caixa.querySelectorAll("[data-atua]").forEach((el) => {
        const campo = /** @type {HTMLInputElement} */ (el);
        const bloco = /** @type {HTMLElement | null} */ (caixa.querySelector(`[data-consulta-de="${campo.dataset.atua}"]`));
        if (bloco) bloco.hidden = campo.checked;
    });
}

/**
 * @param {string} id
 * @returns {{oficinas?: string[], consultas?: {oficina: string, janela: string}[]}} Vazio se a
 *   tela não pergunta: o servidor usa a única oficina ativa, ou mantém o que está gravado.
 */
function lerAcesso(id) {
    const caixa = document.getElementById(id);
    if (!caixa?.firstElementChild) return {};
    const marcados = (/** @type {ParentNode} */ onde, /** @type {string} */ campo) => [...onde.querySelectorAll(`[data-${campo}]`)]
        .map((el) => /** @type {HTMLInputElement} */ (el)).filter((el) => el.checked).map((el) => el.dataset[campo] || "");
    const oficinas = marcados(caixa, "atua");
    if (!oficinas.length) throw new Error("Marque em qual oficina o militar atua.");
    const consultas = [...caixa.querySelectorAll("[data-consulta-de]")].flatMap((bloco) => {
        const oficina = /** @type {HTMLElement} */ (bloco).dataset.consultaDe || "";
        return oficinas.includes(oficina) ? [] : marcados(bloco, "janela").map((janela) => ({ oficina, janela }));
    });
    return { oficinas, consultas };
}

/**
 * Preenche a coluna "Situação hoje".
 * @param {HTMLElement} td
 * @param {EfetivoUsuario} u
 * @returns {void}
 */
function preencherSituacao(td, u) {
    // @ts-ignore
    const { texto, indisponivel } = situacaoHoje(u);
    td.textContent = indisponivel ? `Indisponível: ${texto}` : texto;
    td.style.color = indisponivel ? "var(--status-danger)" : "var(--text-secondary)";
    if (indisponivel) td.style.fontWeight = "600";
}

/**
 * @param {boolean} forceRefresh
 * @returns {Promise<void>}
 */
async function loadEfetivo(forceRefresh = false) {
    /** @type {HTMLSelectElement | null} */
    const filterStatusEl = document.querySelector('#filter-status-user');
    if(!filterStatusEl) return;
    const filterStatus = filterStatusEl.value;
    const incluirInativos = filterStatus === 'inativos';

    if(usuariosCache.length === 0 || forceRefresh) {
        try {
            // @ts-ignore
            usuariosCache = await apiFetch(`/auth/usuarios?inativos=${incluirInativos}`);
            // @ts-ignore
            await carregarIndisponiveis();
        } catch(e) {
            console.error(e);
        }
    }
    
    /** @type {HTMLTableSectionElement | null} */
    const body = document.querySelector('#efetivo-table-body');
    /** @type {HTMLInputElement | null} */
    const filterUserEl = document.querySelector('#filter-user');
    if(!body || !filterUserEl) return;
    
    const str = filterUserEl.value.toLowerCase();
    
    const filtered = usuariosCache.filter(u => 
        u.nome.toLowerCase().includes(str) || 
        u.username.toLowerCase().includes(str)
    );

    body.innerHTML = '';
    if(filtered.length === 0) {
        body.innerHTML = `<tr><td colspan="6" style="padding: 2rem; text-align: center; color: var(--text-secondary);">Sem registros encontrados.</td></tr>`;
        return;
    }

    const currentUser = JSON.parse(localStorage.getItem("saa29_user") || '{}');

    filtered.forEach(u => {
        let roleColor = "--text-secondary";
        if(u.funcao === "ADMINISTRADOR") roleColor = "--status-danger";
        else if(u.funcao === "ENCARREGADO") roleColor = "--status-warning";
        else if(u.funcao === "INSPETOR") roleColor = "--status-ok";
        else if(u.funcao === "MANTENEDOR") roleColor = "--primary-color";

        const isSelf = u.id === currentUser.id;
        const tr = document.createElement("tr");
        tr.style.borderBottom = "1px solid var(--border-color)";
        if (!u.ativo) tr.style.opacity = "0.6";
        
        // @ts-ignore
        tr.innerHTML = `
            <td style="padding: 1rem; font-weight: 500;">${escapeHtml(u.posto)} ${escapeHtml(u.nome)} ${u.trigrama ? `<span style="font-size:0.75rem; font-family:monospace; background:var(--bg-tertiary); padding:0.1rem 0.4rem; border-radius:4px; margin-left:0.25rem;">${escapeHtml(u.trigrama)}</span>` : ''} ${Oficinas.varias() ? Oficinas.etiquetas(u.oficinas) : ''}</td>
            <td style="padding: 1rem; font-family: monospace;">${escapeHtml(u.username)}</td>
            <td style="padding: 1rem;"><span style="color: var(${roleColor}); font-weight: 600; font-size: 0.85rem;">${escapeHtml(u.funcao)}</span></td>
            <td class="td-situacao" style="padding: 1rem; font-size: 0.85rem;"></td>
            <td style="padding: 1rem; color: var(--text-secondary);">${escapeHtml(u.ramal) || '-'}</td>
            <td style="padding: 0.75rem;">
                <div class="td-acoes" style="display: flex; gap: 0.4rem; align-items: center;"></div>
            </td>
        `;

        /** @type {HTMLElement | null} */
        const tdSituacao = tr.querySelector('.td-situacao');
        if (tdSituacao) preencherSituacao(tdSituacao, u);

        const tdAcoes = tr.querySelector('.td-acoes');
        if(isAdmin && tdAcoes) {
            if (u.ativo) {
                const btnEdit = document.createElement('button');
                btnEdit.className = 'btn-icon';
                btnEdit.title = 'Editar';
                btnEdit.style.color = 'var(--status-warning)';
                btnEdit.innerHTML = `<svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/></svg>`;
                btnEdit.addEventListener('click', () => openEditarMembro(u));
                tdAcoes.appendChild(btnEdit);

                const btnPwd = document.createElement('button');
                btnPwd.className = 'btn-icon';
                btnPwd.title = 'Alterar Senha';
                btnPwd.style.color = 'var(--primary-color)';
                btnPwd.innerHTML = `<svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4v-3.828l7.257-7.257A6 6 0 1115 7h.01z"/></svg>`;
                btnPwd.addEventListener('click', () => openResetarSenha(u));
                tdAcoes.appendChild(btnPwd);

                if(!isSelf) {
                    const btnDelete = document.createElement('button');
                    btnDelete.className = 'btn-icon';
                    btnDelete.title = 'Desativar';
                    btnDelete.style.color = 'var(--status-danger)';
                    btnDelete.innerHTML = `<svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>`;
                    btnDelete.addEventListener('click', () => excluirMembro(u.id, u.nome));
                    tdAcoes.appendChild(btnDelete);
                }
            } else {
                const btnRestore = document.createElement('button');
                btnRestore.className = 'btn-icon';
                btnRestore.title = 'Reativar';
                btnRestore.style.color = 'var(--status-ok)';
                btnRestore.innerHTML = `<svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>`;
                btnRestore.addEventListener('click', () => restaurarMembro(u.id, u.nome));
                tdAcoes.appendChild(btnRestore);
            }
        } else if (tdAcoes) {
            // @ts-ignore
            tdAcoes.style.display = 'none';
        }

        body.appendChild(tr);
    });
}

/**
 * @returns {void}
 */
function openModalMembro() { 
    preencherEspecialidades(document.querySelector("#espInput"), "");
    montarAcesso("acessoNovo", [], []);
    const modal = document.getElementById("modal-membro");
    if (modal) modal.style.display = "flex"; 
}

/**
 * @returns {void}
 */
function closeModalMembro() { 
    const modal = document.getElementById("modal-membro");
    if (modal) modal.style.display = "none"; 
    const form = document.getElementById("formMembro");
    // @ts-ignore
    if (form) form.reset(); 
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function criarMembro(e) {
    e.preventDefault();
    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector("#btnSalvarMembro");
    let acesso;
    try {
        acesso = lerAcesso("acessoNovo");
    } catch (err) {
        // @ts-ignore
        showToast(err.message, "error");
        return;
    }
    if (btn) btn.disabled = true;

    /** @type {HTMLInputElement | null} */
    const nomeInput = document.querySelector("#nomeInput");
    /** @type {HTMLInputElement | null} */
    const postoInput = document.querySelector("#postoInput");
    /** @type {HTMLInputElement | null} */
    const espInput = document.querySelector("#espInput");
    /** @type {HTMLSelectElement | null} */
    const funcaoInput = document.querySelector("#funcaoInput");
    /** @type {HTMLInputElement | null} */
    const ramalInput = document.querySelector("#ramalInput");
    /** @type {HTMLInputElement | null} */
    const trigramaInput = document.querySelector("#trigramaInput");
    /** @type {HTMLInputElement | null} */
    const nipInput = document.querySelector("#nipInput");
    /** @type {HTMLInputElement | null} */
    const passInput = document.querySelector("#passInput");

    const payload = {
        nome: nomeInput?.value,
        posto: postoInput?.value,
        especialidade: espInput?.value || null,
        funcao: funcaoInput?.value,
        ramal: ramalInput?.value || null,
        trigrama: trigramaInput?.value.toUpperCase() || null,
        username: nipInput?.value,
        password: passInput?.value,
        ...acesso
    };

    try {
        // @ts-ignore
        await apiFetch("/auth/usuarios", {
            method: "POST",
            body: payload
        });
        // @ts-ignore
        showToast("Militar registrado com sucesso!", "success");
        usuariosCache = []; // clear cache
        closeModalMembro();
        loadEfetivo();
    } catch(err) {
        // @ts-ignore
        showToast(err.message, "error");
    } finally {
        if (btn) btn.disabled = false;
    }
}

/**
 * @param {EfetivoUsuario} u
 * @returns {void}
 */
function openEditarMembro(u) {
    /** @type {HTMLInputElement | null} */
    const editMembroId = document.querySelector('#editMembroId');
    /** @type {HTMLInputElement | null} */
    const editPostoInput = document.querySelector('#editPostoInput');
    /** @type {HTMLInputElement | null} */
    const editNomeInput = document.querySelector('#editNomeInput');
    /** @type {HTMLInputElement | null} */
    const editTrigramaInput = document.querySelector('#editTrigramaInput');
    /** @type {HTMLSelectElement | null} */
    const editEspInput = document.querySelector('#editEspInput');
    /** @type {HTMLSelectElement | null} */
    const editFuncaoInput = document.querySelector('#editFuncaoInput');
    /** @type {HTMLInputElement | null} */
    const editRamalInput = document.querySelector('#editRamalInput');
    
    if (editMembroId) editMembroId.value = u.id;
    if (editPostoInput) editPostoInput.value = u.posto || '';
    if (editNomeInput) editNomeInput.value = u.nome || '';
    if (editTrigramaInput) editTrigramaInput.value = u.trigrama || '';
    preencherEspecialidades(editEspInput, u.especialidade);
    montarAcesso("acessoEditar", u.oficinas, u.consultas);
    if (editFuncaoInput) editFuncaoInput.value = u.funcao || 'MANTENEDOR';
    if (editRamalInput) editRamalInput.value = u.ramal || '';
    
    const modal = document.getElementById("modal-editar-membro");
    if (modal) modal.style.display = 'flex';
}

/**
 * @returns {void}
 */
function closeEditarMembro() {
    const modal = document.getElementById("modal-editar-membro");
    if (modal) modal.style.display = 'none';
}

/**
 * @param {EfetivoUsuario} u
 * @returns {void}
 */
function openResetarSenha(u) {
    /** @type {HTMLInputElement | null} */
    const resetSenhaUserId = document.querySelector('#resetSenhaUserId');
    const resetSenhaUserName = document.getElementById('resetSenhaUserName');
    /** @type {HTMLInputElement | null} */
    const novaSenhaInput = document.querySelector('#novaSenhaInput');
    
    if (resetSenhaUserId) resetSenhaUserId.value = u.id;
    if (resetSenhaUserName) resetSenhaUserName.textContent = u.nome;
    if (novaSenhaInput) novaSenhaInput.value = '';
    
    const modal = document.getElementById('modal-resetar-senha');
    if (modal) modal.style.display = 'flex';
}

/**
 * @returns {void}
 */
function closeResetarSenha() {
    const modal = document.getElementById('modal-resetar-senha');
    if (modal) modal.style.display = 'none';
    const form = document.getElementById('formResetarSenha');
    // @ts-ignore
    if (form) form.reset();
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function salvarEdicaoMembro(e) {
    e.preventDefault();
    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector('#btnSalvarEdicao');
    let acesso;
    try {
        acesso = lerAcesso("acessoEditar");
    } catch (err) {
        // @ts-ignore
        showToast(err.message, "error");
        return;
    }
    if (btn) btn.disabled = true;
    
    /** @type {HTMLInputElement | null} */
    const editMembroId = document.querySelector('#editMembroId');
    const id = editMembroId ? editMembroId.value : "";
    
    /** @type {HTMLInputElement | null} */
    const editNomeInput = document.querySelector('#editNomeInput');
    /** @type {HTMLInputElement | null} */
    const editPostoInput = document.querySelector('#editPostoInput');
    /** @type {HTMLInputElement | null} */
    const editEspInput = document.querySelector('#editEspInput');
    /** @type {HTMLSelectElement | null} */
    const editFuncaoInput = document.querySelector('#editFuncaoInput');
    /** @type {HTMLInputElement | null} */
    const editRamalInput = document.querySelector('#editRamalInput');
    /** @type {HTMLInputElement | null} */
    const editTrigramaInput = document.querySelector('#editTrigramaInput');

    const payload = {
        nome:         editNomeInput?.value,
        posto:        editPostoInput?.value,
        especialidade:editEspInput?.value || null,
        funcao:       editFuncaoInput?.value || undefined,
        ramal:        editRamalInput?.value || null,
        trigrama:     editTrigramaInput?.value.toUpperCase() || null,
        ...acesso
    };
    try {
        // @ts-ignore
        await apiFetch(`/auth/usuarios/${id}`, { method: 'PUT', body: payload });
        // @ts-ignore
        showToast('Dados do militar atualizados!', 'success');
        usuariosCache = [];
        closeEditarMembro();
        loadEfetivo();
    } catch(err) {
        // @ts-ignore
        showToast(err.message, "error");
    } finally {
        if (btn) btn.disabled = false;
    }
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function salvarNovaSenha(e) {
    e.preventDefault();
    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector('#btnSalvarNovaSenha');
    if (btn) btn.disabled = true;
    
    /** @type {HTMLInputElement | null} */
    const resetSenhaUserId = document.querySelector('#resetSenhaUserId');
    const id = resetSenhaUserId ? resetSenhaUserId.value : "";
    
    /** @type {HTMLInputElement | null} */
    const novaSenhaInput = document.querySelector('#novaSenhaInput');
    const novaSenha = novaSenhaInput ? novaSenhaInput.value : "";
    
    try {
        // @ts-ignore
        await apiFetch(`/auth/usuarios/${id}/senha`, { 
            method: 'PUT', 
            body: { nova_senha: novaSenha } 
        });
        // @ts-ignore
        showToast('Senha alterada com sucesso!', 'success');
        closeResetarSenha();
        // Trocar a senha encerra as sessões da conta, inclusive esta.
        const atual = JSON.parse(localStorage.getItem("saa29_user") || '{}');
        // @ts-ignore
        if (atual.id === id) clearAuth();
    } catch(err) {
        // @ts-ignore
        showToast(err.message, "error");
    } finally {
        if (btn) btn.disabled = false;
    }
}

/**
 * @param {string} id
 * @param {string} nome
 * @returns {Promise<void>}
 */
async function excluirMembro(id, nome) {
    if(!confirm(`Atenção: O militar "${nome}" será desativado do sistema. Ele não poderá mais logar, mas seu histórico de panes será preservado. Confirmar?`)) return;
    try {
        // @ts-ignore
        await apiFetch(`/auth/usuarios/${id}`, { method: 'DELETE' });
        // @ts-ignore
        showToast(`${nome} desativado com sucesso.`, 'info');
        loadEfetivo(true);
    } catch(e) {}
}

/**
 * @param {string} id
 * @param {string} nome
 * @returns {Promise<void>}
 */
async function restaurarMembro(id, nome) {
    if(!confirm(`Deseja reativar o acesso de "${nome}" ao sistema?`)) return;
    try {
        // @ts-ignore
        await apiFetch(`/auth/usuarios/${id}/restaurar`, { method: 'POST' });
        // @ts-ignore
        showToast(`${nome} reativado com sucesso!`, 'success');
        loadEfetivo(true);
    } catch(e) {}
}

// @ts-ignore
window.openModalMembro = openModalMembro;
// @ts-ignore
window.closeModalMembro = closeModalMembro;
// @ts-ignore
window.closeEditarMembro = closeEditarMembro;
// @ts-ignore
window.loadEfetivo = loadEfetivo;

document.addEventListener("DOMContentLoaded", () => {
    // @ts-ignore
    isAdmin = window.hasPermission ? window.hasPermission('ADMINISTRADOR') : false;
    if(isAdmin) {
        const btnAdd = document.getElementById('btn-add-membro');
        if(btnAdd) btnAdd.addEventListener('click', openModalMembro);
    }
    loadEfetivo();

    const filterUser = document.getElementById('filter-user');
    if (filterUser) {
        filterUser.addEventListener('keyup', () => loadEfetivo());
    }

    const filterStatus = document.getElementById('filter-status-user');
    if (filterStatus) {
        filterStatus.addEventListener('change', () => loadEfetivo(true));
    }

    const formMembro = document.getElementById('formMembro');
    if(formMembro) formMembro.addEventListener('submit', criarMembro);

    // A especialidade sugere a oficina da conta nova; quem cadastra pode trocar.
    document.getElementById('espInput')?.addEventListener('change', (e) => {
        const sigla = OFICINA_DA_ESPECIALIDADE[/** @type {HTMLSelectElement} */ (e.target).value];
        if (Oficinas.ativas().some((o) => o.sigla === sigla)) montarAcesso("acessoNovo", [sigla], []);
    });

    const formEditar = document.getElementById('formEditarMembro');
    if(formEditar) formEditar.addEventListener('submit', salvarEdicaoMembro);
    
    const formResetSenha = document.getElementById('formResetarSenha');
    if(formResetSenha) formResetSenha.addEventListener('submit', salvarNovaSenha);

    // Handlers para fechar modais (CSP compliant)
    document.getElementById('btn-cancelar-membro')?.addEventListener('click', closeModalMembro);
    document.getElementById('btn-cancelar-edicao-membro')?.addEventListener('click', closeEditarMembro);
    document.getElementById('btn-cancelar-reset-senha')?.addEventListener('click', closeResetarSenha);
});
