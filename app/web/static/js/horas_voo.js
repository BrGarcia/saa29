// @ts-check

/**
 * static/js/horas_voo.js
 * Janela "Horas de voo" da Frota: última leitura de cada aeronave, lançamento e histórico.
 * Todos consultam; lançam o Encarregado e o Administrador.
 */

/**
 * @typedef {{aeronave_id: string, matricula: string, horas: number | null, data: string | null, trigrama: string | null}} LeituraHoras
 */

(() => {
    /** @param {string} id @returns {any} */
    const el = (id) => document.getElementById(id);
    const janela = el('modal-horas');
    if (!janela) return;

    /** @type {LeituraHoras[]} */
    let frota = [];

    /** @param {number | null} horas */
    const numero = (horas) => horas === null ? '—' : horas.toLocaleString('pt-BR', { maximumFractionDigits: 2 });
    /** @param {string} iso */
    const dataBr = (iso) => iso.split('-').reverse().join('/');
    /** @param {{data: string | null, trigrama: string | null}} leitura */
    const origem = (leitura) => leitura.data
        ? `em ${dataBr(leitura.data)}${leitura.trigrama ? `, ${leitura.trigrama}` : ''}` : 'sem leitura lançada';

    async function abrir() {
        const lanca = window.hasPermission('ENCARREGADO');
        janela.querySelectorAll('.so-lancamento').forEach((/** @type {HTMLElement} */ x) => { x.hidden = !lanca; });
        // @ts-ignore
        el('horas-data').max = el('horas-data').value = hojeLocalIso();
        janela.style.display = 'flex';
        await carregar(lanca);
    }

    const fechar = () => { janela.style.display = 'none'; };

    /** @param {boolean} lanca */
    async function carregar(lanca) {
        try {
            // @ts-ignore
            frota = await apiFetch('/aeronaves/horas');
        } catch (e) {
            return fechar(); // apiFetch já mostrou o motivo
        }
        el('horas-linhas').replaceChildren(...frota.map((leitura) => linha(leitura, lanca)));
        return undefined;
    }

    /**
     * @param {LeituraHoras} leitura
     * @param {boolean} lanca
     */
    function linha(leitura, lanca) {
        const tr = document.createElement('tr');
        tr.style.borderBottom = '1px solid var(--border-color)';
        tr.dataset.matricula = leitura.matricula;
        tr.innerHTML = `
            <td style="padding: 0.6rem; font-weight: 600;">${escapeHtml(leitura.matricula)}</td>
            <td style="padding: 0.6rem;"><strong>${numero(leitura.horas)}</strong>
                <small style="color: var(--text-secondary);">${escapeHtml(origem(leitura))}</small></td>
            <td style="padding: 0.6rem;" ${lanca ? '' : 'hidden'}>
                <input type="number" class="form-input horas-nova" min="0" max="100000" step="0.01" inputmode="decimal"
                    style="max-width: 9rem;" aria-label="Nova leitura da ${escapeHtml(leitura.matricula)}"></td>
            <td style="padding: 0.6rem; text-align: right;">
                <button type="button" class="btn btn-outline btn-compacto" ${leitura.data ? '' : 'hidden'}>Histórico</button></td>
        `;
        tr.querySelector('button')?.addEventListener('click', () => alternarHistorico(tr, leitura.aeronave_id));
        return tr;
    }

    /**
     * @param {HTMLTableRowElement} tr
     * @param {string} aeronaveId
     */
    async function alternarHistorico(tr, aeronaveId) {
        const aberto = tr.nextElementSibling;
        if (aberto?.classList.contains('horas-historico')) return aberto.remove();
        // @ts-ignore
        const leituras = await apiFetch(`/aeronaves/${aeronaveId}/horas`);
        const detalhe = document.createElement('tr');
        detalhe.className = 'horas-historico';
        const td = detalhe.insertCell();
        td.colSpan = 4;
        td.style.padding = '0 0.6rem 0.8rem 1.6rem';
        td.append(...leituras.map((/** @type {any} */ h) => {
            const p = document.createElement('div');
            p.textContent = `${numero(h.horas)} ${origem(h)}`;
            return p;
        }));
        return tr.after(detalhe);
    }

    /** @param {SubmitEvent} evento */
    async function salvar(evento) {
        evento.preventDefault();
        /** @type {{leitura: LeituraHoras, horas: number}[]} */
        const novas = frota.flatMap((leitura) => {
            const campo = janela.querySelector(`tr[data-matricula="${CSS.escape(leitura.matricula)}"] .horas-nova`);
            return campo.value === '' ? [] : [{ leitura, horas: Number(campo.value) }];
        });
        if (!novas.length) {
            // @ts-ignore
            showToast('Digite a leitura de pelo menos uma aeronave.', 'error');
            return;
        }
        const menores = novas.filter(({ leitura, horas }) => leitura.horas !== null && horas < leitura.horas)
            .map(({ leitura, horas }) => `${leitura.matricula}: de ${numero(leitura.horas)} para ${numero(horas)}`);
        if (menores.length && !confirm(`Horas menores que as da última leitura:\n\n${menores.join('\n')}\n\nGravar assim mesmo?`)) return;

        const botao = el('btn-salvar-horas');
        botao.disabled = true;
        try {
            // @ts-ignore
            await apiFetch('/aeronaves/horas', {
                method: 'POST',
                body: {
                    data: el('horas-data').value,
                    confirmar_menor: menores.length > 0,
                    lancamentos: novas.map(({ leitura, horas }) => ({ aeronave_id: leitura.aeronave_id, horas })),
                },
            });
            // @ts-ignore
            showToast(novas.length === 1 ? 'Leitura gravada.' : `${novas.length} leituras gravadas.`, 'success');
            await carregar(true);
        } catch (e) {
            console.error(e); // apiFetch já mostrou o motivo
        } finally {
            botao.disabled = false;
        }
    }

    el('btn-horas-voo').addEventListener('click', abrir);
    el('btn-fechar-horas').addEventListener('click', fechar);
    el('form-horas').addEventListener('submit', salvar);
})();
