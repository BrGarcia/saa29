// app/web/static/js/mobile/manuais_mobile.js
// Manuais do sistema ATA da pane: procedimentos do FIM e capítulo do sistema
// em cada manual (LC-122). Tudo abre em outra aba, para a pane continuar onde estava.
// O texto vem dos PDFs, por isso entra sempre por textContent.

const semAcento = (texto) => texto.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase();

let ataDosManuais = null;

function linhaDeManual(titulo, texto, detalhe, url) {
    const linha = document.createElement(url ? 'a' : 'div');
    linha.className = 'mobile-manual';
    if (url) {
        linha.href = url;
        linha.target = '_blank';
        linha.rel = 'noopener';
    }
    const forte = document.createElement('strong');
    forte.textContent = titulo;
    linha.append(forte, texto);
    if (detalhe) {
        const pequeno = document.createElement('small');
        pequeno.textContent = detalhe;
        linha.append(pequeno);
    }
    return linha;
}

function recadoDeManual(texto) {
    const p = document.createElement('p');
    p.className = 'mobile-task-card-meta';
    p.style.padding = '0.5rem 0';
    p.textContent = texto;
    return p;
}

function mostrarTotalDeManuais(id, total) {
    const etiqueta = document.getElementById(id);
    etiqueta.hidden = !total;
    etiqueta.textContent = String(total);
}

/** Mostra o cartão só quando a pane tem sistema; recarregar a mesma pane não refaz a busca. */
function mostrarManuaisDaPane(sistema) {
    const cartao = document.getElementById('pane-manuais');
    if (!cartao) return;
    cartao.hidden = !sistema;
    if (!sistema || sistema.codigo === ataDosManuais) return;
    ataDosManuais = sistema.codigo;
    document.getElementById('pane-manuais-sistema').textContent = `${sistema.codigo} ${sistema.descricao}`;
    carregarFimDaPane(sistema.codigo);
    carregarPublicacoesDaPane(sistema.codigo);
}

async function carregarFimDaPane(ata) {
    const lista = document.getElementById('pane-fim-lista');
    const filtro = document.getElementById('pane-fim-filtro');
    lista.replaceChildren(recadoDeManual('Carregando...'));

    let resposta;
    try {
        resposta = await apiFetch(`/manuais/api/falhas?ata=${encodeURIComponent(ata)}`);
    } catch (err) {
        console.error('Erro ao carregar procedimentos do FIM:', err);
        lista.replaceChildren(recadoDeManual('Não foi possível carregar os procedimentos.'));
        return;
    }

    const procedimentos = resposta.procedimentos.map((p) => ({
        ...p, busca: semAcento([p.codigo, p.assunto, ...p.mensagens].join(' ')),
    }));
    mostrarTotalDeManuais('pane-fim-total', procedimentos.length);
    document.getElementById('pane-fim-busca').hidden = procedimentos.length < 6;
    if (!procedimentos.length) {
        lista.replaceChildren(recadoDeManual(resposta.disponivel
            ? 'O FIM não traz procedimento para este sistema.'
            : 'Os códigos de falha do FIM ainda não foram lidos.'));
        return;
    }

    function desenhar() {
        const palavras = semAcento(filtro.value).split(/\s+/).filter(Boolean);
        const achados = procedimentos.filter((p) => palavras.every((t) => p.busca.includes(t)));
        lista.replaceChildren(...achados.map((p) => {
            // Com filtro, primeiro as mensagens procuradas: a lista pode ter dezenas.
            const mensagens = palavras.length
                ? [...p.mensagens].sort((a, b) => Number(combina(b)) - Number(combina(a)))
                : p.mensagens;
            const resto = mensagens.length - 6;
            const detalhe = mensagens.slice(0, 6).join(', ') + (resto > 0 ? ` e mais ${resto}` : '');
            return linhaDeManual(p.codigo, p.url ? p.assunto : `${p.assunto} (sem PDF no acervo)`, detalhe, p.url);
        }));
        if (!achados.length) lista.replaceChildren(recadoDeManual('Nada com esse texto neste sistema.'));

        function combina(mensagem) {
            return palavras.every((t) => semAcento(mensagem).includes(t));
        }
    }
    filtro.addEventListener('input', desenhar);
    desenhar();
}

async function carregarPublicacoesDaPane(ata) {
    const lista = document.getElementById('pane-publicacoes-lista');
    lista.replaceChildren(recadoDeManual('Carregando...'));
    try {
        const manuais = await apiFetch(`/manuais/api/publicacoes?ata=${encodeURIComponent(ata)}`);
        mostrarTotalDeManuais('pane-publicacoes-total', manuais.length);
        lista.replaceChildren(...manuais.map((m) => linhaDeManual(
            m.sigla || 'Manual', m.descricao, m.documentos === 1 ? '1 documento' : `${m.documentos} documentos`, m.url)));
        if (!manuais.length) lista.replaceChildren(recadoDeManual('Nenhum manual do acervo tem este sistema.'));
    } catch (err) {
        console.error('Erro ao carregar publicações do sistema:', err);
        lista.replaceChildren(recadoDeManual('Não foi possível carregar as publicações.'));
    }
}
