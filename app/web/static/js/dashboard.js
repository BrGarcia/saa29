// @ts-check

/**
 * app/web/static/js/dashboard.js
 * Lógica de controle para o Dashboard Central.
 * Consome o endpoint consolidado /dashboard/resumo.
 */

/**
 * `por_oficina` traz a parte de cada oficina que a pessoa vê. A pane em conjunto conta uma
 * vez no total e aparece na parte das duas.
 *
 * @typedef {Object} DashboardPane
 * @property {string} id
 * @property {string} matricula
 * @property {string} sistema
 * @property {string} data_abertura
 * @property {string[]} oficinas
 */

/**
 * @typedef {Object} DashboardResumoPanes
 * @property {number} total_abertas
 * @property {number} total_resolvidas_mes
 * @property {DashboardPane[]} panes_criticas
 * @property {Record<string, {abertas: number, resolvidas_mes: number}>} por_oficina
 */

/**
 * @typedef {Object} DashboardVencimentos
 * @property {number} ok
 * @property {number} vencendo
 * @property {number} vencido
 * @property {number} prorrogado
 * @property {Record<string, Record<string, number>>} [por_oficina]
 */

/**
 * @typedef {Object} DashboardInspecao
 * @property {string} inspecao_id
 * @property {string} status
 * @property {string} matricula
 * @property {string[]} [tipos]
 * @property {{oficina: string, situacao: keyof typeof SITUACAO_DA_PARTE}[]} oficinas
 */

/**
 * @typedef {Object} DashboardMovimentacao
 * @property {string} tipo
 * @property {string} aeronave_matricula
 * @property {string} descricao
 * @property {string} data
 * @property {string} oficina
 */

/**
 * @typedef {Object} DashboardAeronave
 * @property {string} matricula
 * @property {string} status
 */

/**
 * @typedef {Object} DashboardFrota
 * @property {DashboardAeronave[]} aeronaves
 */

/**
 * @typedef {Object} DashboardData
 * @property {DashboardResumoPanes} panes
 * @property {DashboardVencimentos} vencimentos
 * @property {DashboardInspecao[]} inspecoes_ativas
 * @property {DashboardMovimentacao[]} movimentacoes_recentes
 * @property {DashboardFrota} frota
 */

document.addEventListener('DOMContentLoaded', async () => {
    carregarEfetivo();
    await carregarDashboard();

    // Auto-refresh a cada 5 minutos
    setInterval(carregarDashboard, 5 * 60 * 1000);
    setInterval(carregarEfetivo, 5 * 60 * 1000);

    // Event Listeners para navegação e ações
    configurarEventos();

    // Inicializar Calendário
    initCalendar();
});

/**
 * @returns {Promise<void>}
 */
async function carregarDashboard() {
    try {
        /** @type {DashboardData} */
        // @ts-ignore
        const data = await apiFetch('/dashboard/resumo');

        if (!data) return;

        renderPanes(data.panes);
        renderVencimentos(data.vencimentos);
        renderInspecoes(data.inspecoes_ativas);
        renderInventario(data.movimentacoes_recentes);
        renderFrota(data.frota);

    } catch (error) {
        console.error("Erro ao carregar dashboard:", error);
    }
}

/**
 * @returns {void}
 */
function configurarEventos() {
    // Botão Registrar Pane
    const btnRegistrar = document.getElementById('btn-registrar-pane');
    if (btnRegistrar) {
        btnRegistrar.addEventListener('click', (e) => {
            e.stopPropagation(); // Evita clique no card
            window.location.href = '/panes?action=new';
        });
    }

    // Cards Clicáveis (Navegação Direta)
    document.getElementById('stat-panes-abertas')?.addEventListener('click', () => window.location.href = '/panes');
    document.getElementById('stat-panes-resolvidas')?.addEventListener('click', () => window.location.href = '/panes');
    document.getElementById('card-vencimentos')?.addEventListener('click', () => window.location.href = '/vencimentos');
    document.getElementById('card-efetivo')?.addEventListener('click', () => window.location.href = '/efetivo');
    document.getElementById('card-frota')?.addEventListener('click', () => window.location.href = '/frota');
}

/** 
 * Renderizadores 
 */

/**
 * A parte de cada oficina, embaixo do total. Some se a pessoa vê uma só.
 * @param {string} idDoTotal
 * @param {Record<string, any>} porOficina
 * @param {string} campo
 * @returns {void}
 */
function mostrarPartes(idDoTotal, porOficina, campo) {
    const total = document.getElementById(idDoTotal);
    if (!total) return;
    total.parentElement?.querySelector('.partes-oficinas')?.remove();
    const siglas = Object.keys(porOficina || {});
    if (siglas.length < 2) return;
    const partes = document.createElement('span');
    partes.className = 'partes-oficinas';
    partes.innerHTML = siglas.map((s) => `<span class="parte-oficina">${Oficinas.etiquetas([s])} ${porOficina[s][campo]}</span>`).join('');
    total.after(partes);
}

/**
 * @param {DashboardResumoPanes} data
 * @returns {void}
 */
function renderPanes(data) {
    const valAbertas = document.getElementById('val-panes-abertas');
    const valResolvidas = document.getElementById('val-panes-resolvidas');
    const listContainer = document.getElementById('panes-criticas-list');

    // Remove skeleton-text classes
    if (valAbertas) {
        valAbertas.classList.remove('skeleton-text');
        valAbertas.textContent = String(data.total_abertas);
    }
    if (valResolvidas) {
        valResolvidas.classList.remove('skeleton-text');
        valResolvidas.textContent = String(data.total_resolvidas_mes);
    }

    mostrarPartes('val-panes-abertas', data.por_oficina, 'abertas');
    mostrarPartes('val-panes-resolvidas', data.por_oficina, 'resolvidas_mes');

    if (!listContainer) return;

    if (!data.panes_criticas || data.panes_criticas.length === 0) {
        listContainer.innerHTML = '<div class="loading-placeholder">Nenhuma pane aberta pendente. Operação limpa.</div>';
        return;
    }

    listContainer.innerHTML = data.panes_criticas.map(pane => `
        <a href="/panes/${pane.id}/detalhes" class="list-item">
            <div class="item-main">
                <span class="item-tag">${escapeHtml(pane.matricula)}</span>
                ${Oficinas.mostrarEtiquetas('PANES') ? Oficinas.etiquetas(pane.oficinas) : ''}
                <span class="item-desc">${escapeHtml(pane.sistema || 'Geral')}</span>
            </div>
            <span class="item-meta">${formatarDataRelativa(pane.data_abertura)}</span>
        </a>
    `).join('');
}

/**
 * @param {DashboardVencimentos} data
 * @returns {void}
 */
function renderVencimentos(data) {
    const elOk = document.getElementById('val-venc-ok');
    const elWarning = document.getElementById('val-venc-avencer');
    const elDanger = document.getElementById('val-venc-vencido');
    const elProrrogado = document.getElementById('val-venc-prorrogado');

    [elOk, elWarning, elDanger, elProrrogado].forEach(el => {
        if (el) {
            el.classList.remove('skeleton-text');
        }
    });

    if (elOk) elOk.textContent = String(data.ok || 0);
    if (elWarning) elWarning.textContent = String(data.vencendo || 0);
    if (elDanger) elDanger.textContent = String(data.vencido || 0);
    if (elProrrogado) elProrrogado.textContent = String(data.prorrogado || 0);

    [['val-venc-ok', 'ok'], ['val-venc-avencer', 'vencendo'], ['val-venc-vencido', 'vencido'], ['val-venc-prorrogado', 'prorrogado']]
        .forEach(([id, campo]) => mostrarPartes(id, data.por_oficina || {}, campo));
}

/** O que falta na parte de uma oficina, para a dica do item. */
const SITUACAO_DA_PARTE = {
    PENDENTE: 'cartões pendentes',
    SEM_CARTOES: 'sem cartões, falta finalizar',
    A_FINALIZAR: 'cartões cumpridos, falta finalizar',
    FINALIZADA: 'finalizada',
};

/**
 * @param {DashboardInspecao[]} inspecoes
 * @returns {void}
 */
function renderInspecoes(inspecoes) {
    const list = document.getElementById('inspecoes-list');
    if (!list) return;

    if (!inspecoes || inspecoes.length === 0) {
        list.innerHTML = '<div class="loading-placeholder">Nenhuma inspeção para mostrar.</div>';
        return;
    }

    list.innerHTML = inspecoes.map(insp => {
        const tipos = (insp.tipos && insp.tipos.length > 0) ? insp.tipos.join(' + ') : 'Inspeção';
        const color = insp.status === 'EM_ANDAMENTO' ? 'var(--status-ok)' : 'var(--status-warning)';
        const cumprida = (/** @type {{situacao: string}} */ o) => ['A_FINALIZAR', 'FINALIZADA'].includes(o.situacao);
        const dica = insp.oficinas.map((o) => `${o.oficina}: ${SITUACAO_DA_PARTE[o.situacao]}`).join(' · ');
        return `
            <a href="/inspecoes/${insp.inspecao_id}/detalhes" class="chip${insp.oficinas.every(cumprida) ? ' chip-cumprida' : ''}" title="${escapeHtml(dica)}">
                <span class="chip-status" style="background: ${color}"></span>
                ${escapeHtml(insp.matricula)} — ${escapeHtml(tipos)}
                ${Oficinas.mostrarEtiquetas('INSPECOES') ? insp.oficinas.map((o) => `<span class="${cumprida(o) ? 'parte-cumprida' : ''}">${Oficinas.etiquetas([o.oficina])}</span>`).join(' ') : ''}
            </a>
        `;
    }).join('');
}

/**
 * @param {DashboardMovimentacao[]} movimentacoes
 * @returns {void}
 */
function renderInventario(movimentacoes) {
    const list = document.getElementById('movimentacoes-list');
    if (!list) return;

    if (!movimentacoes || movimentacoes.length === 0) {
        list.innerHTML = '<div class="loading-placeholder">Nenhuma movimentação recente.</div>';
        return;
    }

    list.innerHTML = movimentacoes.map(mov => `
        <div class="feed-item">
            <span class="feed-icon">${mov.tipo === 'REMOCAO' ? '📤' : '📥'}</span>
            <div class="feed-content">
                <span class="feed-title">
                    <strong>${escapeHtml(mov.aeronave_matricula || 'Item')}</strong>: ${escapeHtml(mov.descricao)}
                    ${Oficinas.mostrarEtiquetas('INVENTARIO') ? Oficinas.etiquetas([mov.oficina]) : ''}
                </span>
                <span class="feed-date">${formatarDataSimples(mov.data)}</span>
            </div>
        </div>
    `).join('');
}

/**
 * @param {DashboardFrota} data
 * @returns {void}
 */
function renderFrota(data) {
    const container = document.getElementById('frota-stats');
    if (!container) return;

    if (!data.aeronaves || data.aeronaves.length === 0) {
        container.innerHTML = '<div class="loading-placeholder">Sem aeronaves na frota.</div>';
        return;
    }

    /** @type {Record<string, string>} */
    const colorMap = {
        'DISPONIVEL': 'var(--status-ok)',
        'OPERACIONAL': 'var(--primary-color)',
        'INDISPONIVEL': 'var(--status-danger)',
        'INSPEÇÃO': '#3B83F6', // Laranja para diferenciar bem do verde
        'INSPECÃO': '#3B83F6',
        'INSPECAO': '#3B83F6',
        'ESTOCADA': '#95a5a6',
        'INATIVA': '#11283eff'
    };

    container.innerHTML = data.aeronaves.map(a => {
        const color = colorMap[a.status.toUpperCase()] || 'var(--bg-tertiary)';
        return `
            <div class="f-pill" style="border-left: 3px solid ${color}" title="Status: ${a.status}">
                <span class="f-pill-dot" style="background: ${color}"></span>
                ${escapeHtml(a.matricula)}
            </div>
        `;
    }).join('');
}

/**
 * Cartão "Efetivo hoje": os militares ativos das oficinas marcadas na barra superior, ou
 * todos sem nenhuma marcada, com os indisponíveis primeiro.
 * @returns {Promise<void>}
 */
async function carregarEfetivo() {
    const lista = document.getElementById('efetivo-lista');
    const total = document.getElementById('efetivo-total');
    if (!lista || !total) return;

    try {
        // @ts-ignore
        const [usuarios] = await Promise.all([apiFetch('/auth/usuarios'), carregarIndisponiveis()]);
        // @ts-ignore
        const marcadas = Oficinas.selecionadas();
        // @ts-ignore
        const militares = usuarios.filter((u) => !marcadas.length || u.oficinas.some((o) => marcadas.includes(o)))
            // @ts-ignore
            .map((u) => ({ ...u, ...situacaoHoje(u) }));
        // A API já devolve em ordem alfabética, que a ordenação preserva.
        // @ts-ignore
        militares.sort((a, b) => Number(b.indisponivel) - Number(a.indisponivel));

        // @ts-ignore
        lista.replaceChildren(...militares.map((m) => {
            const li = document.createElement('li');
            const nome = document.createElement('span');
            nome.textContent = `${m.posto} ${m.nome}`;
            const situacao = document.createElement('span');
            situacao.className = m.indisponivel ? 'efetivo-situacao indisponivel' : 'efetivo-situacao';
            situacao.textContent = m.texto;
            li.append(nome, situacao);
            return li;
        }));

        // @ts-ignore
        const disponiveis = militares.filter((m) => !m.indisponivel).length;
        // @ts-ignore
        total.textContent = veTodasIndisponibilidades() ? `${disponiveis} de ${militares.length} disponíveis` : '';
    } catch (error) {
        console.error("Erro ao carregar efetivo:", error);
        const li = document.createElement('li');
        li.className = 'loading-placeholder';
        li.textContent = 'Erro ao carregar o efetivo.';
        lista.replaceChildren(li);
        total.textContent = '';
    }
}

/**
 * Utilitários de Formatação
 */

/**
 * @param {string} isoString
 * @returns {string}
 */
function formatarDataRelativa(isoString) {
    if (!isoString) return "";
    const data = new Date(isoString);
    const agora = new Date();
    
    // Zera as horas para comparação apenas de dias
    const d1 = new Date(data.getFullYear(), data.getMonth(), data.getDate());
    const d2 = new Date(agora.getFullYear(), agora.getMonth(), agora.getDate());
    
    const diffMs = d2.getTime() - d1.getTime();
    const diffDias = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDias <= 0) return "Hoje";
    if (diffDias === 1) return "Ontem";
    return `Há ${diffDias} dias`;
}

/**
 * @param {string} isoString
 * @returns {string}
 */
function formatarDataSimples(isoString) {
    if (!isoString) return "";
    const data = new Date(isoString);
    return data.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}

/**
 * Lógica do Calendário Semanal
 */

let currentViewDate = new Date();

/**
 * @returns {void}
 */
function initCalendar() {
    const btnPrev = document.getElementById('btn-prev-week');
    const btnNext = document.getElementById('btn-next-week');

    if (btnPrev) {
        btnPrev.addEventListener('click', () => {
            currentViewDate.setDate(currentViewDate.getDate() - 7);
            renderCalendarView();
        });
    }

    if (btnNext) {
        btnNext.addEventListener('click', () => {
            currentViewDate.setDate(currentViewDate.getDate() + 7);
            renderCalendarView();
        });
    }

    renderCalendarView();
}

/**
 * @returns {Promise<void>}
 */
async function renderCalendarView() {
    const grid = document.getElementById('mini-calendar-grid');
    const title = document.getElementById('calendar-title');
    if (!grid || !title) return;

    // Calcular o início da semana (Domingo)
    const startDate = new Date(currentViewDate);
    const day = startDate.getDay();
    startDate.setDate(startDate.getDate() - day);
    startDate.setHours(0, 0, 0, 0);

    // Calcular o fim da semana (Sábado)
    const endDate = new Date(startDate);
    endDate.setDate(endDate.getDate() + 6);
    endDate.setHours(23, 59, 59, 999);

    // Atualizar título
    const monthNames = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
    title.textContent = `Calendário (${startDate.getDate()} ${monthNames[startDate.getMonth()]} - ${endDate.getDate()} ${monthNames[endDate.getMonth()]})`;

    // Exibir loading
    grid.innerHTML = '<div class="skeleton list-item-skeleton" style="grid-column: 1 / -1;"></div>';

    try {
        // Formatar datas para a API (YYYY-MM-DDTHH:mm:ss)
        const startStr = startDate.toISOString();
        const endStr = endDate.toISOString();

        /** @type {any[]} */
        // @ts-ignore
        const eventos = await apiFetch(`/api/v1/calendario/eventos?start_date=${encodeURIComponent(startStr)}&end_date=${encodeURIComponent(endStr)}`);
        
        // Renderizar dias da semana
        let html = '';
        const dayNames = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];
        
        // Cabeçalhos
        dayNames.forEach(d => {
            html += `<div class="calendar-header-day">${d}</div>`;
        });

        // Dias
        const today = new Date();
        for (let i = 0; i < 7; i++) {
            const currentDate = new Date(startDate);
            currentDate.setDate(currentDate.getDate() + i);
            
            const isToday = currentDate.getDate() === today.getDate() && 
                            currentDate.getMonth() === today.getMonth() && 
                            currentDate.getFullYear() === today.getFullYear();
                            
            const dayClass = isToday ? 'calendar-day day-today' : 'calendar-day';
            
            // Filtrar eventos do dia
            const dayStart = new Date(currentDate);
            dayStart.setHours(0, 0, 0, 0);
            const dayEnd = new Date(dayStart);
            dayEnd.setDate(dayEnd.getDate() + 1);

            const eventosDia = (eventos || []).filter(e => {
                const eventStart = new Date(e.start);
                const eventEnd = new Date(e.end);
                return eventStart < dayEnd && eventEnd >= dayStart;
            });

            // Gerar indicadores (Chips)
            let indicatorsHtml = '<div class="event-indicators">';
            eventosDia.forEach(e => {
                const titleParts = [];
                if (e.owner_trigram) titleParts.push(`[${e.owner_trigram}]`);
                titleParts.push(e.title || 'Evento');
                
                const chipText = titleParts.join(' ');
                const bgColor = e.backgroundColor || 'var(--primary-color)';

                if (e.source === 'vencimento') {
                    // "Venc. 5902 (2 itens)" vira "Venc. 5902: ELT CRI, VADR CRI".
                    const [prefixo, matricula] = e.title.split(' ');
                    const oficina = Oficinas.mostrarEtiquetas('VENCIMENTOS') ? `${e.oficina} · ` : '';
                    const texto = oficina + (e.notes ? `${prefixo} ${matricula}: ${e.notes}` : e.title);
                    indicatorsHtml += `
                        <a class="calendar-event-chip chip-vencimento" style="border-left-color: ${bgColor};"
                           href="/vencimentos?aeronave=${encodeURIComponent(matricula)}"
                           title="${escapeHtml(texto)}">${escapeHtml(texto)}</a>`;
                    return;
                }
                
                indicatorsHtml += `
                    <div class="calendar-event-chip" 
                         style="border-left-color: ${bgColor}; margin-bottom: 2px; width: 100%;" 
                         title="${escapeHtml(chipText)}">
                        ${escapeHtml(chipText)}
                    </div>`;
            });
            indicatorsHtml += '</div>';

            html += `
                <div class="${dayClass}">
                    <span class="day-num">${currentDate.getDate()}</span>
                    ${indicatorsHtml}
                </div>
            `;
        }
        
        grid.innerHTML = html;

    } catch (error) {
        console.error("Erro ao carregar calendário:", error);
        grid.innerHTML = '<div class="loading-placeholder" style="grid-column: 1 / -1;">Erro ao carregar calendário.</div>';
    }
}
