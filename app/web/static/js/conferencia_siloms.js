// @ts-check

/**
 * static/js/conferencia_siloms.js
 * Conferência do inventário com a planilha do SILOMS (/inventario).
 * Somente leitura: a planilha é enviada, comparada e descartada.
 */

/**
 * @typedef {Object} ConferenciaItem
 * @property {string | null} sistema
 * @property {string} nome_posicao
 * @property {string} part_number
 * @property {string | null} sn_saa29
 * @property {string | null} sn_siloms
 * @property {'SN_DIFERENTE' | 'NAO_LOCALIZADO' | 'NAO_COMPARADO' | 'IGUAL'} resultado
 * @property {string} detalhe
 * @property {string} oficina
 */

/**
 * @typedef {Object} Conferencia
 * @property {string} matricula
 * @property {string} conferido_por
 * @property {number} total
 * @property {number} sn_diferentes
 * @property {number} nao_localizados
 * @property {number} iguais
 * @property {ConferenciaItem[]} itens
 */

(() => {
    /** Rótulo e classe de cada resultado, na ordem em que aparecem na tabela. */
    const RESULTADOS = {
        SN_DIFERENTE: { rotulo: 'SN diferente', classe: 'r-diferente' },
        NAO_LOCALIZADO: { rotulo: 'Não localizado', classe: 'r-nao-localizado' },
        NAO_COMPARADO: { rotulo: 'Não comparado', classe: 'r-nao-comparado' },
        IGUAL: { rotulo: 'Igual', classe: 'r-igual' },
    };
    const ORDEM = Object.keys(RESULTADOS);
    /** @type {Record<string, string>} */
    const FILTROS = {
        TODAS: 'Todas',
        SN_DIFERENTE: 'SN Diferentes',
        NAO_LOCALIZADO: 'Não localizado',
        IGUAL: 'Igual',
    };

    /** @param {string} id @returns {any} */
    const el = (id) => document.getElementById(id);

    const janela = el('conferencia');
    const folha = el('conf-folha');
    if (!janela || !folha) return;
    // A impressão esconde os demais filhos do body; a folha precisa ser um deles.
    document.body.append(folha);

    /** @type {Conferencia | null} */
    let conferencia = null;
    let filtro = 'TODAS';
    let confirmouMatricula = false;
    // Descarta a resposta de uma comparação que o usuário já abandonou.
    let pedidoAtual = 0;

    /**
     * @param {string | Node} conteudo
     * @param {string} [classe]
     * @param {string} [rotulo] título exibido no celular, onde não há cabeçalho
     */
    function celula(conteudo, classe, rotulo) {
        const td = document.createElement('td');
        if (classe) td.className = classe;
        if (rotulo) td.dataset.rotulo = rotulo;
        td.append(conteudo);
        return td;
    }

    /** @param {string | null} valor */
    function numeroSerie(valor) {
        const span = document.createElement('span');
        span.textContent = valor || '—';
        if (!valor) span.className = 'vazio';
        return span;
    }

    /** @param {Conferencia} c */
    function resumir(c) {
        const plural = (/** @type {number} */ n, /** @type {string} */ um, /** @type {string} */ varios) =>
            `${n} ${n === 1 ? um : varios}`;
        const diferentes = c.sn_diferentes
            ? plural(c.sn_diferentes, 'SN diferente', 'SN diferentes') : 'Nenhum SN diferente';
        const ausentes = c.nao_localizados
            ? ` e ${plural(c.nao_localizados, 'posição não localizada', 'posições não localizadas')} na planilha` : '';
        return `${diferentes}${ausentes}, em ${c.total} posições.`;
    }

    /**
     * @param {Conferencia} c
     * @param {string} chave
     */
    function filtrar(c, chave) {
        return c.itens.filter((item) => chave === 'TODAS' || item.resultado === chave);
    }

    /** @param {number} colunas */
    function linhaVazia(colunas) {
        const td = celula('Nenhuma posição neste filtro.');
        td.colSpan = colunas;
        const tr = document.createElement('tr');
        tr.append(td);
        return tr;
    }

    /** @param {Conferencia} c */
    function desenharFiltros(c) {
        el('conf-filtros').replaceChildren(...Object.entries(FILTROS).map(([chave, nome]) => {
            const botao = document.createElement('button');
            const numero = document.createElement('b');
            numero.textContent = String(filtrar(c, chave).length);
            botao.type = 'button';
            botao.setAttribute('aria-pressed', String(filtro === chave));
            botao.append(`${nome} `, numero);
            botao.addEventListener('click', () => {
                filtro = chave;
                el('conf-filtros').querySelectorAll('button').forEach((/** @type {HTMLButtonElement} */ b) =>
                    b.setAttribute('aria-pressed', String(b === botao)));
                desenharTabela(c);
                desenharLinhasDaFolha(c);
            });
            return botao;
        }));
    }

    /** @param {Conferencia} c */
    function desenharTabela(c) {
        const comEtiqueta = Oficinas.mostrarEtiquetas('INVENTARIO');
        const visiveis = filtrar(c, filtro)
            .sort((a, b) => ORDEM.indexOf(a.resultado) - ORDEM.indexOf(b.resultado));
        el('conf-linhas').replaceChildren(...visiveis.map((item) => {
            const { rotulo, classe } = RESULTADOS[item.resultado];
            const resultado = document.createElement('span');
            resultado.className = 'resultado';
            resultado.textContent = rotulo;
            const ultima = celula(resultado, 'c-resultado');
            if (item.detalhe) {
                const detalhe = document.createElement('span');
                detalhe.className = 'detalhe';
                detalhe.textContent = item.detalhe;
                ultima.append(detalhe);
            }
            const tr = document.createElement('tr');
            tr.className = classe;
            const posicao = celula(item.nome_posicao, 'posicao');
            if (comEtiqueta) posicao.insertAdjacentHTML('beforeend', ` ${Oficinas.etiquetas([item.oficina])}`);
            tr.append(
                celula(item.sistema || '-', 'c-loc'),
                posicao,
                celula(item.part_number, 'c-pn sn'),
                celula(numeroSerie(item.sn_saa29), 'sn sn-saa29', 'SAA29'),
                celula(numeroSerie(item.sn_siloms), 'sn sn-siloms', 'SILOMS'),
                ultima,
            );
            return tr;
        }));
        if (!visiveis.length) el('conf-linhas').append(linhaVazia(6));
        document.querySelector('.conf-rolagem')?.scrollTo(0, 0);
    }

    /**
     * @param {Conferencia} c
     * @param {string} arquivo
     * @param {string} agora
     */
    function desenharFolha(c, arquivo, agora) {
        el('conf-folha-matricula').textContent = c.matricula;
        el('conf-folha-arquivo').textContent = arquivo;
        el('conf-folha-data').textContent = agora;
        el('conf-folha-autor').textContent = c.conferido_por;
        el('conf-folha-frase').textContent = resumir(c);
        desenharLinhasDaFolha(c);
    }

    /**
     * A folha leva só as posições do filtro escolhido, na ordem do inventário,
     * para facilitar a conferência na aeronave.
     * @param {Conferencia} c
     */
    function desenharLinhasDaFolha(c) {
        const itens = filtrar(c, filtro);
        const comEtiqueta = Oficinas.mostrarEtiquetas('INVENTARIO');
        el('conf-folha-filtro').textContent = filtro === 'TODAS'
            ? '' : `Lista parcial: somente "${FILTROS[filtro]}" (${itens.length} de ${c.total} posições).`;
        el('conf-folha-linhas').replaceChildren(...itens.map((item) => {
            const tr = document.createElement('tr');
            if (item.resultado === 'SN_DIFERENTE' || item.resultado === 'NAO_LOCALIZADO') tr.className = 'marcada';
            tr.append(...[
                item.sistema || '-', item.nome_posicao + (comEtiqueta ? ` (${item.oficina})` : ''), item.part_number,
                item.sn_saa29 || '—', item.sn_siloms || '—', RESULTADOS[item.resultado].rotulo, '',
            ].map((texto) => celula(texto)));
            return tr;
        }));
        if (!itens.length) el('conf-folha-linhas').append(linhaVazia(7));
    }

    /** @param {'arquivo' | 'resultado'} passo */
    function mostrarPasso(passo) {
        el('conf-passo-arquivo').hidden = passo !== 'arquivo';
        el('conf-passo-resultado').hidden = passo !== 'resultado';
        janela.classList.toggle('larga', passo === 'resultado');
        document.documentElement.classList.toggle('conf-impressao', passo === 'resultado');
        if (!janela.open) janela.showModal();
    }

    /**
     * @param {'' | 'alerta' | 'erro'} tipo
     * @param {string} [texto]
     */
    function avisar(tipo, texto) {
        const aviso = el('conf-aviso');
        aviso.hidden = !texto;
        aviso.className = `conf-aviso ${tipo}`;
        aviso.textContent = texto || '';
        el('conf-comparar').textContent = tipo === 'alerta' ? 'Comparar mesmo assim' : 'Comparar';
    }

    function limparAviso() {
        confirmouMatricula = false;
        avisar('');
    }

    function abrir() {
        const origem = el('aeronave-select');
        const destino = el('conf-aeronave');
        destino.replaceChildren(...Array.from(origem.options, (/** @type {HTMLOptionElement} */ o) => new Option(o.text, o.value)));
        destino.value = origem.value;
        el('conf-arquivo').value = '';
        limparAviso();
        mostrarPasso('arquivo');
    }

    /**
     * Matrícula de OUTRA aeronave no nome do arquivo, se houver.
     * @param {string} nomeArquivo
     * @returns {string | null}
     */
    function matriculaDivergente(nomeArquivo) {
        const select = el('conf-aeronave');
        const contem = (/** @type {string} */ matricula) => nomeArquivo.toUpperCase().includes(matricula.toUpperCase());
        if (contem(select.selectedOptions[0].text)) return null;
        const outra = Array.from(select.options, (/** @type {HTMLOptionElement} */ o) => o)
            .find((o) => o.value && contem(o.text));
        return outra ? outra.text : null;
    }

    /** @param {SubmitEvent} evento */
    async function comparar(evento) {
        evento.preventDefault();
        const select = el('conf-aeronave');
        const arquivo = el('conf-arquivo').files[0];
        if (!select.value) return avisar('erro', 'Escolha a aeronave.');
        if (!arquivo) return avisar('erro', 'Escolha a planilha do SILOMS.');
        const outra = matriculaDivergente(arquivo.name);
        if (outra && !confirmouMatricula) {
            confirmouMatricula = true;
            return avisar('alerta', `O arquivo ${arquivo.name} parece ser da aeronave ${outra}, mas você escolheu a ${select.selectedOptions[0].text}. Confira antes de comparar.`);
        }

        const pedido = ++pedidoAtual;
        const botao = el('conf-comparar');
        const dados = new FormData();
        dados.append('aeronave_id', select.value);
        dados.append('file', arquivo);
        botao.disabled = true;
        botao.textContent = 'Comparando...';
        try {
            // @ts-ignore
            const resposta = await apiFetch(comOficinaDoSeletor('/equipamentos/inventario/conferencia-siloms', 'GET'), { method: 'POST', body: dados });
            if (pedido !== pedidoAtual) return undefined;
            mostrarResultado(resposta, arquivo.name);
        } catch (err) {
            if (pedido === pedidoAtual) {
                avisar('erro', err instanceof Error ? err.message : 'Não foi possível comparar a planilha.');
            }
        } finally {
            botao.disabled = false;
            if (botao.textContent === 'Comparando...') botao.textContent = 'Comparar';
        }
        return undefined;
    }

    /**
     * @param {Conferencia} c
     * @param {string} arquivo
     */
    function mostrarResultado(c, arquivo) {
        conferencia = c;
        filtro = 'TODAS';
        const agora = new Date().toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
        el('conf-matricula').textContent = c.matricula;
        el('conf-origem').textContent = `Planilha ${arquivo}, comparada em ${agora}. Nada foi alterado no SAA29.`;
        el('conf-frase').textContent = resumir(c);
        desenharFiltros(c);
        desenharFolha(c, arquivo, agora);
        mostrarPasso('resultado');
        desenharTabela(c);
    }

    el('btn-conferir-siloms')?.addEventListener('click', abrir);
    el('conf-outra').addEventListener('click', abrir);
    el('conf-passo-arquivo').addEventListener('submit', comparar);
    el('conf-arquivo').addEventListener('change', limparAviso);
    el('conf-aeronave').addEventListener('change', limparAviso);
    el('conf-imprimir').addEventListener('click', () => { if (conferencia) window.print(); });
    document.querySelectorAll('[data-conf-fechar]').forEach((b) => b.addEventListener('click', () => janela.close()));
    janela.addEventListener('close', () => {
        pedidoAtual += 1;
        conferencia = null;
        document.documentElement.classList.remove('conf-impressao');
    });
})();
