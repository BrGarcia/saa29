// @ts-check

/**
 * vencimentos.js — Controle de Vencimentos da Frota
 * Layout moderno: cards por aeronave com chips de equipamento.
 */

/**
 * @typedef {Object} VencimentoControle
 * @property {string} status
 * @property {string} [vencimento_id]
 * @property {string} tipo_controle_nome
 * @property {number} periodicidade_meses
 * @property {boolean} prorrogado
 * @property {string} [data_vencimento]
 * @property {string} [data_nova_vencimento]
 * @property {string} [data_ultima_exec]
 * @property {string} [executado_por_trigrama]
 * @property {string} [numero_documento_prorrogacao]
 */

/**
 * @typedef {Object} VencimentoSlot
 * @property {string} [slot_id]
 * @property {string} [nome_posicao]
 * @property {string} sistema
 * @property {string} [numero_serie]
 * @property {string} oficina
 * @property {VencimentoControle[]} controles
 */

/**
 * @typedef {Object} VencimentoAeronave
 * @property {string} matricula
 * @property {string} status_aeronave
 * @property {string} status_vencimento
 * @property {VencimentoSlot[]} slots
 */

/**
 * @typedef {Object} VencimentoMatriz
 * @property {VencimentoAeronave[]} aeronaves
 */

/** @type {VencimentoMatriz | null} */
let matrizGlobal = null;
/** @type {string} */
let filtroStatusAtual = 'todos';
/**
 * Controles desenhados na tela, pelo id do vencimento.
 * @type {Map<string, {ctrl: VencimentoControle, info: string}>}
 */
const controlesPorId = new Map();
/** Controle aberto nas janelas. @type {VencimentoControle | null} */
let controleAtual = null;

document.addEventListener("DOMContentLoaded", async () => {
    // 1. Configurar Listeners Primeiro (Para que a UI responda mesmo durante o loading)
    
    // Filtro de texto
    const filtroTexto = document.getElementById('filtro-vencimentos');
    if (filtroTexto) {
        filtroTexto.addEventListener('input', (e) => aplicarFiltros());
    }

    // Delegação de eventos para os itens de controle (CSP compliant)
    const grid = document.getElementById('vencimentos-grid');
    if (grid) {
        grid.addEventListener('click', (e) => {
            /** @type {HTMLElement | null} */
            // @ts-ignore
            const row = e.target.closest('.clickable-control');
            if (!row) return;

            const alvo = controlesPorId.get(row.dataset.vencId || '');
            if (alvo) openModalExecutar(alvo.ctrl, alvo.info);
        });
    }

    // Formulários
    const formExec = document.getElementById('formExecutarControle');
    if (formExec) formExec.addEventListener('submit', salvarExecucao);

    const formProrrog = document.getElementById('formProrrogarVencimento');
    if (formProrrog) formProrrog.addEventListener('submit', salvarProrrogacao);

    document.getElementById('exec-data-input')?.addEventListener('input', atualizarPreviaExecucao);
    document.getElementById('prorrog-dias-input')?.addEventListener('input', atualizarPreviaProrrogacao);
    document.getElementById('prorrog-data-input')?.addEventListener('input', atualizarPreviaProrrogacao);

    // Botões estáticos e filtros de status
    setupStaticListeners();

    // 2. Carregar os dados. O Calendário abre a tela já filtrada pela aeronave.
    const aeronave = new URLSearchParams(window.location.search).get('aeronave');
    // @ts-ignore
    if (aeronave && filtroTexto) filtroTexto.value = aeronave;
    await carregarMatriz();
});

/**
 * @returns {void}
 */
function setupStaticListeners() {
    const btnTodos = document.getElementById('btn-filtro-todos');
    if (btnTodos) btnTodos.addEventListener('click', () => filtrarStatus('todos'));
    
    const btnWarn = document.getElementById('btn-filtro-warn');
    if (btnWarn) btnWarn.addEventListener('click', () => filtrarStatus('warn'));
    
    const btnDanger = document.getElementById('btn-filtro-danger');
    if (btnDanger) btnDanger.addEventListener('click', () => filtrarStatus('danger'));

    const btnProrrogado = document.getElementById('btn-filtro-prorrogado');
    if (btnProrrogado) btnProrrogado.addEventListener('click', () => filtrarStatus('prorrogado'));

    // Botões de fechar/cancelar modais
    document.getElementById('btn-close-exec-modal')?.addEventListener('click', closeModalExecutar);
    document.getElementById('btn-cancelar-exec')?.addEventListener('click', closeModalExecutar);
    document.getElementById('btn-close-prorrog-modal')?.addEventListener('click', closeModalProrrogar);
    document.getElementById('btn-cancelar-prorrog')?.addEventListener('click', closeModalProrrogar);

    // Ações de modais
    document.getElementById('btn-abrir-prorrog-modal')?.addEventListener('click', openModalProrrogarFromExec);
    document.getElementById('btn-cancelar-prorrogacao')?.addEventListener('click', cancelarProrrogacao);
}

// ─────────────────────────────────────────────
// Carregamento de Dados
// ─────────────────────────────────────────────

/**
 * @returns {Promise<void>}
 */
async function carregarMatriz() {
    const grid = document.getElementById('vencimentos-grid');
    if (!grid) return;
    try {
        // @ts-ignore
        const dados = await apiFetch('/vencimentos/matriz');
        matrizGlobal = dados;

        if (!dados.aeronaves || dados.aeronaves.length === 0) {
            grid.innerHTML = `
                <div class="card glass-panel" style="padding: 3rem; text-align: center; color: var(--text-secondary);">
                    Nenhum dado de vencimento configurado.
                    Acesse <a href="/configuracoes" style="color: var(--primary-color);">Configurações</a>
                    para cadastrar equipamentos e regras de controle.
                </div>`;
            return;
        }

        // Mostrar contadores
        const summaryCards = document.getElementById('summary-cards');
        if (summaryCards) summaryCards.style.display = 'grid';
        const secaoCron = document.getElementById('secao-cronograma');
        if (secaoCron) secaoCron.style.display = 'block';
        
        atualizarContadores(dados.aeronaves);
        aplicarFiltros();
        renderizarCronograma(dados.aeronaves);

    } catch (err) {
        console.error(err);
        grid.innerHTML = `<div class="card glass-panel" style="padding: 2rem; text-align: center; color: var(--status-danger);">
            Erro ao carregar dados: ${// @ts-ignore
            escapeHtml(err.message)}
        </div>`;
    }
}

// ─────────────────────────────────────────────
// Renderização
// ─────────────────────────────────────────────

/**
 * @param {VencimentoAeronave[]} aeronaves
 * @returns {void}
 */
function renderizarGrid(aeronaves) {
    const grid = document.getElementById('vencimentos-grid');
    if (!grid) return;
    grid.innerHTML = '';

    if (aeronaves.length === 0) {
        grid.innerHTML = `<div class="card" style="padding: 2rem; text-align: center; color: var(--text-secondary);">
            Nenhuma aeronave encontrada com os filtros aplicados.
        </div>`;
        return;
    }

    aeronaves.forEach(aeronave => {
        const card = criarCardAeronave(aeronave);
        grid.appendChild(card);
    });
}

/**
 * @param {VencimentoAeronave} aeronave
 * @returns {HTMLDivElement}
 */
function criarCardAeronave(aeronave) {
    const wrapper = document.createElement('div');
    wrapper.className = 'acft-card';
    wrapper.dataset.matricula = aeronave.matricula;

    // Calcular totais de status para esta aeronave
    let ok = 0, warn = 0, danger = 0, pendente = 0, prorrog = 0, incompleto = 0;
    aeronave.slots.forEach(slot => {
        slot.controles.forEach(ctrl => {
            const s = (ctrl.status || '').toUpperCase();
            if (s === 'OK') ok++;
            else if (s === 'VENCENDO') warn++;
            else if (s === 'VENCIDO') danger++;
            else if (s === 'PRORROGADO') prorrog++;
            else if (s === 'DESINSTALADO') incompleto++;
            else pendente++;
        });
    });

    // Pills de resumo da aeronave (Apenas números com tooltip)
    let pillsHtml = '';
    if (danger > 0) pillsHtml += `<span class="pill pill-danger" title="${danger} Vencido(s)">${danger}</span>`;
    if (warn > 0) pillsHtml += `<span class="pill pill-warn" title="${warn} A Vencer">${warn}</span>`;
    if (prorrog > 0) pillsHtml += `<span class="pill pill-prorrogado" title="${prorrog} Prorrogado(s)">${prorrog}</span>`;

    const isVencido = danger > 0 || aeronave.status_vencimento === 'VENCIDO';
    wrapper.className = `acft-card ${isVencido ? 'vencida' : ''}`;
    wrapper.dataset.matricula = aeronave.matricula;

    // Header do card
    const header = document.createElement('div');
    const isAllOk = !isVencido && incompleto === 0 && (ok > 0 || warn > 0 || prorrog > 0);
    const temControles = (ok + danger + warn + prorrog + incompleto + pendente) > 0;
    
    header.className = `acft-card-header ${isAllOk ? 'status-all-ok' : ''}`;
    
    // Status operacional da aeronave (Sincronizado com Frota)
    const statusAnv = (aeronave.status_aeronave || 'DISPONIVEL').toUpperCase();
    let statusAnvCls = 'badge-resolvida'; // Default DISPONIVEL/OPERACIONAL
    if (statusAnv === 'INDISPONIVEL') statusAnvCls = 'badge-pesquisa';
    else if (statusAnv === 'INSPEÇÃO') statusAnvCls = 'badge-inspecao';
    else if (statusAnv === 'ESTOCADA') statusAnvCls = 'badge-estocada';
    else if (statusAnv === 'INATIVA') statusAnvCls = 'badge-aberta';
    else if (statusAnv === 'OPERACIONAL') statusAnvCls = 'badge-resolvida';

    // @ts-ignore
    header.innerHTML = `
        <div style="display: flex; align-items: center; gap: 1rem;">
            <span class="acft-matricula">${escapeHtml(aeronave.matricula)}</span>
            <div class="acft-status-pills">
                ${pillsHtml || (temControles ? '' : '<span style="font-size:0.8rem;color:var(--text-secondary);">Sem controles</span>')}
            </div>
        </div>
        <span class="badge ${statusAnvCls}" style="font-size: 0.65rem; padding: 0.2rem 0.6rem; border: 1px solid rgba(255,255,255,0.1)">${escapeHtml(statusAnv)}</span>
    `;

    // Body com chips de equipamentos
    const body = document.createElement('div');
    body.className = 'acft-card-body';

    aeronave.slots.forEach(slot => {
        const chip = criarChipEquipamento(slot, aeronave);
        body.appendChild(chip);
    });

    // Toggle collapse — inicia recolhido
    body.style.display = 'none';

    header.addEventListener('click', () => {
        const isOpen = body.style.display !== 'none';
        body.style.display = isOpen ? 'none' : 'flex';
    });

    wrapper.appendChild(header);
    wrapper.appendChild(body);
    return wrapper;
}

/**
 * @param {VencimentoSlot} slot
 * @param {VencimentoAeronave} aeronave
 * @returns {HTMLDivElement}
 */
function criarChipEquipamento(slot, aeronave) {
    const chip = document.createElement('div');
    chip.className = 'equip-chip';
    const comEtiqueta = Oficinas.mostrarEtiquetas("VENCIMENTOS");
    if (comEtiqueta) Oficinas.faixa(chip, [slot.oficina]);
    const altera = Oficinas.podeAlterar(slot.oficina);

    // nome_posicao identifica o slot físico (ex.: CMFD1, CMFD2); sistema é o
    // nome genérico do PN e não distingue slots que compartilham o mesmo PN.
    const nomeChip = slot.nome_posicao || slot.sistema;

    const snClass = slot.numero_serie ? '' : 'empty';
    const snText = slot.numero_serie || '— vazio —';

    let controlesHtml = '';
    slot.controles.forEach(ctrl => {
        const statusCls = mapStatusCls(ctrl.status);
        const isDesinstalado = ctrl.status === 'DESINSTALADO';
        const isProrrogado = ctrl.prorrogado;
        const dataVenc = ctrl.data_nova_vencimento || ctrl.data_vencimento;
        const dataText = dataVenc ? formatarData(dataVenc) : (isDesinstalado ? 'DESINSTALADO' : '---');
        const vencId = ctrl.vencimento_id || '';
        const infoLabel = `${aeronave.matricula} / ${nomeChip} / ${ctrl.tipo_controle_nome}`;

        if (vencId) controlesPorId.set(vencId, { ctrl, info: infoLabel });

        let titleText = isProrrogado 
            ? `PRORROGADO (Engenharia) Doc: ${ctrl.numero_documento_prorrogacao || 'N/A'}\nNova Data: ${dataText}\nVenc. Original: ${formatarData(ctrl.data_vencimento || '')}`
            : (ctrl.data_vencimento ? 'Vence: ' + formatarData(ctrl.data_vencimento) : 'Sem execução registrada');
        
        if (isDesinstalado) titleText = "Nenhum equipamento instalado nesta posição";
        
        if (ctrl.data_ultima_exec) {
            titleText += `\nÚltima Execução: ${formatarData(ctrl.data_ultima_exec)}`;
            if (ctrl.executado_por_trigrama) {
                titleText += ` por ${ctrl.executado_por_trigrama}`;
            }
        }

        // @ts-ignore
        controlesHtml += `
            <div class="ctrl-row ${statusCls} ${altera && vencId && slot.numero_serie ? 'clickable-control' : ''}" 
                 title="${escapeHtml(titleText)}"
                 data-venc-id="${escapeHtml(vencId)}">
                <span class="ctrl-nome">${escapeHtml(ctrl.tipo_controle_nome)}${isProrrogado ? '*' : ''}</span>
                <span class="ctrl-data">${dataText}</span>
            </div>
        `;
    });

    // @ts-ignore
    chip.innerHTML = `
        <div class="equip-chip-name">${escapeHtml(nomeChip)}${comEtiqueta ? ` ${Oficinas.etiquetas([slot.oficina])}` : ''}</div>
        <div class="equip-chip-sn ${snClass}">${escapeHtml(snText)}</div>
        <div class="equip-chip-controls">${controlesHtml}</div>
    `;

    return chip;
}

// ─────────────────────────────────────────────
// Contadores e Filtros
// ─────────────────────────────────────────────

/**
 * @param {VencimentoAeronave[]} aeronaves
 * @returns {void}
 */
function atualizarContadores(aeronaves) {
    let ok = 0, warn = 0, danger = 0, prorrog = 0;
    aeronaves.forEach(a => {
        a.slots.forEach(s => {
            s.controles.forEach(c => {
                const st = (c.status || '').toUpperCase();
                if (st === 'OK') ok++;
                else if (st === 'VENCENDO') warn++;
                else if (st === 'VENCIDO') danger++;
                else if (st === 'PRORROGADO') prorrog++;
            });
        });
    });
    const cntOk = document.getElementById('cnt-ok');
    const cntWarn = document.getElementById('cnt-warn');
    const cntDanger = document.getElementById('cnt-danger');
    const cntProrrog = document.getElementById('cnt-prorrogado');
    if (cntOk) cntOk.innerText = String(ok);
    if (cntWarn) cntWarn.innerText = String(warn);
    if (cntDanger) cntDanger.innerText = String(danger);
    if (cntProrrog) cntProrrog.innerText = String(prorrog);
}

/**
 * @param {string} tipo
 * @returns {void}
 */
function filtrarStatus(tipo) {
    filtroStatusAtual = tipo;
    aplicarFiltros();
}

/**
 * @returns {void}
 */
function aplicarFiltros() {
    if (!matrizGlobal) return;

    /** @type {HTMLInputElement | null} */
    const filtroEl = document.querySelector('#filtro-vencimentos');
    const termo = filtroEl ? filtroEl.value.toLowerCase() : "";

    let aeronaves = matrizGlobal.aeronaves.filter(a => {
        // Filtro por texto
        if (termo) {
            const matchMatricula = a.matricula.toLowerCase().includes(termo);
            const matchSlot = a.slots.some(s =>
                s.sistema.toLowerCase().includes(termo) ||
                (s.nome_posicao || '').toLowerCase().includes(termo)
            );
            if (!matchMatricula && !matchSlot) return false;
        }
        // Filtro por status
        if (filtroStatusAtual !== 'todos') {
            const temProblema = a.slots.some(s =>
                s.controles.some(c => {
                    const st = (c.status || '').toUpperCase();
                    if (filtroStatusAtual === 'warn') return st === 'VENCENDO';
                    if (filtroStatusAtual === 'danger') return st === 'VENCIDO';
                    if (filtroStatusAtual === 'prorrogado') return st === 'PRORROGADO';
                    return false;
                })
            );
            if (!temProblema) return false;
        }
        return true;
    });

    renderizarGrid(aeronaves);
}
 
/**
 * @param {VencimentoAeronave[]} aeronaves
 * @returns {void}
 */
function renderizarCronograma(aeronaves) {
    const body = document.getElementById('cronograma-body');
    const containerVazio = document.getElementById('cronograma-vazio');
    const tabela = document.getElementById('tabela-cronograma');
    
    if (!body || !containerVazio || !tabela) return;

    body.innerHTML = '';
    
    // 1. Coletar todos os controles com data
    /** @type {any[]} */
    const itens = [];
    // @ts-ignore
    const hoje = hojeLocalIso();
    const limite = somarMeses(hoje, 6);
 
    aeronaves.forEach(acft => {
        acft.slots.forEach(slot => {
            slot.controles.forEach(ctrl => {
                const dataStr = ctrl.data_nova_vencimento || ctrl.data_vencimento;
                if (!dataStr) return;
 
                if (dataStr >= hoje && dataStr <= limite) {
                    itens.push({
                        aeronave: acft.matricula,
                        sistema: slot.nome_posicao || slot.sistema,
                        controle: ctrl.tipo_controle_nome,
                        oficina: slot.oficina,
                        vencimento: dataStr,
                        status: ctrl.status
                    });
                }
            });
        });
    });
 
    if (itens.length === 0) {
        tabela.style.display = 'none';
        containerVazio.style.display = 'block';
        return;
    }
 
    tabela.style.display = 'table';
    containerVazio.style.display = 'none';
 
    // 2. Ordenar por data
    itens.sort((a, b) => a.vencimento.localeCompare(b.vencimento));
 
    // 3. Renderizar
    const comEtiqueta = Oficinas.mostrarEtiquetas("VENCIMENTOS");
    itens.forEach(it => {
        const tr = document.createElement('tr');
        const statusCls = mapStatusCls(it.status);
        const statusLabel = (it.status === 'VENCENDO') ? 'A VENCER' : (it.status || 'OK');
 
        // @ts-ignore
        tr.innerHTML = `
            <td><span style="font-weight:600; color:var(--text-primary);">${escapeHtml(it.sistema)}</span>${comEtiqueta ? ` ${Oficinas.etiquetas([it.oficina])}` : ''}</td>
            <td><span class="cron-acft">${escapeHtml(it.aeronave)}</span></td>
            <td>${escapeHtml(it.controle)}</td>
            <td><span class="cron-date">${formatarData(it.vencimento)}</span></td>
            <td><span class="badge ${statusCls.replace('status-', 'badge-')}" style="font-size:0.65rem;">${statusLabel}</span></td>
        `;
        body.appendChild(tr);
    });
}

// ─────────────────────────────────────────────
// Utilitários
// ─────────────────────────────────────────────

/**
 * @param {string} status
 * @returns {string}
 */
function mapStatusCls(status) {
    if (!status) return 'status-pendente';
    switch (status.toUpperCase()) {
        case 'OK': return 'status-ok';
        case 'VENCENDO': return 'status-vencendo';
        case 'VENCIDO': return 'status-vencido';
        case 'PRORROGADO': return 'status-prorrogado';
        case 'DESINSTALADO': return 'status-incompleta';
        default: return 'status-pendente';
    }
}

/**
 * @param {string} dataStr
 * @returns {string}
 */
function formatarData(dataStr) {
    if (!dataStr) return '---';
    const [y, m, d] = dataStr.split('-');
    return `${d}/${m}/${y}`;
}

/**
 * Soma meses como o servidor: 31/08 + 6 meses = 28/02 (ou 29).
 * @param {string} dataStr
 * @param {number} meses
 * @returns {string}
 */
function somarMeses(dataStr, meses) {
    const [y, m, d] = dataStr.split('-').map(Number);
    const ultimoDia = new Date(y, m - 1 + meses + 1, 0).getDate();
    // @ts-ignore
    return dataLocalIso(new Date(y, m - 1 + meses, Math.min(d, ultimoDia)));
}

/**
 * @param {string} dataStr
 * @param {number} dias
 * @returns {string}
 */
function somarDias(dataStr, dias) {
    const [y, m, d] = dataStr.split('-').map(Number);
    // @ts-ignore
    return dataLocalIso(new Date(y, m - 1, d + dias));
}

/**
 * @param {string} seletor
 * @returns {string}
 */
function valorDe(seletor) {
    /** @type {HTMLInputElement | null} */
    const el = document.querySelector(seletor);
    return el ? el.value.trim() : '';
}

/**
 * @param {string} id
 * @param {string} texto
 * @returns {void}
 */
function escrever(id, texto) {
    const el = document.getElementById(id);
    if (el) el.textContent = texto;
}

// ─────────────────────────────────────────────
// Modal de Execução
// ─────────────────────────────────────────────

/**
 * @param {VencimentoControle} ctrl
 * @param {string} info
 * @returns {void}
 */
function openModalExecutar(ctrl, info) {
    controleAtual = ctrl;
    escrever('exec-info-label', info);

    /** @type {HTMLInputElement | null} */
    const execData = document.querySelector('#exec-data-input');
    // @ts-ignore
    if (execData) execData.value = hojeLocalIso();

    const execLastLabel = document.getElementById('exec-last-label');
    if (execLastLabel) {
        const autor = ctrl.executado_por_trigrama ? ` por ${ctrl.executado_por_trigrama}` : '';
        execLastLabel.textContent = `Última Execução: ${formatarData(ctrl.data_ultima_exec || '')}${autor}`;
        execLastLabel.style.display = ctrl.data_ultima_exec ? 'block' : 'none';
    }

    const alerta = document.getElementById('exec-prorrog-alert');
    if (alerta) alerta.style.display = ctrl.prorrogado ? 'block' : 'none';
    escrever('exec-prorrog-desc',
        `Até ${formatarData(ctrl.data_nova_vencimento || '')} (Doc: ${ctrl.numero_documento_prorrogacao || 'N/A'})`);

    atualizarPreviaExecucao();
    const modal = document.getElementById('modal-executar-controle');
    if (modal) modal.style.display = 'flex';
}

/**
 * A data escolhida é anterior à última execução?
 * @param {string} data
 * @returns {boolean}
 */
function ehRetroativa(data) {
    return Boolean(data && controleAtual?.data_ultima_exec && data < controleAtual.data_ultima_exec);
}

/**
 * Mostra o vencimento que a data vai gerar e pede o motivo se ela for retroativa.
 * @returns {void}
 */
function atualizarPreviaExecucao() {
    if (!controleAtual) return;
    const data = valorDe('#exec-data-input');
    escrever('exec-previa', data ? `Novo vencimento: ${formatarData(somarMeses(data, controleAtual.periodicidade_meses))}` : '');

    const retroativa = ehRetroativa(data);
    const aviso = document.getElementById('exec-retroativa');
    if (aviso) aviso.hidden = !retroativa;
    /** @type {HTMLTextAreaElement | null} */
    const motivo = document.querySelector('#exec-motivo-input');
    if (motivo) motivo.required = retroativa;
    escrever('btnConfirmarExec', retroativa ? 'Confirmar data anterior' : 'Confirmar');
}

/**
 * @returns {void}
 */
function closeModalExecutar() {
    const modal = document.getElementById('modal-executar-controle');
    if (modal) modal.style.display = 'none';
    const form = document.getElementById('formExecutarControle');
    // @ts-ignore
    if (form) form.reset();
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function salvarExecucao(e) {
    e.preventDefault();
    const id = controleAtual?.vencimento_id;
    const data = valorDe('#exec-data-input');
    const retroativa = ehRetroativa(data);

    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector('#btnConfirmarExec');

    if (!id) { 
        // @ts-ignore
        showToast('Nenhum controle selecionado.', 'error'); 
        return; 
    }

    if (btn) btn.disabled = true;
    try {
        // @ts-ignore
        await apiFetch(`/vencimentos/${id}/executar`, {
            method: 'PATCH',
            body: {
                data_ultima_exec: data,
                confirmar_retroativa: retroativa,
                observacao: retroativa ? valorDe('#exec-motivo-input') : null
            }
        });
        // @ts-ignore
        showToast('Execução registrada com sucesso!', 'success');
        closeModalExecutar();
        await carregarMatriz();
    } catch (err) {
        // @ts-ignore
        showToast(err.message || 'Erro ao registrar execução.', 'error');
    } finally {
        if (btn) btn.disabled = false;
    }
}

// ─────────────────────────────────────────────
// Modal de Prorrogação
// ─────────────────────────────────────────────

/**
 * @returns {void}
 */
function openModalProrrogarFromExec() {
    escrever('prorrog-info-label', document.getElementById('exec-info-label')?.textContent || '');
    closeModalExecutar();

    /** @type {HTMLInputElement | null} */
    const prorrogData = document.querySelector('#prorrog-data-input');
    // @ts-ignore
    if (prorrogData) prorrogData.value = hojeLocalIso();
    atualizarPreviaProrrogacao();

    const modal = document.getElementById('modal-prorrogacao-vencimento');
    if (modal) modal.style.display = 'flex';
}

/**
 * Mostra o prazo atual e o novo. Os dias somam ao prazo que está valendo.
 * @returns {void}
 */
function atualizarPreviaProrrogacao() {
    if (!controleAtual) return;
    const prazo = controleAtual.data_nova_vencimento || controleAtual.data_vencimento;
    const base = prazo || valorDe('#prorrog-data-input');
    const dias = parseInt(valorDe('#prorrog-dias-input'), 10);
    const origem = prazo
        ? `Prazo atual: ${formatarData(prazo)}${controleAtual.prorrogado ? ' (já prorrogado)' : ''}.`
        : 'Sem vencimento registrado: conta da data de concessão.';
    escrever('prorrog-previa', base && dias > 0 ? `${origem} Novo prazo: ${formatarData(somarDias(base, dias))}.` : origem);
}

/**
 * @returns {void}
 */
function closeModalProrrogar() {
    const modal = document.getElementById('modal-prorrogacao-vencimento');
    if (modal) modal.style.display = 'none';
    const form = document.getElementById('formProrrogarVencimento');
    // @ts-ignore
    if (form) form.reset();
}

/**
 * @param {Event} e
 * @returns {Promise<void>}
 */
async function salvarProrrogacao(e) {
    e.preventDefault();
    const id = controleAtual?.vencimento_id;
    if (!id) return;

    /** @type {HTMLButtonElement | null} */
    const btn = document.querySelector('#btnConfirmarProrrog');

    if (btn) btn.disabled = true;
    try {
        // @ts-ignore
        await apiFetch(`/vencimentos/${id}/prorrogar`, {
            method: 'POST',
            body: {
                numero_documento: valorDe('#prorrog-doc-input'),
                data_concessao: valorDe('#prorrog-data-input'),
                dias_adicionais: parseInt(valorDe('#prorrog-dias-input'), 10),
                motivo: valorDe('#prorrog-motivo-input') || null
            }
        });
        // @ts-ignore
        showToast('Prorrogação concedida com sucesso!', 'success');
        closeModalProrrogar();
        await carregarMatriz();
    } catch (err) {
        // @ts-ignore
        showToast(err.message || 'Erro ao registrar prorrogação.', 'error');
    } finally {
        if (btn) btn.disabled = false;
    }
}

/**
 * @returns {Promise<void>}
 */
async function cancelarProrrogacao() {
    const id = controleAtual?.vencimento_id;
    if (!id) return;
    
    if (!confirm('Cancelar a prorrogação deste item? Volta a valer o prazo anterior.')) return;
    
    try {
        // @ts-ignore
        const resposta = await apiFetch(`/vencimentos/${id}/prorrogar`, {
            method: 'DELETE'
        });
        const ate = resposta?.prorrogado_ate;
        // @ts-ignore
        showToast(ate ? `Prorrogação cancelada. Volta a valer a anterior, até ${formatarData(ate)}.` : 'Prorrogação cancelada.', 'success');
        closeModalExecutar();
        await carregarMatriz();
    } catch (err) {
        // @ts-ignore
        showToast(err.message || 'Erro ao cancelar prorrogação.', 'error');
    }
}
