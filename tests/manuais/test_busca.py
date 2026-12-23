"""Busca no acervo (RN-10): conversão da consulta, filtros, trechos e índice de texto."""

import shutil

import fabrica_pdf as f
import pytest

from app.modules.manuais import busca, indice, varredura

DOC_B1 = "MAN_B_0002/CHAPTER_05/DOC_B1.PDF"


@pytest.fixture()
def data(acervo, tmp_path):
    destino = tmp_path / "data"
    shutil.copytree(acervo, destino, copy_function=shutil.copy2)
    return destino


@pytest.fixture()
def index(tmp_path):
    return tmp_path / "index"


@pytest.fixture(scope="module")
def indexado(acervo, tmp_path_factory):
    """Acervo sintético com as duas etapas concluídas."""
    index = tmp_path_factory.mktemp("index-busca")
    varredura.varrer(acervo, index)
    return index


def _buscar(index, texto, **filtros):
    con = indice.conectar(index)
    try:
        return busca.buscar(con, texto, busca.Filtros(**filtros))
    finally:
        con.close()


# ----------------------------------------------------------------------------- RN-10


@pytest.mark.parametrize(
    ("texto", "fts"),
    [
        ("sangria do compressor", '"sangria"* "do" "compressor"*'),
        ("Válvula", '"Válvula"*'),
        ('"bleed air" valve', '"bleed air" "valve"*'),
        ("75-30-00", '"75 30 00"'),
        ("MS21042-3", '"MS21042 3"'),
        ("1.2/3", '"1 2 3"'),
        ("AND OR NOT NEAR", '"AND"* "OR" "NOT"* "NEAR"*'),
        ('aspas "abertas', '"aspas"* "abertas"*'),
        ("col:valor (x) a*b^c", '"col"* "valor"* "x" "a" "b" "c"'),
        ("75-30-00,", '"75 30 00"'),
        ("snake_case", '"snake"* "case"*'),
    ],
)
def test_rn10_conversao_segura(texto, fts):
    assert busca.converter(texto).fts == fts


@pytest.mark.parametrize("texto", ["", "   ", "(((", '"', "***", "- / .", '""'])
def test_e06_consulta_sem_nada_buscavel(texto):
    assert busca.converter(texto).fts is None


def test_e06_consulta_muito_longa_e_cortada():
    c = busca.converter("palavra " * 500)
    assert c.fts.count('"palavra"*') == busca.MAX_TERMOS


def test_destaque_no_pdf():
    assert busca.converter("75-30-00").frase and busca.converter("75-30-00").destaque == "75-30-00"
    c = busca.converter("sangria compressor")
    assert not c.frase and c.destaque == "sangria compressor"
    assert busca.fragmento(c, 3) == "#page=3&search=sangria%20compressor"
    assert busca.fragmento(busca.converter("75-30-00"), 2) == "#page=2&search=75-30-00&phrase=true"


def test_trecho_escapa_html():
    bruto = "a <b>&c " + busca._INICIO_MARCA + "termo" + busca._FIM_MARCA
    assert busca.trecho_html(bruto) == "a &lt;b&gt;&amp;c <mark>termo</mark>"


# ----------------------------------------------------------------------------- texto e blocos


def test_etapa2_grava_o_texto_de_cada_pagina(indexado):
    con = indice.conectar(indexado)
    try:
        d = con.execute(
            "SELECT id, paginas, tem_texto FROM documentos WHERE caminho = ?", (DOC_B1,)
        ).fetchone()
        numeros = [
            r[0]
            for r in con.execute(
                "SELECT numero FROM paginas WHERE documento_id = ? ORDER BY numero", (d["id"],)
            )
        ]
        corrompido = con.execute(
            "SELECT tem_texto, erro FROM documentos WHERE caminho LIKE '%CORROMPIDO%'"
        ).fetchone()
    finally:
        con.close()
    assert d["paginas"] == 5 and d["tem_texto"] == 1 and numeros == [1, 2, 3, 4, 5]
    assert corrompido["erro"] and corrompido["tem_texto"] == 0  # E-02


def test_f40_acentos_e_maiusculas_indiferentes(indexado):
    # o título do auxiliar é "Documento sintético B1"; o texto do PDF não tem acento
    assert _buscar(indexado, "SINTÉTICO b1").total_documentos == 1
    assert _buscar(indexado, "TEXTO SINTÉTICO").total_paginas > 0


def test_f40_prefixo(indexado):
    assert _buscar(indexado, "marcad").total_paginas == _buscar(indexado, "marcador").total_paginas


def test_f41_documentos_por_titulo_codigo_e_arquivo(indexado):
    assert [o.caminho for o in _buscar(indexado, "documento sintético b1").documentos] == [DOC_B1]
    por_codigo = _buscar(indexado, "76-12-51").documentos  # código no nome do arquivo
    assert [o.caminho for o in por_codigo] == [f"{f.SEM_TIPO}/PASTA/SEM_AUXILIAR_76-12-51.PDF"]
    assert [o.caminho for o in _buscar(indexado, "DOC_B2").documentos] == [
        "MAN_B_0002/CHAPTER_05/DOC_B2.PDF"
    ]


def test_f42_filtro_por_colecao_e_por_manual(indexado):  # CA-14
    tudo = _buscar(indexado, "texto sintetico")
    assert {o.colecao for o in tudo.paginas} == {"manutencao", "operacional", "boletins"}
    so_op = _buscar(indexado, "texto sintetico", colecao="operacional")
    assert so_op.paginas and {o.colecao for o in so_op.paginas} == {"operacional"}
    so_cmm = _buscar(indexado, "texto sintetico", manual=f.CMM)
    assert so_cmm.paginas and {o.manual for o in so_cmm.paginas} == {f.CMM}
    cap = _buscar(indexado, "texto sintetico", manual=f.CMM, capitulo="CMM_Y/010_PARTE")
    assert cap.paginas and all("/CMM_Y/010_PARTE/" in o.caminho for o in cap.paginas)


# ----------------------------------------------------------------------------- API e tela


# ----------------------------------------------------------------------------- E-21


# ----------------------------------------------------------------------------- RN-09 e texto


def test_rn09_documento_removido_sai_da_busca(data, index):
    varredura.varrer(data, index)
    assert _buscar(index, "documento b1").total_paginas == 5
    (data / DOC_B1).unlink()
    varredura.varrer(data, index)
    r = _buscar(index, "documento b1")
    assert r.total_paginas == 0 and r.total_documentos == 0


# ----------------------------------------------------------------------------- status


# ----------------------------------------------------------------------------- F-17 no navegador


# ----------------------------------------------------------------------------- CA-15


def test_f40_no_texto_com_pagina_e_trecho_marcado(indexado):
    r = _buscar(indexado, "marcador documento b1-4")
    assert [(o.caminho, o.pagina) for o in r.paginas] == [(DOC_B1, 4)]
    assert "<mark>marcador</mark>" in r.paginas[0].trecho_html
    assert r.paginas[0].capitulo == "05 - Outro capítulo"


def test_paginacao(indexado):
    con = indice.conectar(indexado)
    try:
        todas = busca.buscar(con, "texto sintetico", limite=100).paginas
        p1 = busca.buscar(con, "texto sintetico", limite=5).paginas
        p2 = busca.buscar(con, "texto sintetico", limite=5, inicio=5).paginas
    finally:
        con.close()
    assert len(todas) > 10
    assert [(o.caminho, o.pagina) for o in p1 + p2] == [(o.caminho, o.pagina) for o in todas[:10]]


def test_rn09_documento_alterado_tem_o_texto_relido(data, index):
    varredura.varrer(data, index)
    assert _buscar(index, "trocado").total_paginas == 0
    alvo = data / DOC_B1
    f.criar_pdf(alvo, 2, "Trocado")
    varredura.varrer(data, index)
    r = _buscar(index, "trocado")
    assert [(o.caminho, o.pagina) for o in r.paginas] == [(DOC_B1, 1), (DOC_B1, 2)]
    assert _buscar(index, "documento b1-5").total_paginas == 0  # o texto antigo saiu
