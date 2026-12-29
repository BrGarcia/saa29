// app/web/static/js/mobile/panes_mobile.js
// Módulo Panes do SAA29 Mobile: aba do hub, relato rápido (Nova Pane) e
// detalhe da pane (foto, assumir, comentar, concluir).

// ============================================================================
// Aba "Panes" do hub da aeronave (RF-M20)
// ============================================================================

window.carregarAbaPanes = async function carregarAbaPanes(aeronaveId, container) {
    container.innerHTML = '<div class="mobile-loading">Buscando panes da aeronave...</div>';

    try {
        const panes = await apiFetch(`/panes/?aeronave_id=${aeronaveId}&status=ABERTA`);
        renderizarListaPanes(Array.isArray(panes) ? panes : [], aeronaveId, container);
    } catch (err) {
        console.error('Erro ao carregar panes da aeronave:', err);
        container.innerHTML = '<div class="mobile-loading" style="color: var(--mobile-danger);">Erro ao carregar panes.</div>';
    }
};

function renderizarListaPanes(panes, aeronaveId, container) {
    container.innerHTML = '';

    const lista = document.createElement('div');
    lista.className = 'mobile-task-list';

    if (panes.length === 0) {
        lista.innerHTML = `
            <div class="mobile-card" style="text-align:center;">
                <p style="margin:0; color: var(--mobile-success-bright); font-weight:700;">Tudo em dia!</p>
                <p style="margin:0.35rem 0 0; color: var(--mobile-text-muted); font-size:0.85rem;">Nenhuma pane aberta para esta aeronave no momento.</p>
            </div>
        `;
    } else {
        panes.forEach((pane) => lista.appendChild(montarCardPane(pane)));
    }

    container.appendChild(lista);

    const fab = document.createElement('a');
    fab.href = `/m/pane/nova?aeronave_id=${aeronaveId}`;
    fab.className = 'mobile-fab';
    fab.innerHTML = `
        <svg width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.4" viewBox="0 0 24 24"><path stroke-linecap="round" d="M12 4v16m8-8H4"></path></svg>
        Nova Pane
    `;
    container.appendChild(fab);
}

function montarCardPane(pane) {
    const card = document.createElement('a');
    card.href = `/m/pane/${pane.id}`;
    card.className = 'mobile-task-card';

    const trigrama = pane.criador && pane.criador.trigrama ? pane.criador.trigrama : 'MANT';
    const codigo = pane.codigo || '';
    const dataAbertura = pane.data_abertura ? new Date(pane.data_abertura).toLocaleDateString() : '';
    const sistemaTexto = pane.sistema_ata ? pane.sistema_ata.codigo : 'Sem sistema ATA';

    card.innerHTML = `
        <div class="mobile-task-card-top">
            <span class="mobile-pill">${escapeHtml(codigo)} · ABERTA</span>
            <span class="mobile-task-card-meta">${escapeHtml(dataAbertura)}</span>
        </div>
        <p class="mobile-task-card-title">${Oficinas.mostrarNoRegistro('PANES', pane.oficinas) ? Oficinas.etiquetas(pane.oficinas) : ''} ${escapeHtml(pane.descricao || 'Pane de Linha de Voo')}</p>
        <p class="mobile-task-card-meta">${escapeHtml(sistemaTexto)} · relator ${escapeHtml(trigrama)}</p>
    `;
    return card;
}

// ============================================================================
// Nova Pane — relato rápido (RF-M21) — /m/pane/nova?aeronave_id=
// ============================================================================

document.addEventListener('DOMContentLoaded', () => {
    const formNovaPane = document.getElementById('form-pane-nova');
    if (formNovaPane) inicializarFormNovaPane(formNovaPane);

    const contextoPaneDetalhe = document.getElementById('context-pane-detalhe');
    if (contextoPaneDetalhe) inicializarPaneDetalhe(contextoPaneDetalhe.getAttribute('data-pane-id'));
});

function abreviarMatriculaPane(matricula) {
    if (!matricula) return '----';
    const digitos = matricula.replace(/\D/g, '');
    return digitos.length >= 4 ? digitos.slice(-4) : matricula;
}

/**
 * Liga "Tirar foto" e "Anexar imagem" (mobile/_foto.html). O campo é esvaziado a cada escolha,
 * para a mesma foto poder ser escolhida de novo.
 * @param {(foto: File) => void} aoEscolher
 */
function prepararFoto(aoEscolher) {
    document.querySelectorAll('#foto-origem [data-abre]').forEach((botao) => {
        const campo = document.getElementById(botao.dataset.abre);
        botao.addEventListener('click', () => campo.click());
        campo.addEventListener('change', () => {
            const foto = campo.files[0];
            campo.value = '';
            if (foto) aoEscolher(foto);
        });
    });
}

async function inicializarFormNovaPane(form) {
    const aeronaveId = form.getAttribute('data-aeronave-id');
    const selectSistema = document.getElementById('pane-nova-sistema');
    const btnSubmit = document.getElementById('btn-pane-nova-submit');
    const labelAeronave = document.getElementById('pane-nova-aeronave-label');

    // Antes das consultas abaixo: com rede lenta, a foto pode ser escolhida enquanto elas correm.
    let fotoSelecionada = null;
    const quadroPrevia = document.getElementById('pane-nova-previa-foto');

    // Lida como `data:`, que a CSP autoriza; `blob:` seria bloqueado (LC-09).
    function escolherFoto(foto) {
        fotoSelecionada = foto;
        document.getElementById('pane-nova-previa').hidden = !foto;
        quadroPrevia.replaceChildren();
        if (!foto) return;
        const leitor = new FileReader();
        leitor.addEventListener('load', () => {
            if (foto !== fotoSelecionada) return; // outra foto foi escolhida durante a leitura
            const previa = document.createElement('img');
            previa.alt = 'Prévia da foto anexada';
            // O HEIC não abre em todo navegador. A foto segue escolhida, e o servidor a converte.
            previa.addEventListener('error', () => { quadroPrevia.textContent = 'Foto'; });
            previa.src = String(leitor.result);
            quadroPrevia.replaceChildren(previa);
        });
        leitor.readAsDataURL(foto);
    }

    prepararFoto(escolherFoto);
    document.getElementById('btn-pane-nova-retirar-foto').addEventListener('click', () => escolherFoto(null));

    if (labelAeronave) {
        try {
            const aeronave = await apiFetch(`/aeronaves/${aeronaveId}`);
            labelAeronave.textContent = abreviarMatriculaPane(aeronave.matricula);
        } catch (e) {
            console.warn('Falha ao carregar aeronave da pane:', e);
        }
    }

    // Só pergunta a oficina a quem atua em mais de uma.
    const selectOficina = document.getElementById('pane-nova-oficina');
    await Oficinas.garantir();
    Oficinas.preencherSelect(selectOficina, Oficinas.atua(), Oficinas.atua().length > 1 ? 'Escolha a oficina' : undefined);
    // Escondido, não pode ser obrigatório: o navegador barraria o envio sem dizer nada.
    selectOficina.required = Oficinas.atua().length > 1;
    document.getElementById('pane-nova-oficina-campo').hidden = !selectOficina.required;

    try {
        const sistemas = await apiFetch('/panes/sistemas');
        if (Array.isArray(sistemas) && selectSistema) {
            sistemas.forEach((sistema) => {
                const opt = document.createElement('option');
                opt.value = sistema.id;
                opt.textContent = `${sistema.codigo} · ${sistema.descricao}`;
                selectSistema.appendChild(opt);
            });
        }
    } catch (e) {
        console.warn('Falha ao carregar sistemas ATA:', e);
    }

    form.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        if (btnSubmit) {
            btnSubmit.disabled = true;
            btnSubmit.textContent = 'Registrando...';
        }

        try {
            const descricao = document.getElementById('pane-nova-descricao').value.trim();
            const payload = {
                aeronave_id: aeronaveId,
                sistema_ata_id: selectSistema && selectSistema.value ? selectSistema.value : null,
                descricao: descricao || undefined,
                oficina: selectOficina.value || null,
            };

            const pane = await apiFetch('/panes/', { method: 'POST', body: payload });

            if (fotoSelecionada) {
                const formData = new FormData();
                formData.append('arquivo', fotoSelecionada);
                try {
                    await apiFetch(`/panes/${pane.id}/anexos`, { method: 'POST', body: formData });
                } catch (e) {
                    console.warn('Pane criada, mas o anexo falhou:', e);
                    showToast('Pane registrada, mas o anexo da foto falhou. Anexe novamente no detalhe.', 'warning');
                }
            }

            showToast('Pane registrada com sucesso!', 'success');
            window.location.href = `/m/pane/${pane.id}`;
        } catch (err) {
            console.error('Erro ao registrar pane:', err);
            if (btnSubmit) {
                btnSubmit.disabled = false;
                btnSubmit.textContent = 'Registrar Pane';
            }
        }
    });
}

// ============================================================================
// Detalhe da pane (RF-M22, RF-M23) — /m/pane/{pane_id}
// ============================================================================

let paneIdAtual = null;
let usuarioIdAtual = null;

async function inicializarPaneDetalhe(paneId) {
    paneIdAtual = paneId;
    const contextoGlobal = document.getElementById('mobile-global-context');
    usuarioIdAtual = contextoGlobal ? contextoGlobal.getAttribute('data-user-id') : null;

    await carregarPaneDetalhe();

    prepararFoto(handleAnexarFotoPane);

    const btnAssumir = document.getElementById('btn-pane-assumir');
    if (btnAssumir) btnAssumir.addEventListener('click', handleAssumirPane);

    const formConcluir = document.getElementById('form-pane-concluir');
    if (formConcluir) formConcluir.addEventListener('submit', handleConcluirPane);

    const formComentarios = document.getElementById('form-pane-comentarios');
    if (formComentarios) formComentarios.addEventListener('submit', handleSalvarComentarios);
}

async function carregarPaneDetalhe() {
    try {
        await Oficinas.garantir();
        const pane = await apiFetch(`/panes/${paneIdAtual}`);
        renderizarPaneDetalhe(pane);
    } catch (err) {
        console.error('Erro ao carregar detalhe da pane:', err);
        if (err.status === 404) mostrarRegistroNaoEncontrado('Pane não encontrada', '/m/', 'Voltar para a frota');
    }
}

function renderizarPaneDetalhe(pane) {
    const tituloEl = document.getElementById('pane-detalhe-codigo');
    const statusEl = document.getElementById('pane-detalhe-status');
    const infoEl = document.getElementById('pane-detalhe-info');
    const descricaoEl = document.getElementById('pane-detalhe-descricao');
    const responsavelEl = document.getElementById('pane-detalhe-responsavel');
    const comentariosInput = document.getElementById('pane-comentarios-input');
    const areaConcluir = document.getElementById('pane-area-concluir');
    const observacaoConcluida = document.getElementById('pane-observacao-conclusao');

    const linkVoltar = document.getElementById('pane-detalhe-voltar');
    if (linkVoltar && pane.aeronave_id) linkVoltar.href = `/m/aeronave/${pane.aeronave_id}`;

    if (tituloEl) tituloEl.textContent = pane.codigo || '';
    if (statusEl) {
        statusEl.textContent = pane.status;
        statusEl.className = `badge-status ${pane.status === 'ABERTA' ? 'status-aberta' : 'status-resolvida'}`;
    }
    if (infoEl) {
        const sistema = pane.sistema_ata ? pane.sistema_ata.codigo : 'Sem sistema ATA';
        const relator = pane.criador && pane.criador.trigrama ? pane.criador.trigrama : '—';
        infoEl.textContent = `${sistema} · relator ${relator}`;
    }
    const oficinasEl = document.getElementById('pane-detalhe-oficinas');
    if (oficinasEl) {
        oficinasEl.innerHTML = Oficinas.mostrarNoRegistro('PANES', pane.oficinas) ? Oficinas.etiquetas(pane.oficinas) : '';
    }
    if (descricaoEl) descricaoEl.textContent = pane.descricao || '';
    mostrarManuaisDaPane(pane.sistema_ata);

    renderizarGaleria(pane.anexos || []);

    if (responsavelEl) {
        const responsaveis = pane.responsaveis || [];
        responsavelEl.textContent = responsaveis.length > 0
            ? responsaveis.map((r) => r.trigrama || '—').join(', ')
            : 'Ninguém assumiu ainda';
    }

    const btnAssumir = document.getElementById('btn-pane-assumir');
    if (btnAssumir) {
        const jaAssumido = (pane.responsaveis || []).some((r) => r.usuario_id === usuarioIdAtual);
        btnAssumir.hidden = jaAssumido || !pane.pode_atuar;
    }

    if (comentariosInput && document.activeElement !== comentariosInput) {
        comentariosInput.value = pane.comentarios || '';
    }

    const paneAberta = pane.status === 'ABERTA';
    if (areaConcluir) areaConcluir.hidden = !paneAberta || !pane.pode_atuar;
    const areaSolucao = document.getElementById('pane-area-solucao');
    if (areaSolucao) areaSolucao.hidden = !paneAberta || !pane.pode_atuar;
    // Quem só consulta a pane não vê botão de alterar.
    ['foto-origem', 'btn-pane-comentarios-salvar'].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.hidden = !pane.pode_atuar;
    });
    if (comentariosInput) comentariosInput.disabled = !pane.pode_atuar;
    const quemResolveu = document.getElementById('pane-concluir-oficina');
    const minhas = pane.oficinas.filter((o) => Oficinas.atua().includes(o));
    Oficinas.preencherSelect(quemResolveu, minhas, 'Qual oficina resolveu?');
    quemResolveu.hidden = quemResolveu.disabled = minhas.length < 2;
    if (observacaoConcluida) {
        observacaoConcluida.hidden = paneAberta || !pane.observacao_conclusao;
        observacaoConcluida.textContent = pane.observacao_conclusao
            ? `Solução aplicada: ${pane.observacao_conclusao}`
            : '';
    }
}

let esperaDaGaleria = null;

/** O servidor comprime a foto depois de recebê-la: até lá, mostra "Processando" e confere de novo. */
function renderizarGaleria(anexos, espera = 1500) {
    const galeriaEl = document.getElementById('pane-detalhe-galeria');
    if (!galeriaEl) return;
    galeriaEl.replaceChildren(...anexos.map((anexo) => {
        const situacao = { processando: 'Processando', ERRO: 'Falhou' }[anexo.caminho_arquivo];
        const quadro = document.createElement(situacao ? 'div' : 'a');
        quadro.className = 'mobile-photo';
        if (situacao) {
            quadro.classList.add('mobile-photo--aviso');
            quadro.textContent = situacao;
            return quadro;
        }
        quadro.href = `/panes/${paneIdAtual}/anexos/${anexo.id}/download`;
        quadro.target = '_blank';
        quadro.rel = 'noopener';
        if (anexo.tipo === 'IMAGEM') {
            const img = document.createElement('img');
            img.src = quadro.href;
            img.alt = 'Anexo da pane';
            quadro.append(img);
        } else {
            quadro.textContent = 'PDF';
        }
        return quadro;
    }));

    clearTimeout(esperaDaGaleria);
    if (anexos.some((a) => a.caminho_arquivo === 'processando')) {
        esperaDaGaleria = setTimeout(() => atualizarGaleria(Math.min(espera * 1.5, 30000)), espera);
    }
}

/** Só a galeria: recarregar a pane inteira apagaria um comentário ainda não salvo. */
async function atualizarGaleria(espera) {
    try {
        renderizarGaleria(await apiFetch(`/panes/${paneIdAtual}/anexos`), espera);
    } catch (err) {
        console.error('Erro ao atualizar os anexos:', err);
    }
}

async function handleAnexarFotoPane(arquivo) {
    try {
        const formData = new FormData();
        formData.append('arquivo', arquivo);
        await apiFetch(`/panes/${paneIdAtual}/anexos`, { method: 'POST', body: formData });
        showToast('Foto anexada com sucesso!', 'success');
        await atualizarGaleria();
    } catch (err) {
        console.error('Erro ao anexar foto:', err);
    }
}

async function handleAssumirPane() {
    if (!usuarioIdAtual) return;

    const btn = document.getElementById('btn-pane-assumir');
    if (btn) btn.disabled = true;

    try {
        await apiFetch(`/panes/${paneIdAtual}/responsaveis`, {
            method: 'POST',
            body: { usuario_id: usuarioIdAtual, papel: 'MANTENEDOR' },
        });
        showToast('Responsabilidade assumida.', 'success');
        await carregarPaneDetalhe();
    } catch (err) {
        console.error('Erro ao assumir pane:', err);
        if (btn) btn.disabled = false;
    }
}

async function handleConcluirPane(ev) {
    ev.preventDefault();
    const textarea = document.getElementById('pane-concluir-observacao');
    const btn = document.getElementById('btn-pane-concluir');

    if (btn) {
        btn.disabled = true;
        btn.textContent = 'Concluindo...';
    }

    try {
        await apiFetch(`/panes/${paneIdAtual}/concluir`, {
            method: 'POST',
            body: {
                observacao_conclusao: textarea ? textarea.value.trim() || null : null,
                oficina: document.getElementById('pane-concluir-oficina').value || null,
            },
        });
        showToast('Pane concluída com sucesso!', 'success');
        await carregarPaneDetalhe();
    } catch (err) {
        console.error('Erro ao concluir pane:', err);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.textContent = 'Concluir e Assinar';
        }
    }
}

async function handleSalvarComentarios(ev) {
    ev.preventDefault();
    const textarea = document.getElementById('pane-comentarios-input');
    const btn = document.getElementById('btn-pane-comentarios-salvar');

    if (btn) btn.disabled = true;
    try {
        await apiFetch(`/panes/${paneIdAtual}`, {
            method: 'PUT',
            body: { comentarios: textarea ? textarea.value : '' },
        });
        showToast('Comentário salvo.', 'success');
    } catch (err) {
        console.error('Erro ao salvar comentário:', err);
    } finally {
        if (btn) btn.disabled = false;
    }
}
