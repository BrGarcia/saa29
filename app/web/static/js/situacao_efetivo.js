// @ts-check

/**
 * Situação do efetivo hoje, segundo o Calendário (LC-110).
 * Regra única para a tela Efetivo e para o cartão do Dashboard.
 */

/**
 * Indisponíveis hoje; null se a consulta falhou.
 * @type {Map<string, {motivo: string, ate: string}> | null}
 */
let indisponiveis = null;

/**
 * @returns {Promise<void>}
 */
async function carregarIndisponiveis() {
    indisponiveis = null;
    // @ts-ignore
    const lista = await apiFetch("/api/v1/calendario/indisponiveis");
    // @ts-ignore
    indisponiveis = new Map(lista.map((i) => [i.usuario_id, i]));
}

/**
 * Eventos particulares de terceiros só chegam ao Encarregado e ao
 * Administrador. Os demais não podem ler "Disponível": a pessoa pode estar em
 * um evento que eles não veem.
 * @returns {boolean}
 */
function veTodasIndisponibilidades() {
    // @ts-ignore
    return window.hasPermission("ENCARREGADO");
}

/**
 * @param {{id: string, ativo: boolean}} usuario
 * @returns {{texto: string, indisponivel: boolean}}
 */
function situacaoHoje(usuario) {
    const ausencia = indisponiveis?.get(usuario.id);
    if (ausencia) {
        const [, mes, dia] = ausencia.ate.split("-");
        // @ts-ignore
        const prazo = ausencia.ate === hojeLocalIso() ? "(hoje)" : `até ${dia}/${mes}`;
        return { texto: `${ausencia.motivo} ${prazo}`, indisponivel: true };
    }
    const disponivel = indisponiveis && usuario.ativo && veTodasIndisponibilidades();
    return { texto: disponivel ? "Disponível" : "—", indisponivel: false };
}
