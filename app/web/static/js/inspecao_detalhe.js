/**
 * Scripts para Detalhes e Execução de Tarefas de Inspeção
 */

let inspecaoAtual = null;

/** Militares que podem constar como executores de uma tarefa. */
let militares = [];

document.addEventListener("DOMContentLoaded", () => {
    const metaTag = document.querySelector('meta[name="inspecao-id"]');
    window.INSPECAO_ID = metaTag ? metaTag.content : null;

    if (!window.INSPECAO_ID) {
        window.location.href = '/inspecoes';
        return;
    }
    carregarDetalhesInspecao();
    carregarMilitares();

    document.getElementById('tarefaStatusInput')?.addEventListener('change', mostrarExecutor);
    document.getElementById('btn-close-modal-tarefa')?.addEventListener('click', closeModalTarefa);
    document.getElementById('btn-cancel-modal-tarefa')?.addEventListener('click', closeModalTarefa);
    document.getElementById('formExecutarTarefa')?.addEventListener('submit', salvarTarefa);

    document.getElementById('btn-open-modal-add-tarefa')?.addEventListener('click', openModalAddTarefa);
    document.getElementById('btn-close-modal-add-tarefa')?.addEventListener('click', closeModalAddTarefa);
    document.getElementById('btn-cancel-modal-add-tarefa')?.addEventListener('click', closeModalAddTarefa);
    document.getElementById('formAddTarefa')?.addEventListener('submit', salvarAddTarefa);
});

/** Sem a lista, a tarefa ainda pode ser lançada em nome do usuário da sessão. */
async function carregarMilitares() {
    try {
        const usuarios = await apiFetch('/auth/usuarios');
        militares = usuarios.filter(u => ['MANTENEDOR', 'ENCARREGADO', 'INSPETOR'].includes(u.funcao));
    } catch(e) {
        militares = [];
    }
}

async function carregarDetalhesInspecao() {
    try {
        inspecaoAtual = await apiFetch(`/inspecoes/${window.INSPECAO_ID}`);
        renderizarCabecalho();
        renderizarTarefas();
    } catch(e) {
        if (e.status === 404) {
            mostrarRegistroNaoEncontrado("Inspeção não encontrada.", "/inspecoes", "Voltar às inspeções");
            return;
        }
        showToast("Erro ao carregar detalhes da inspeção.", "error");
        document.getElementById('inspecao-header').innerHTML = '<p style="color: var(--status-danger);">Erro ao carregar. Volte e tente novamente.</p>';
    }
}


function renderizarLinhasDatas(inspecao) {
    const fmtData = (iso) => iso ? new Date(iso).toLocaleDateString('pt-BR') : '—';

    const dataInicio = inspecao.data_inicio ? fmtData(inspecao.data_inicio) : null;
    const dpe = inspecao.data_fim_prevista;

    let dpeLine = '';
    if (dpe) {
        const diffDias = diasAteDpe(dpe);

        let dpeColor = 'var(--text-secondary)';
        let dpeLabel = `DPE: ${fmtData(dpe)}`;
        if (inspecao.status !== 'CONCLUIDA' && inspecao.status !== 'CANCELADA') {
            if (diffDias < 0) {
                dpeColor = 'var(--status-danger)';
                dpeLabel += ` <span style="font-size:0.8rem; font-weight:600;">(VENCIDA há ${Math.abs(diffDias)}d)</span>`;
            } else if (diffDias <= 7) {
                dpeColor = 'var(--status-warning, #f39c12)';
                dpeLabel += ` <span style="font-size:0.8rem; font-weight:600;">(${diffDias === 0 ? 'hoje' : `${diffDias}d restantes`})</span>`;
            }
        }
        dpeLine = `<span style="color:${dpeColor};">${dpeLabel}</span>`;
    }

    const partes = [];
    if (dataInicio) partes.push(`<span>Início: <strong>${dataInicio}</strong></span>`);
    if (dpeLine)    partes.push(dpeLine);

    // Quem encerrou e quando (LC-64)
    const encerramento = {
        'CONCLUIDA': ['Concluída', inspecao.concluido_por, inspecao.data_conclusao],
        'CANCELADA': ['Cancelada', inspecao.cancelado_por, inspecao.data_cancelamento],
    }[inspecao.status];
    if (encerramento && encerramento[1]) {
        const [rotulo, autor, data] = encerramento;
        partes.push(`<span>${rotulo} em <strong>${new Date(data).toLocaleString('pt-BR')}</strong> por ${siglaMilitar(autor)}</span>`);
    }

    if (partes.length === 0) return '';
    return `<p style="margin: 0.25rem 0 0 0; font-size: 0.9rem; display: flex; gap: 1.5rem; flex-wrap: wrap;">${partes.join('')}</p>`;
}

const inspecaoAberta = () => ['ABERTA', 'EM_ANDAMENTO'].includes(inspecaoAtual.status);

/** Partes em que a pessoa atua. */
const minhasPartes = () => inspecaoAtual.partes.filter(p => Oficinas.podeAlterar(p.oficina));

/** O cartão muda com a inspeção aberta, a oficina dele sem finalizar e por quem atua nela. */
function podeExecutar(tarefa) {
    return inspecaoAberta() && minhasPartes().some(p => p.oficina === tarefa.oficina && !p.finalizada_em);
}

/** Oficinas ativas que ainda não participam, para quem pode trazê-las. */
function oficinasParaIncluir() {
    const participam = inspecaoAtual.partes.map(p => p.oficina);
    return Oficinas.ativas().map(o => o.sigla)
        .filter(s => !participam.includes(s) && (minhasPartes().length > 0 || Oficinas.podeAlterar(s)));
}

/** Uma linha por oficina: o que falta ou quem finalizou e quando. */
function renderizarPartes() {
    if (!Oficinas.varias()) return '';
    const linhas = inspecaoAtual.partes.map(p => {
        const progresso = p.total_tarefas === null ? '' : ` ${p.tarefas_concluidas}/${p.total_tarefas} tarefas`;
        const situacao = p.finalizada_em
            ? ` finalizada em ${new Date(p.finalizada_em).toLocaleString('pt-BR')} por ${siglaMilitar(p.finalizada_por)}`
            : (inspecaoAberta() ? ' ainda não finalizou' : '');
        return `<span class="parte-oficina">${Oficinas.etiquetas([p.oficina])}${progresso}${progresso && situacao ? ' ·' : ''}${situacao}</span>`;
    });
    return `<div class="partes-oficinas">${linhas.join('')}</div>`;
}

function renderizarCabecalho() {
    const header = document.getElementById('inspecao-header');
    if (!inspecaoAtual) return;

    const pacotes = inspecaoAtual.tipos_aplicados.map(t => escapeHtml(`${t.codigo} (${t.nome})`)).join(' + ');
    const statusColor = getStatusColor(inspecaoAtual.status);
    
    // Calcula progresso
    const total = inspecaoAtual.tarefas.length;
    const concluidas = inspecaoAtual.tarefas.filter(t => t.status !== 'PENDENTE').length;
    const pct = total === 0 ? 0 : Math.round((concluidas / total) * 100);
    const canControlInspecao = window.hasPermission('ENCARREGADO') || window.hasPermission('INSPETOR');

    const containerBtnAdd = document.getElementById('container-btn-add-tarefa');
    if (containerBtnAdd) {
        // Quem atua em uma das oficinas da inspeção pode adicionar
        containerBtnAdd.style.display = inspecaoAberta() && minhasPartes().length ? 'block' : 'none';
    }

    // Um documento por oficina que a pessoa vê. O nome dela só entra se houver mais de uma.
    const comDocumento = inspecaoAtual.partes.filter(p => p.total_tarefas !== null);
    const sufixo = (p) => comDocumento.length > 1 ? ` ${escapeHtml(p.oficina)}` : '';

    let botoesAcao = `
        <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
            ${comDocumento.filter(p => p.tem_checklist).map(p => `
            <button data-documento="checklist" data-oficina="${escapeHtml(p.oficina)}" class="btn btn-outline" style="white-space: nowrap; display: flex; align-items: center; gap: 0.4rem;">
                <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>
                Imprimir (Checklist)${sufixo(p)}
            </button>`).join('')}
            ${comDocumento.map(p => `
            <button data-documento="pdf" data-oficina="${escapeHtml(p.oficina)}" class="btn btn-outline" style="white-space: nowrap; display: flex; align-items: center; gap: 0.4rem;">
                <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z"></path></svg>
                Imprimir (PDF)${sufixo(p)}
            </button>`).join('')}
    `;

    if (canControlInspecao && inspecaoAberta()) {
        // Cancelar vale para todas: só quem atua em cada uma delas.
        if (minhasPartes().length === inspecaoAtual.partes.length) {
            botoesAcao += `
            <button id="btn-cancelar-inspecao" class="btn btn-outline" style="color: var(--status-danger); border-color: var(--status-danger);">
                Cancelar Inspeção
            </button>`;
        }
        botoesAcao += oficinasParaIncluir().map(s => `
            <button data-incluir="${escapeHtml(s)}" class="btn btn-outline">Incluir oficina ${escapeHtml(s)}</button>`).join('');
        botoesAcao += minhasPartes().filter(p => !p.finalizada_em).map(p => {
            const pendente = inspecaoAtual.tarefas.some(t => t.oficina === p.oficina && t.obrigatoria && t.status === 'PENDENTE');
            return `
            <button data-finalizar="${escapeHtml(p.oficina)}" class="btn btn-inspecao" ${pendente ? 'disabled style="opacity:0.5;" title="Conclua todas as tarefas obrigatórias"' : ''} >
                <svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24" style="vertical-align: middle; margin-right: 5px;"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" /></svg>
                Finalizar ${Oficinas.varias() ? escapeHtml(p.oficina) : 'Inspeção'}
            </button>`;
        }).join('');
    }
    botoesAcao += `</div>`;

    header.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 1rem;">
            <div>
                <div style="display: flex; align-items: center; gap: 1rem; margin-bottom: 0.5rem;">
                    <h2 style="margin: 0; font-size: 1.75rem;">A-29 ${escapeHtml(inspecaoAtual.aeronave?.matricula || '---')}</h2>
                    <span style="font-size: 0.9rem; font-weight: 600; padding: 0.25rem 0.75rem; border-radius: 12px; background: ${statusColor}20; color: ${statusColor}; border: 1px solid ${statusColor};">
                        ${inspecaoAtual.status.replace('_', ' ')}
                    </span>
                </div>
                <p style="margin: 0; color: var(--text-secondary); font-size: 1rem;">
                    <strong>Pacote(s):</strong> ${pacotes}
                </p>
                <p style="margin: 0.25rem 0 0 0; color: var(--text-secondary); font-size: 0.9rem;">
                    Aberto em ${new Date(inspecaoAtual.data_abertura).toLocaleString('pt-BR')} por ${escapeHtml(`${inspecaoAtual.aberto_por?.posto || ''} ${inspecaoAtual.aberto_por?.nome || 'Sistema'}`)}${inspecaoAtual.aberto_por_trigrama ? ` <span style="font-family: monospace; font-size: 0.8rem; font-weight: 700; background: var(--bg-tertiary, rgba(0,0,0,0.08)); padding: 0.1rem 0.4rem; border-radius: 4px; letter-spacing: 0.05rem;">${escapeHtml(inspecaoAtual.aberto_por_trigrama)}</span>` : ''}
                </p>
                ${renderizarLinhasDatas(inspecaoAtual)}
                ${renderizarPartes()}
                ${inspecaoAtual.observacoes ? `<p style="margin: 0.5rem 0 0 0; font-size: 0.9rem; background: rgba(0,0,0,0.05); padding: 0.5rem; border-radius: var(--radius-sm); border-left: 3px solid var(--primary-color);">Obs: ${escapeHtml(inspecaoAtual.observacoes)}</p>` : ''}
            </div>
            
            <div style="min-width: 200px;">
                ${botoesAcao}
            </div>
        </div>

        <div style="margin-top: 1rem;" ${Oficinas.varias() && total === 0 ? 'hidden' : ''}>
            <div style="display: flex; justify-content: space-between; font-size: 0.9rem; margin-bottom: 0.25rem; font-weight: 500;">
                <span>Progresso (${concluidas}/${total} tarefas concluídas)</span>
                <span>${pct}%</span>
            </div>
            <div style="width: 100%; height: 8px; background: var(--border-color); border-radius: 4px; overflow: hidden;">
                <div style="width: ${pct}%; height: 100%; background: ${pct === 100 ? 'var(--status-ok)' : 'var(--primary-color)'}; transition: width 0.3s ease;"></div>
            </div>
        </div>
    `;

    header.querySelectorAll('[data-documento]').forEach(b => b.addEventListener('click', () => baixarDocumento(b.dataset)));
    header.querySelectorAll('[data-incluir]').forEach(b => b.addEventListener('click', () => incluirOficina(b.dataset.incluir)));
    header.querySelectorAll('[data-finalizar]').forEach(b => b.addEventListener('click', () => finalizarInspecao(b.dataset.finalizar)));
    document.getElementById('btn-cancelar-inspecao')?.addEventListener('click', cancelarInspecao);
}

/** A oficina vai no endereço: aberto direto, o documento não passa por `apiFetch`. */
function baixarDocumento({ documento, oficina }) {
    showToast(`Gerando PDF ${documento === 'pdf' ? 'da Ordem' : 'do Checklist'} de Inspeção...`, "info");
    window.location.href = `/inspecoes/${window.INSPECAO_ID}/${documento}?oficina=${encodeURIComponent(oficina)}`;
}

/** O código do manual citado na tarefa (`32-41-00`); sem código, o título. */
function buscaNosManuais(tarefa) {
    const textos = [tarefa.codigo_tarefa, tarefa.manual, tarefa.titulo, tarefa.descricao];
    return textos.join(" ").match(/\b\d{2}-\d{2}-\d{2}\b/)?.[0] || tarefa.titulo;
}

function renderizarTarefas() {
    const tbody = document.getElementById('tabela-tarefas-body');
    if (!inspecaoAtual || !inspecaoAtual.tarefas || inspecaoAtual.tarefas.length === 0) {
        const vazio = Oficinas.varias() ? 'Sem cartões abertos.' : 'Nenhuma tarefa nesta inspeção.';
        const dica = minhasPartes().length ? ' Use "Adicionar Tarefa" para incluir.' : '';
        tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding: 2rem; color: var(--text-secondary);">${vazio}${dica}</td></tr>`;
        return;
    }

    tbody.innerHTML = '';
    const mostrarOficina = Oficinas.mostrarEtiquetas('INSPECOES');

    // Já vêm na ordem das oficinas e, dentro de cada uma, na ordem dos cartões
    inspecaoAtual.tarefas.forEach(t => {
        const isClosed = !podeExecutar(t);
        const stColor = getTarefaStatusColor(t.status);
        
        let rastreabilidade = '<div style="color: var(--text-secondary); text-align: center;">—</div>';
        if (t.data_execucao && t.executado_por) {
            const date = new Date(t.data_execucao);
            const dia = String(date.getDate()).padStart(2, '0');
            const mes = String(date.getMonth() + 1).padStart(2, '0');
            const ano = String(date.getFullYear()).slice(-2);
            const hora = String(date.getHours()).padStart(2, '0');
            const min = String(date.getMinutes()).padStart(2, '0');
            
            rastreabilidade = `<div style="font-size: 0.8rem; text-align: center;">
                <div style="color: var(--text-secondary);">${dia}/${mes}/${ano} ${hora}:${min}</div>
                <div style="font-weight: 700; color: var(--primary-color);">${siglaMilitar(t.executado_por)}</div>
                ${t.lancado_por && t.lancado_por_id !== t.executado_por_id ? `<div style="color: var(--text-secondary);">lançado por ${siglaMilitar(t.lancado_por)}</div>` : ''}
            </div>`;
        }
        
        const tr = document.createElement('tr');
        tr.style.borderBottom = '1px solid var(--border-color)';
        
        if (mostrarOficina) Oficinas.faixa(tr, [t.oficina]);

        // Background leve se já estiver concluída
        if (t.status !== 'PENDENTE') {
            tr.style.background = 'rgba(46, 204, 113, 0.03)';
        }

        tr.innerHTML = `
            <td style="padding: 0.75rem; text-align: center; font-weight: 600; color: var(--text-secondary);">${t.ordem}</td>
            <td style="padding: 0.75rem; color: var(--text-secondary);">${escapeHtml(t.codigo_tarefa || t.manual || t.sistema || '—')}</td>
            <td style="padding: 0.75rem;">
                <div style="font-weight: 500;">
                    ${!t.tarefa_catalogo_id ? `<span style="font-size: 0.65rem; background: var(--primary-color); color: white; padding: 2px 6px; border-radius: 4px; margin-right: 5px; font-weight: bold; vertical-align: middle;" title="Tarefa Adicionada Manualmente">EXTRA</span>` : ''}
                    ${mostrarOficina ? Oficinas.etiquetas([t.oficina]) : ''}
                    ${escapeHtml(t.titulo)}
                    <a href="/manuais/busca?q=${encodeURIComponent(buscaNosManuais(t))}" target="_blank" rel="noopener"
                       title="Buscar este item nos manuais" aria-label="Buscar no manual"
                       style="margin-left: 0.35rem; color: var(--text-secondary); vertical-align: middle;">
                        <svg width="14" height="14" fill="none" stroke="currentColor" viewBox="0 0 24 24" style="display:inline; vertical-align: -2px;">
                            <circle cx="11" cy="11" r="7" stroke-width="2"></circle>
                            <line x1="21" y1="21" x2="16.65" y2="16.65" stroke-width="2" stroke-linecap="round"></line>
                        </svg>
                    </a>
                </div>
                <div style="font-size: 0.8rem; color: var(--text-secondary);">${escapeHtml(t.descricao || '')}</div>
                ${t.observacao_execucao ? `<div style="font-size: 0.8rem; color: var(--text-color); margin-top: 4px; border-left: 2px solid ${stColor}; padding-left: 5px;"><i>Obs: ${escapeHtml(t.observacao_execucao)}</i></div>` : ''}
            </td>
            <td style="padding: 0.75rem; text-align: center;">
                <span style="display: inline-block; padding: 0.2rem 0.5rem; border-radius: 12px; font-size: 0.8rem; font-weight: 600; background: ${stColor}20; color: ${stColor}; border: 1px solid ${stColor};">
                    ${t.status}
                </span>
            </td>
            <td style="padding: 0.75rem;">
                ${rastreabilidade}
            </td>
            <td style="padding: 0.75rem; text-align: right;">
                <button type="button" class="btn-icon btn-executar" title="${isClosed ? 'Visualizar' : 'Atualizar Status'}" style="color: var(--primary-color);">
                    ${isClosed || t.status !== 'PENDENTE' ? 
                        '<svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" /></svg>' : 
                        '<svg width="18" height="18" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" /></svg>'}
                </button>
            </td>
        `;
        
        tr.querySelector('.btn-executar').addEventListener('click', () => openModalTarefa(t.id));
        tbody.appendChild(tr);
    });
}

function getTarefaStatusColor(status) {
    const map = {
        'PENDENTE': '#f39c12',
        'CONCLUIDA': '#2ecc71',
        'N/A': '#95a5a6'
    };
    return map[status] || 'var(--text-secondary)';
}

function openModalTarefa(tarefaId) {
    const t = inspecaoAtual.tarefas.find(x => x.id === tarefaId);
    if (!t) return;

    document.getElementById('tarefaIdInput').value = t.id;
    document.getElementById('tarefaTituloDisplay').innerText = t.titulo;
    document.getElementById('tarefaDescDisplay').innerText = t.descricao || t.codigo_tarefa || t.manual || t.sistema || '';
    
    const statusSelect = document.getElementById('tarefaStatusInput');
    statusSelect.value = t.status === 'PENDENTE' ? 'CONCLUIDA' : t.status; // Default para concluída
    document.getElementById('tarefaObsInput').value = t.observacao_execucao || '';
    preencherExecutor(t);
    mostrarExecutor();

    // Inspeção encerrada, oficina que já finalizou ou só consulta: os campos ficam travados
    const isClosed = !podeExecutar(t);
    statusSelect.disabled = isClosed;
    document.getElementById('tarefaExecutorInput').disabled = isClosed;
    document.getElementById('tarefaObsInput').disabled = isClosed;
    document.getElementById('btnSalvarTarefa').style.display = isClosed ? 'none' : 'block';

    document.getElementById('modal-executar-tarefa').style.display = 'flex';
}

/**
 * Já vem com quem executou ou, na tarefa pendente, com o usuário da sessão (LC-64).
 * Os dois entram na lista mesmo fora do filtro: executor que saiu do efetivo,
 * Administrador. Fora eles, só quem atua na oficina do cartão.
 */
function preencherExecutor(tarefa) {
    const eu = JSON.parse(localStorage.getItem('saa29_user') || '{}');
    const escolhido = tarefa.executado_por || eu;
    const lista = militares.filter(m => m.oficinas.includes(tarefa.oficina));
    [escolhido, eu].forEach(u => {
        if (u.id && !lista.some(m => m.id === u.id)) lista.unshift(u);
    });

    const select = document.getElementById('tarefaExecutorInput');
    select.replaceChildren(...lista.map(u => new Option(
        [u.posto, u.nome].filter(Boolean).join(' ') + (u.trigrama ? ` - ${u.trigrama}` : ''), u.id
    )));
    if (escolhido.id) select.value = escolhido.id;
}

/** Tarefa pendente não tem executor. */
function mostrarExecutor() {
    document.getElementById('tarefaExecutorGrupo').hidden =
        document.getElementById('tarefaStatusInput').value === 'PENDENTE';
}

function closeModalTarefa() {
    document.getElementById('modal-executar-tarefa').style.display = 'none';
    document.getElementById('formExecutarTarefa').reset();
}

async function salvarTarefa(e) {
    e.preventDefault();
    const btn = document.getElementById('btnSalvarTarefa');
    btn.disabled = true;

    const tarefaId = document.getElementById('tarefaIdInput').value;
    const status = document.getElementById('tarefaStatusInput').value;
    const observacao_execucao = document.getElementById('tarefaObsInput').value.trim() || null;
    const executado_por_id = document.getElementById('tarefaExecutorInput').value || null;

    try {
        await apiFetch(`/inspecoes/tarefas/${tarefaId}`, {
            method: 'PUT',
            body: { status, observacao_execucao, executado_por_id }
        });
        showToast("Tarefa atualizada!", "success");
        closeModalTarefa();
        carregarDetalhesInspecao();
    } catch(err) {
        showToast(err.message || "Erro ao atualizar tarefa.", "error");
    } finally {
        btn.disabled = false;
    }
}

/** A situação da aeronave depois da inspeção segue a RN-15 (LC-67). */
const AVISO_SITUACAO = "A aeronave ficará Disponível, ou Indisponível se houver pane aberta. "
    + "Se houver outra inspeção aberta, continua em Inspeção. Se estava Estocada, volta a Estocada.";

const outrasPendentes = (oficina, partes = inspecaoAtual.partes) =>
    partes.filter(p => p.oficina !== oficina && !p.finalizada_em).map(p => Oficinas.nome(p.oficina)).join(' e ');

/** O que a pessoa precisa saber antes de finalizar a parte da oficina. */
function perguntaDeFinalizar(oficina) {
    const cartoes = inspecaoAtual.tarefas.filter(t => t.oficina === oficina);
    const abertos = cartoes.filter(t => t.status === 'PENDENTE').length;
    const faltam = outrasPendentes(oficina);
    const varias = Oficinas.varias();
    return [
        cartoes.length ? '' : (varias ? `A ${Oficinas.nome(oficina)} não tem nenhuma tarefa nesta inspeção.` : 'Esta inspeção não tem nenhuma tarefa.'),
        abertos ? `Ainda em aberto, sem ser obrigatória: ${abertos} tarefa(s).` : '',
        `Finalizar ${varias ? `a parte da ${Oficinas.nome(oficina)}` : 'esta inspeção'}? As tarefas não poderão mais ser alteradas.`,
        faltam ? `Falta finalizar: ${faltam}. Até lá, a aeronave continua em Inspeção.`
            : (varias && inspecaoAtual.partes.length > 1 ? 'É a última oficina: a inspeção será encerrada. ' : '') + AVISO_SITUACAO,
    ].filter(Boolean).join('\n\n');
}

async function finalizarInspecao(oficina) {
    if (!confirm(perguntaDeFinalizar(oficina))) return;

    try {
        const resp = await apiFetch(`/inspecoes/${inspecaoAtual.id}/finalizar`, { method: 'POST', body: { oficina } });
        showToast(resp.status === 'CONCLUIDA'
            ? `Inspeção concluída. Aeronave: ${resp.aeronave.status}.`
            : `${Oficinas.nome(oficina)} finalizada. Falta: ${outrasPendentes(oficina, resp.partes)}.`, "success");
        carregarDetalhesInspecao();
    } catch(err) {
        showToast(err.message || "Erro ao finalizar inspeção.", "error");
    }
}

async function incluirOficina(oficina) {
    if (!confirm(`Incluir a ${Oficinas.nome(oficina)} nesta inspeção? Entram as tarefas dela para os mesmos tipos, e a inspeção só se encerra quando ela também finalizar.`)) return;

    try {
        await apiFetch(`/inspecoes/${inspecaoAtual.id}/oficinas`, { method: 'POST', body: { oficina } });
        showToast(`${Oficinas.nome(oficina)} incluída na inspeção.`, "success");
        carregarDetalhesInspecao();
    } catch(err) {
        showToast(err.message || "Erro ao incluir a oficina.", "error");
    }
}

async function cancelarInspecao() {
    const todas = inspecaoAtual.partes.length > 1 ? " para todas as oficinas" : "";
    if(!confirm(`Cancelar esta inspeção${todas}? O cancelamento não pode ser desfeito.\n\n${AVISO_SITUACAO}`)) return;

    try {
        const resp = await apiFetch(`/inspecoes/${inspecaoAtual.id}/cancelar`, { method: 'POST' });
        showToast(`Inspeção cancelada. Aeronave: ${resp.aeronave.status}.`, "info");
        carregarDetalhesInspecao();
    } catch(err) {
        showToast(err.message || "Erro ao cancelar inspeção.", "error");
    }
}

function openModalAddTarefa() {
    const siglas = minhasPartes().map(p => p.oficina);
    const select = document.getElementById('addTarefaOficinaInput');
    Oficinas.preencherSelect(select, siglas, siglas.length > 1 ? 'Escolha a oficina' : undefined);
    select.closest('.form-group').hidden = siglas.length < 2;
    document.getElementById('modal-add-tarefa').style.display = 'flex';
    document.getElementById('addTarefaTituloInput').focus();
}

function closeModalAddTarefa() {
    document.getElementById('modal-add-tarefa').style.display = 'none';
    document.getElementById('formAddTarefa').reset();
}

async function salvarAddTarefa(e) {
    e.preventDefault();
    const btn = document.getElementById('btnSalvarAddTarefa');
    btn.disabled = true;

    const titulo = document.getElementById('addTarefaTituloInput').value.trim();
    const manual = document.getElementById('addTarefaManualInput').value.trim() || null;
    const codigo_tarefa = document.getElementById('addTarefaCodigoInput').value.trim() || null;
    const descricao = document.getElementById('addTarefaDescInput').value.trim() || null;
    const obrigatoria = document.getElementById('addTarefaObrigatoriaInput').checked;

    const oficina = document.getElementById('addTarefaOficinaInput').value;
    const parte = inspecaoAtual.partes.find(p => p.oficina === oficina);
    if (parte?.finalizada_em && !confirm(`A ${Oficinas.nome(oficina)} já finalizou. A tarefa extra desfaz a finalização dela. Continuar?`)) {
        btn.disabled = false;
        return;
    }

    try {
        await apiFetch(`/inspecoes/${inspecaoAtual.id}/tarefas`, {
            method: 'POST',
            body: {
                titulo,
                oficina,
                descricao,
                manual,
                codigo_tarefa,
                obrigatoria
            }
        });
        showToast("Tarefa extra adicionada!", "success");
        closeModalAddTarefa();
        carregarDetalhesInspecao();
    } catch(err) {
        showToast(err.message || "Erro ao adicionar tarefa.", "error");
    } finally {
        btn.disabled = false;
    }
}
