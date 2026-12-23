// @ts-check

/**
 * Funções usadas na lista e nos detalhes das inspeções.
 */

/**
 * @param {string} status
 * @returns {string}
 */
function getStatusColor(status) {
    /** @type {Record<string, string>} */
    const map = {
        'ABERTA': '#f39c12',
        'EM_ANDAMENTO': '#3498db',
        'CONCLUIDA': '#2ecc71',
        'CANCELADA': '#e74c3c'
    };
    return map[status] || 'var(--text-secondary)';
}

/**
 * Dias de calendário até a DPE: 0 é hoje, negativo é vencida.
 *
 * @param {string} dpe
 * @returns {number}
 */
function diasAteDpe(dpe) {
    const prazo = new Date(dpe);
    const hoje = new Date();
    prazo.setHours(0, 0, 0, 0);
    hoje.setHours(0, 0, 0, 0);
    return Math.round((prazo.getTime() - hoje.getTime()) / 86400000);
}

/**
 * Nome curto de um militar, já pronto para o HTML. Sem trigrama, usa o nome (LC-65).
 *
 * @param {{trigrama?: string | null, nome: string} | null | undefined} usuario
 * @returns {string}
 */
function siglaMilitar(usuario) {
    // @ts-ignore
    return escapeHtml(usuario ? usuario.trigrama || usuario.nome : '—');
}
