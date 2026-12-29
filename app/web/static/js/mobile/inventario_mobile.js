// app/web/static/js/mobile/inventario_mobile.js
// Módulo Inventário do SAA29 Mobile (Etapa 6): aba do hub — remover, instalar e
// trocar o equipamento pelo S/N da plaqueta. A gravação é a mesma do ajuste de
// inventário do computador, que retira o antigo e instala o novo de uma vez (LC-121).

window.carregarAbaInventario = async function carregarAbaInventario(aeronaveId, container) {
    container.innerHTML = '<div class="mobile-loading">Buscando inventário da aeronave...</div>';

    try {
        await Oficinas.garantir();
        const itens = await apiFetch(`/equipamentos/inventario/${aeronaveId}`);
        renderizarInventario(Array.isArray(itens) ? itens : [], aeronaveId, container);
    } catch (err) {
        console.error('Erro ao carregar inventário da aeronave:', err);
        container.innerHTML = '<div class="mobile-loading" style="color: var(--mobile-status-vencido);">Erro ao carregar inventário.</div>';
    }
};

function renderizarInventario(itens, aeronaveId, container) {
    container.innerHTML = '';

    if (itens.length === 0) {
        container.innerHTML = '<div class="mobile-loading">Nenhum slot de inventário configurado para esta aeronave.</div>';
        return;
    }

    const lista = document.createElement('div');
    lista.className = 'mobile-task-list';
    itens.forEach((item) => lista.appendChild(montarLinhaInventario(item, aeronaveId)));
    container.appendChild(lista);
}

function montarLinhaInventario(item, aeronaveId) {
    const card = document.createElement('div');
    card.className = 'mobile-task-card';
    const instalado = !!item.item_id;

    card.innerHTML = `
        <div class="mobile-task-card-top">
            <span class="badge-status ${instalado ? 'status-ok' : 'status-desinstalado'}">${instalado ? 'instalado' : 'slot vazio'}</span>
            <span class="mobile-task-card-meta">${instalado && item.numero_serie ? `S/N ${escapeHtml(item.numero_serie)}` : ''}</span>
        </div>
        <p class="mobile-task-card-title">${escapeHtml(item.nome_posicao)} · ${escapeHtml(item.part_number)}${Oficinas.mostrarEtiquetas('INVENTARIO') ? ` ${Oficinas.etiquetas([item.oficina])}` : ''}</p>
        <p class="mobile-task-card-meta">${escapeHtml(instalado
            ? `instalado ${item.data_instalacao ? formatarDataInv(item.data_instalacao) : ''}${item.usuario_trigrama ? ` por ${item.usuario_trigrama}` : ''}`
            : (item.nome_generico || 'sem item instalado'))}</p>
    `;

    if (!Oficinas.podeAlterar(item.oficina)) return card; // só consulta

    const acoes = document.createElement('div');
    acoes.className = 'mobile-row-action-wrap';

    const btnInstalar = document.createElement('button');
    btnInstalar.type = 'button';
    btnInstalar.className = 'mobile-row-action';
    btnInstalar.textContent = instalado ? 'Trocar' : 'Instalar';
    btnInstalar.addEventListener('click', () => abrirSheetInstalar(item, aeronaveId));
    acoes.appendChild(btnInstalar);

    if (instalado) {
        const btnRemover = document.createElement('button');
        btnRemover.type = 'button';
        btnRemover.className = 'mobile-row-action';
        btnRemover.style.color = 'var(--mobile-status-vencido)';
        btnRemover.style.background = 'rgba(242, 88, 94, 0.1)';
        btnRemover.style.borderColor = 'rgba(242, 88, 94, 0.32)';
        btnRemover.textContent = 'Remover';
        btnRemover.addEventListener('click', () => handleRemoverItem(item, aeronaveId));
        acoes.appendChild(btnRemover);
    }

    card.appendChild(acoes);
    return card;
}

function formatarDataInv(iso) {
    if (!iso) return '';
    const [ano, mes, dia] = iso.split('-');
    return `${dia}/${mes}/${ano}`;
}

async function handleRemoverItem(item, aeronaveId) {
    if (!confirm(`Remover ${item.part_number} (S/N ${item.numero_serie || '—'}) de ${item.nome_posicao}?`)) return;

    try {
        await apiFetch(`/equipamentos/instalacoes/${item.instalacao_id}/remover`, {
            method: 'PATCH',
            body: { data_remocao: hojeLocalIso() },
        });
        showToast('Remoção registrada.', 'success');
        const container = document.getElementById('tab-inventario');
        if (container) carregarAbaInventario(aeronaveId, container);
    } catch (err) {
        console.error('Erro ao remover item:', err);
    }
}

async function abrirSheetInstalar(item, aeronaveId) {
    fecharSheetInstalar();

    const backdrop = document.createElement('div');
    backdrop.className = 'mobile-sheet-backdrop';
    backdrop.id = 'inv-sheet-backdrop';
    backdrop.addEventListener('click', fecharSheetInstalar);

    const sheet = document.createElement('div');
    sheet.className = 'mobile-sheet';
    sheet.id = 'inv-sheet';
    sheet.innerHTML = `
        <div class="mobile-sheet__handle"></div>
        <div>
            <p class="mobile-sheet__title">${item.item_id ? 'Trocar' : 'Instalar'} em ${escapeHtml(item.nome_posicao)}</p>
            <p class="mobile-sheet__meta">${escapeHtml(item.part_number)}${item.nome_generico ? ` · ${escapeHtml(item.nome_generico)}` : ''}</p>
            ${item.item_id ? `<p class="mobile-sheet__meta">Sai: S/N ${escapeHtml(item.numero_serie)}</p>` : ''}
        </div>
        <div id="inv-sheet-corpo"><p class="mobile-task-card-meta">Buscando os S/N deste P/N...</p></div>
    `;

    document.body.appendChild(backdrop);
    document.body.appendChild(sheet);

    try {
        const itens = `/equipamentos/itens/?equipamento_id=${item.modelo_id}`;
        const [cadastrados, livres, regras] = await Promise.all([
            apiFetch(itens), apiFetch(`${itens}&em_estoque=true`), apiFetch('/vencimentos/regras'),
        ]);
        // A folha pode ter sido fechada, ou trocada por outra, durante a busca.
        if (!sheet.isConnected) return;
        const controles = regras.filter((r) => r.modelo_id === item.modelo_id).map((r) => r.tipo_nome);
        montarFormInstalar(sheet, item, aeronaveId, { cadastrados, livres, controles });
    } catch (err) {
        console.error('Erro ao buscar os S/N do P/N:', err);
        if (!sheet.isConnected) return;
        sheet.querySelector('#inv-sheet-corpo').innerHTML =
            '<p class="mobile-task-card-meta">Não foi possível buscar os S/N. Feche e tente de novo.</p>';
    }
}

/** Pede o S/N, confere com o cadastro e só grava depois da confirmação, quando ela é necessária. */
function montarFormInstalar(sheet, item, aeronaveId, { cadastrados, livres, controles }) {
    const acao = item.item_id ? 'Trocar' : 'Instalar';
    sheet.querySelector('#inv-sheet-corpo').innerHTML = `
        <form id="inv-form" novalidate>
            <div class="mobile-field">
                <label for="inv-sn">Número de série que entra</label>
                <input type="text" id="inv-sn" class="mobile-input" maxlength="100" placeholder="Como está na plaqueta"
                    autocomplete="off" autocapitalize="characters" autocorrect="off" spellcheck="false">
                <div id="inv-livres" class="mobile-sn-livres"></div>
            </div>
            <div id="inv-aviso" class="mobile-note" role="alert" style="margin: 0 0 0.75rem;" hidden></div>
            <button type="submit" id="btn-inv-confirmar" class="btn-mobile-action btn-mobile-accent">${acao}</button>
            <button type="button" id="btn-inv-cancelar" class="btn-mobile-action btn-mobile-ghost" style="margin-top: 0.5rem;">Cancelar</button>
        </form>
    `;
    const campo = sheet.querySelector('#inv-sn');
    const aviso = sheet.querySelector('#inv-aviso');
    const botao = sheet.querySelector('#btn-inv-confirmar');
    // Pergunta em aberto: { forcar }. Mudar o S/N a desfaz.
    let pergunta = null;

    const digitado = () => campo.value.trim().toUpperCase();

    function avisar(texto) {
        aviso.textContent = texto;
        aviso.hidden = !texto;
    }

    function perguntar(texto, rotulo, forcar) {
        pergunta = { forcar };
        avisar(texto);
        botao.textContent = rotulo;
        // O segundo toque de um toque duplo não pode valer como resposta.
        botao.disabled = true;
        setTimeout(() => { botao.disabled = false; }, 700);
    }

    function mostrarLivres() {
        const lista = sheet.querySelector('#inv-livres');
        const achados = livres.filter((i) => i.numero_serie.includes(digitado()) && i.numero_serie !== digitado());
        const rotulo = document.createElement('span');
        rotulo.className = 'mobile-task-card-meta';
        rotulo.textContent = achados.length > 6 ? `Fora de aeronave (6 de ${achados.length}; digite para filtrar):` : 'Fora de aeronave:';
        lista.replaceChildren(...(achados.length ? [rotulo] : []), ...achados.slice(0, 6).map((i) => {
            const opcao = document.createElement('button');
            opcao.type = 'button';
            opcao.className = 'mobile-row-action';
            opcao.textContent = i.numero_serie;
            opcao.addEventListener('click', () => {
                campo.value = i.numero_serie;
                recomecar();
            });
            return opcao;
        }));
    }

    function recomecar() {
        pergunta = null;
        avisar('');
        botao.textContent = acao;
        mostrarLivres();
    }

    async function gravar(sn, forcar) {
        const rotulo = botao.textContent;
        botao.disabled = true;
        botao.textContent = 'Gravando...';
        try {
            const resposta = await apiFetch('/equipamentos/inventario/ajuste', {
                method: 'POST',
                body: {
                    aeronave_id: aeronaveId, slot_id: item.slot_id,
                    numero_serie_real: sn, forcar_transferencia: forcar,
                },
            });
            botao.disabled = false;
            if (resposta.requer_confirmacao) {
                perguntar(`${resposta.mensagem} Ao confirmar, ele sai de lá e aquela posição fica vazia.`,
                    'Tirar de lá e instalar aqui', true);
                return;
            }
            if (!resposta.sucesso) {
                recomecar();
                avisar(resposta.mensagem);
                return;
            }
            showToast(`S/N ${sn} instalado em ${item.nome_posicao}.`, 'success');
            fecharSheetInstalar();
            const container = document.getElementById('tab-inventario');
            if (container) carregarAbaInventario(aeronaveId, container);
        } catch (err) {
            console.error('Erro ao instalar pelo S/N:', err);
            botao.disabled = false;
            botao.textContent = rotulo;
            // Sem resposta do servidor o fetch falha com TypeError. Repetir não duplica.
            avisar(err instanceof TypeError
                ? 'Sem conexão: não foi salvo. O S/N continua aqui; toque de novo quando houver sinal.'
                : `Não foi salvo. ${err.message}`);
        }
    }

    campo.addEventListener('input', recomecar);
    sheet.querySelector('#btn-inv-cancelar').addEventListener('click', fecharSheetInstalar);
    sheet.querySelector('#inv-form').addEventListener('submit', (ev) => {
        ev.preventDefault();
        if (botao.disabled) return;
        const sn = digitado();
        if (pergunta) {
            gravar(sn, pergunta.forcar);
        } else if (!sn) {
            avisar('Digite o S/N que está na plaqueta.');
        } else if (sn === item.numero_serie) {
            avisar('Este S/N já consta nesta posição.');
        } else if (!cadastrados.some((i) => i.numero_serie === sn)) {
            const vencido = controles.length
                ? ` Este P/N tem controle de vencimento (${controles.join(', ')}): ele entra como vencido até alguém lançar a última execução.`
                : '';
            perguntar(`O S/N ${sn} ainda não está cadastrado neste P/N. Confira com a plaqueta: ao confirmar, ele será cadastrado.${vencido}`,
                'Está certo, cadastrar e instalar', false);
        } else {
            gravar(sn, false);
        }
    });
    mostrarLivres();
}

function fecharSheetInstalar() {
    document.getElementById('inv-sheet-backdrop')?.remove();
    document.getElementById('inv-sheet')?.remove();
}
