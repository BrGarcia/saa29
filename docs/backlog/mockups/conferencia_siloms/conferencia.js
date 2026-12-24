// Mockup da Conferência com SILOMS. O conteúdo do arquivo escolhido NÃO é lido:
// os resultados são fictícios e servem só para mostrar a tela.
'use strict';

const AERONAVES = ['5902', '5905', '5906', '5912', '5914', '5919'];

// loc, posição, P/N, S/N no SAA29, S/N no SILOMS, resultado (padrão: igual), detalhe
const POSICOES = [
    ['1P', 'AMPMIC-1P', '263-000', '1442', '1442'],
    ['1P', 'ASP-1P', '343-001', '1310', '1310'],
    ['1P', 'CHVC', 'VEC00054', '7081', '7081'],
    ['1P', 'CMFD1', 'MB387B-01', '9375', '9375'],
    ['1P', 'CMFD2', 'MB387B-01', '9335', '9351', 'diferente', 'Verificar a plaqueta na aeronave.'],
    ['1P', 'DVR', 'MB211E-01', '5120', '', 'nao-localizado', 'A planilha traz um P/N parecido: MB211E-03.'],
    ['1P', 'GPS', '066-04031-1622', '6604', '6604'],
    ['1P', 'PA CONTROL', '449300-02-01', '4218', '4218'],
    ['1P', 'PDU', '4455-1000-01', '3307', '3307'],
    ['1P', 'PIC/NAV', '314-04895-401', '8816', '8816'],
    ['1P', 'STICKGRIP-1P', '733-0402', '7343', '7343'],
    ['1P', 'UFCP', '4456-1000-01', '2750', '2750'],
    ['2P', 'AMPMIC-2P', '263-000', '1416', '1416'],
    ['2P', 'ASP-2P', '343-001', '1286', '1286'],
    ['2P', 'CMFD3', 'MB387B-01', '9296', '9296'],
    ['2P', 'CMFD4', 'MB387B-01', '', '9410', 'diferente', 'Sem S/N no SAA29.'],
    ['2P', 'PSU', '4458-1000-00', '6032', '6032'],
    ['2P', 'STICKGRIP-2P', '733-0402', '7205', '', 'diferente', 'Sem S/N no SILOMS.'],
    ['CEI', 'ADF', '622-7382-101', '3819', '', 'nao-localizado', 'O P/N está na planilha com outra posição: CEL. No SAA29 é TEC.'],
    ['CEI', 'AFDC', '449100-02-01', '4107', '4107'],
    ['CEI', 'ARTU', '251-118-012-012', '2566', '2566'],
    ['CEI', 'DME', '622-7309-101', '3902', '3902'],
    ['CEI', 'EGIR', '34200802-80RB', '8023', '8023'],
    ['CEI', 'MDP1', 'MA902B-01', '5511', '5511'],
    ['CEI', 'MDP2', 'MA902B-01', '5538', '5538'],
    ['CEI', 'STORMSCOPE', '78-8060-6086-5', '6117', '6117'],
    ['CEI', 'TDR', '622-9352-004', '3645', '3645'],
    ['CEI', 'VOR', '622-7194-201', '3718', '3718'],
    ['CEI', 'VUHF1', '6110.3001.12', '700049', '700094', 'diferente', 'Verificar a plaqueta na aeronave.'],
    ['CEI', 'VUHF2', '6106.7006.12', '700074', '700074'],
    ['CES', 'BEACON', 'DK120', '1290', '', 'nao-comparado', 'Tem controle próprio, fora da planilha.'],
    ['CES', 'ELT', '453-5000-710', '4530', '', 'nao-localizado', 'O P/N não aparece na planilha.'],
    ['CES', 'VADR', '174521-10-01', '1745', '1745'],
].map(([loc, posicao, pn, saa29, siloms, resultado = 'igual', detalhe = '']) =>
    ({ loc, posicao, pn, saa29, siloms, resultado, detalhe }));

// A ordem define a prioridade na tabela
const RESULTADOS = {
    'diferente': 'SN diferente',
    'nao-localizado': 'Não localizado',
    'nao-comparado': 'Não comparado',
    'igual': 'Igual',
};
const ORDEM = Object.keys(RESULTADOS);
// Filtros da tela. "Não comparado" não tem filtro: aparece só em "Todas"
const FILTROS = [['diferente', 'SN Diferentes'], ['nao-localizado', 'Não localizado'], ['igual', 'Igual']];

const $ = (id) => document.getElementById(id);
const janela = $('conferencia');
let linhas = [];
let filtro = 'todas';
let confirmouMatricula = false;

function celula(texto, classe, rotulo) {
    const td = document.createElement('td');
    if (classe) td.className = classe;
    if (rotulo) td.dataset.rotulo = rotulo;
    td.append(texto);
    return td;
}

function serie(valor) {
    const span = document.createElement('span');
    span.textContent = valor || '—';
    if (!valor) span.className = 'vazio';
    return span;
}

const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
const contar = (tipo) => linhas.filter((l) => l.resultado === tipo).length;

function frase() {
    const div = contar('diferente');
    const nao = contar('nao-localizado');
    const inicio = div ? plural(div, 'SN diferente', 'SN diferentes') : 'Nenhum SN diferente';
    const meio = nao ? ` e ${plural(nao, 'posição não localizada', 'posições não localizadas')} na planilha` : '';
    return `${inicio}${meio}, em ${linhas.length} posições.`;
}

function desenharFiltros() {
    const opcoes = [['todas', 'Todas', linhas.length], ...FILTROS.map(([r, nome]) => [r, nome, contar(r)])];
    $('res-filtros').replaceChildren(...opcoes.map(([chave, nome, n]) => {
        const botao = document.createElement('button');
        const numero = document.createElement('b');
        numero.textContent = n;
        botao.type = 'button';
        botao.setAttribute('aria-pressed', String(filtro === chave));
        botao.append(`${nome} `, numero);
        botao.addEventListener('click', () => {
            filtro = chave;
            desenharFiltros();
            desenharTabela();
            $('res-filtros').querySelector('[aria-pressed="true"]').focus();
        });
        return botao;
    }));
}

function desenharTabela() {
    const visiveis = linhas
        .filter((l) => filtro === 'todas' || l.resultado === filtro)
        .sort((a, b) => ORDEM.indexOf(a.resultado) - ORDEM.indexOf(b.resultado));
    $('res-corpo').replaceChildren(...visiveis.map((l) => {
        const tr = document.createElement('tr');
        tr.className = `r-${l.resultado}`;
        const resultado = document.createElement('span');
        resultado.className = 'resultado';
        resultado.textContent = RESULTADOS[l.resultado];
        const final = celula(resultado, 'c-resultado');
        if (l.detalhe) {
            const detalhe = document.createElement('span');
            detalhe.className = 'detalhe';
            detalhe.textContent = l.detalhe;
            final.append(detalhe);
        }
        tr.append(
            celula(l.loc, 'c-loc'), celula(l.posicao, 'posicao'), celula(l.pn, 'c-pn sn'),
            celula(serie(l.saa29), 'sn sn-saa29', 'SAA29'), celula(serie(l.siloms), 'sn sn-siloms', 'SILOMS'), final,
        );
        return tr;
    }));
}

function desenharFolha(matricula, arquivo, agora) {
    $('folha-matricula').textContent = matricula;
    $('folha-arquivo').textContent = arquivo;
    $('folha-data').textContent = agora;
    $('folha-frase').textContent = frase();
    // Na folha, a ordem é a da aeronave, para facilitar a conferência física
    $('folha-corpo').replaceChildren(...linhas.map((l) => {
        const tr = document.createElement('tr');
        if (!['igual', 'nao-comparado'].includes(l.resultado)) tr.className = 'marcada';
        tr.append(...[l.loc, l.posicao, l.pn, l.saa29 || '—', l.siloms || '—', RESULTADOS[l.resultado], ''].map((t) => celula(t)));
        return tr;
    }));
}

function mostrarPasso(passo) {
    $('passo-arquivo').hidden = passo !== 'arquivo';
    $('passo-resultado').hidden = passo !== 'resultado';
    janela.classList.toggle('larga', passo === 'resultado');
    if (!janela.open) janela.showModal();
}

function avisar(tipo, texto) {
    const aviso = $('conf-aviso');
    aviso.hidden = !texto;
    aviso.className = `conf-aviso ${tipo}`;
    aviso.textContent = texto || '';
    $('btn-comparar').textContent = tipo === 'alerta' ? 'Comparar mesmo assim' : 'Comparar';
}

function abrirArquivo() {
    confirmouMatricula = false;
    avisar('', '');
    $('conf-aeronave').value = $('inv-aeronave').value;
    $('conf-arquivo').value = '';
    mostrarPasso('arquivo');
}

function mostrarResultado(matricula, arquivo, semDivergencia = false) {
    linhas = POSICOES.map((l) => (semDivergencia && l.resultado !== 'nao-comparado'
        ? { ...l, saa29: l.saa29 || l.siloms, siloms: l.saa29 || l.siloms, resultado: 'igual', detalhe: '' }
        : { ...l }));
    filtro = 'todas';
    const agora = new Date().toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
    $('res-matricula').textContent = matricula;
    $('res-origem').textContent = `Planilha ${arquivo}, comparada em ${agora}. Nada foi alterado no SAA29.`;
    $('res-frase').textContent = frase();
    desenharFiltros();
    desenharTabela();
    desenharFolha(matricula, arquivo, agora);
    mostrarPasso('resultado');
}

const avisoMatricula = (arquivo, outra, escolhida) =>
    `O arquivo ${arquivo} parece ser da aeronave ${outra}, mas você escolheu a ${escolhida}. Confira antes de comparar.`;
const AVISO_INVALIDO = 'Não foi possível ler o arquivo. Envie a planilha baixada do SILOMS, no formato .xlsx.';

$('passo-arquivo').addEventListener('submit', (evento) => {
    evento.preventDefault();
    const arquivo = $('conf-arquivo').files[0];
    const matricula = $('conf-aeronave').value;
    if (!matricula) return avisar('erro', 'Escolha a aeronave.');
    if (!arquivo) return avisar('erro', 'Escolha a planilha do SILOMS.');
    if (!arquivo.name.toLowerCase().endsWith('.xlsx')) return avisar('erro', AVISO_INVALIDO);
    const noNome = arquivo.name.match(/\d{4}/);
    if (noNome && noNome[0] !== matricula && !confirmouMatricula) {
        confirmouMatricula = true;
        return avisar('alerta', avisoMatricula(arquivo.name, noNome[0], matricula));
    }
    return mostrarResultado(matricula, arquivo.name);
});

for (const id of ['conf-arquivo', 'conf-aeronave']) {
    $(id).addEventListener('change', () => { confirmouMatricula = false; avisar('', ''); });
}
$('abrir-conferencia').addEventListener('click', abrirArquivo);
$('btn-outro').addEventListener('click', abrirArquivo);
$('btn-imprimir').addEventListener('click', () => window.print());
document.querySelectorAll('[data-fechar]').forEach((b) => b.addEventListener('click', () => janela.close()));
$('trocar-tema').addEventListener('click', () => {
    const raiz = document.documentElement;
    raiz.dataset.theme = raiz.dataset.theme === 'dark' ? 'light' : 'dark';
});

// Tela de fundo
function opcoes(select) {
    select.replaceChildren(new Option('Selecione uma aeronave...', ''), ...AERONAVES.map((m) => new Option(m, m)));
    select.value = '5906';
}
opcoes($('inv-aeronave'));
opcoes($('conf-aeronave'));

function desenharInventario() {
    const termo = $('inv-filtro').value.trim().toLowerCase();
    $('inv-corpo').replaceChildren(...POSICOES.filter((l) => l.posicao.toLowerCase().includes(termo)).map((l) => {
        const tr = document.createElement('tr');
        tr.append(celula(l.loc), celula(l.posicao), celula(l.pn, 'sn'), celula(l.saa29 || 'DESINSTALADO', l.saa29 ? 'sn' : 'vazio'));
        return tr;
    }));
}
$('inv-filtro').addEventListener('input', desenharInventario);
desenharInventario();

// Atalhos da faixa do mockup
function simularArquivo(nome) {
    const transferencia = new DataTransfer();
    transferencia.items.add(new File([''], nome));
    $('conf-arquivo').files = transferencia.files;
    $('passo-arquivo').requestSubmit();
}
function irPara() {
    const estado = location.hash.slice(1);
    if (janela.open) janela.close();
    if (estado === 'arquivo') abrirArquivo();
    if (estado === 'resultado') mostrarResultado('5906', '5906.xlsx');
    if (estado === 'igual') mostrarResultado('5906', '5906.xlsx', true);
    if (estado === 'outra') { $('inv-aeronave').value = '5906'; abrirArquivo(); simularArquivo('5919.xlsx'); }
    if (estado === 'invalido') { $('inv-aeronave').value = '5906'; abrirArquivo(); simularArquivo('inventario.pdf'); }
}
janela.addEventListener('close', () => { if (location.hash && location.hash !== '#tela') history.replaceState(null, '', '#tela'); });
window.addEventListener('hashchange', irPara);
irPara();
