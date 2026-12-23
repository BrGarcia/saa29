"""Varredura, etapa 1 (catálogo): RN-01, RN-09, F-50, E-02 a E-05, E-12, E-15."""

import os
import shutil
import threading

import fabrica_pdf as f
import pytest

from app.modules.manuais import indice, varredura
from app.modules.manuais.config import Categorias


@pytest.fixture()
def data(acervo, tmp_path):
    """Cópia gravável do acervo sintético, para simular quem copia e apaga pastas."""
    destino = tmp_path / "data"
    shutil.copytree(acervo, destino, copy_function=shutil.copy2)
    return destino


@pytest.fixture()
def index(tmp_path):
    return tmp_path / "index"


def varrer(data, index):
    return varredura.varrer_catalogo(data, index)


def consulta(index, sql, *args):
    con = indice.conectar(index)
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


def caminhos(index):
    return {r[0] for r in consulta(index, "SELECT caminho FROM documentos")}


# ------------------------------------------------------------------ RN-01


def test_rn01_documento_e_todo_pdf_e_so_ele(data, index):
    r = varrer(data, index)
    esperados = {
        p.relative_to(data).as_posix()
        for p in data.rglob("*")
        if p.suffix.lower() == ".pdf" and not p.name.startswith(".")
    }
    assert caminhos(index) == esperados
    assert r.documentos == len(esperados) and r.novos == len(esperados) and r.erros == []
    assert not any("._" in c or c.endswith((".ini", ".gen", ".xml")) for c in caminhos(index))


def test_rn01_manuais_sao_as_pastas_da_raiz_com_pdf(data, index):
    varrer(data, index)
    pastas = {r[0] for r in consulta(index, "SELECT pasta FROM manuais")}
    assert pastas == {
        "MAN_A_0001",
        "MAN_B_0002",
        f.CMM,
        f.BOLETINS,
        f.SEM_TIPO,
        indice.PASTA_AVULSOS,
    }  # sem version/, sem Vazio_0004 (não tem PDF)


def test_e05_pdf_solto_na_raiz_vira_documentos_avulsos(data, index):
    varrer(data, index)
    linha = consulta(
        index,
        "SELECT m.pasta, m.descricao, d.capitulo_id FROM documentos d "
        "JOIN manuais m ON m.id = d.manual_id WHERE d.caminho = ?",
        f.AVULSO,
    )
    assert [tuple(x) for x in linha] == [(indice.PASTA_AVULSOS, "Documentos avulsos", None)]


def test_e04_manual_sem_entrada_nos_xml_da_raiz(data, index):
    varrer(data, index)
    con = indice.conectar(index)
    m = indice.manual(con, Categorias.carregar(), f.SEM_TIPO)
    assert (m.descricao, m.categoria.nome, m.colecao) == (f.SEM_TIPO, "Outros", "manutencao")
    assert (m.revisao.data, m.revisao.aprox) == ("2014-04-03", True)  # RN-06, nível 3


def test_e02_pdf_corrompido_entra_no_catalogo(data, index):
    """A etapa 1 não abre PDF: o corrompido aparece na lista; o erro é da etapa 2."""
    varrer(data, index)
    assert f.DOC_CORROMPIDO in caminhos(index)


def test_capitulos_aninhados_ordenados_e_com_nome(data, index):
    varrer(data, index)
    con = indice.conectar(index)
    m = indice.manual(con, Categorias.carregar(), f.CMM)
    topo = indice.capitulos(con, m.id)
    assert [(c.caminho, c.rotulo, c.documentos) for c in topo] == [
        ("CMM_Y", f.NOME_CORROMPIDO, 8)  # RN-05: acentuação desfeita; conta os subcapítulos
    ]
    filhos = indice.capitulos(con, m.id, "CMM_Y")
    assert [c.caminho for c in filhos] == list(f.CAP_ORDEM)
    assert [c.rotulo for c in filhos][:3] == ["010 - Primeira parte", "020_PARTE", "Capítulo 2"]
    parte = indice.capitulo(con, m.id, "CMM_Y/010_PARTE")
    assert [d.nome for d in indice.documentos(con, m.id, parte.id)] == list(f.DOC_ORDEM)
    assert indice.capitulos(con, m.id, "CMM_Y/010_PARTE") == []


# ------------------------------------------------------------------ RN-09


def test_rn09_sem_mudanca_nada_e_relido(data, index):
    varrer(data, index)
    r = varrer(data, index)
    assert (r.novos, r.alterados, r.removidos) == (0, 0, 0)
    assert r.manuais_novos == r.manuais_removidos == r.revisoes_mudadas == []


def test_rn09_arquivo_alterado_volta_para_a_etapa_2(data, index):
    varrer(data, index)
    con = indice.conectar(index)
    with con:
        con.execute("UPDATE documentos SET indexado = 1, paginas = 3 WHERE caminho = ?", (f.DOC_A,))
    (data / f.DOC_A).with_suffix(".xml").write_text(
        (data / f.DOC_A).with_suffix(".xml").read_text("utf-8").replace("sintético A1", "novo"),
        encoding="utf-8",
    )
    os.utime(data / f.DOC_A, (2e9, 2e9))
    r = varrer(data, index)
    assert (r.novos, r.alterados, r.removidos) == (0, 1, 0)
    linha = consulta(
        index, "SELECT titulo, indexado, paginas FROM documentos WHERE caminho = ?", f.DOC_A
    )[0]
    assert tuple(linha) == ("Documento novo", 0, None)


def test_rn09_arquivo_que_sumiu_sai_com_paginas_e_links(data, index):
    varrer(data, index)
    con = indice.conectar(index)
    (id_b,) = con.execute("SELECT id FROM documentos WHERE caminho = ?", (f.DOC_B,)).fetchone()
    (id_a,) = con.execute("SELECT id FROM documentos WHERE caminho = ?", (f.DOC_A,)).fetchone()
    with con:  # o que a etapa 2 teria gravado
        cur = con.execute(
            "INSERT INTO paginas (documento_id, numero, texto) VALUES (?, 1, 'texto')", (id_b,)
        )
        con.execute("INSERT INTO paginas_fts (rowid, texto) VALUES (?, 'texto')", (cur.lastrowid,))
        con.execute(
            "INSERT INTO links (origem_id, origem_pagina, alvo_caminho, alvo_id, resolucao) "
            "VALUES (?, 1, ?, ?, 'exato')",
            (id_a, f.DOC_B, id_b),
        )
        con.execute(
            "INSERT INTO destinos (documento_id, nome, pagina, resolucao) VALUES (?, 'X', 1, 'exato')",
            (id_b,),
        )
    (data / f.DOC_B).unlink()
    r = varrer(data, index)
    assert r.removidos == 1 and f.DOC_B not in caminhos(index)
    assert consulta(index, "SELECT COUNT(*) FROM paginas")[0][0] == 0
    assert (
        consulta(index, "SELECT COUNT(*) FROM paginas_fts WHERE paginas_fts MATCH 'texto'")[0][0]
        == 0
    )
    assert consulta(index, "SELECT COUNT(*) FROM destinos")[0][0] == 0
    assert tuple(consulta(index, "SELECT alvo_id, resolucao FROM links")[0]) == (None, "ausente")


def test_ca02_manual_copiado_aparece_e_removido_sai(data, index):
    varrer(data, index)
    shutil.copytree(data / "MAN_B_0002", data / "MAN_B_0005")
    r = varrer(data, index)
    assert r.manuais_novos == ["MAN_B_0005"] and r.novos == 3
    shutil.rmtree(data / "MAN_A_0001")
    r = varrer(data, index)
    assert r.manuais_removidos == ["MAN_A_0001"] and r.removidos == 2
    assert not any(c.startswith("MAN_A_0001/") for c in caminhos(index))
    assert consulta(index, "SELECT COUNT(*) FROM manuais WHERE pasta = 'MAN_A_0001'")[0][0] == 0


def test_rn09_revisao_trocada_e_relatada(data, index):
    varrer(data, index)
    f.pub_xml(data / "MAN_A_0001", 4, "20210305")
    r = varrer(data, index)
    assert r.revisoes_mudadas == [("MAN_A_0001", "TSN 3 · 02/01/2020", "TSN 4 · 05/03/2021")]


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="permissão de pasta POSIX")
def test_pasta_ilegivel_e_registrada_e_nao_apaga_o_que_ja_estava(data, index):
    varrer(data, index)
    cap = data / "MAN_B_0002" / "CHAPTER_05"
    cap.chmod(0)
    try:
        r = varrer(data, index)
    finally:
        cap.chmod(0o755)
    assert r.erros and "CHAPTER_05" in r.erros[0]
    assert r.removidos == 0 and f.DOC_B in caminhos(index)


# ------------------------------------------------------------------ E-12, E-15, índice


def test_e12_data_vazio_e_indice_inexistente(tmp_path):
    (tmp_path / "vazio").mkdir()
    r = varredura.varrer_catalogo(tmp_path / "vazio", tmp_path / "nao" / "existe")
    assert (r.manuais, r.documentos, r.erros) == (0, 0, [])
    assert (tmp_path / "nao" / "existe" / indice.ARQUIVO).is_file()


def test_indice_apagado_e_refeito(data, index):
    varrer(data, index)
    antes = caminhos(index)
    shutil.rmtree(index)
    r = varrer(data, index)
    assert caminhos(index) == antes and r.novos == len(antes)


def test_indice_de_outro_acervo_e_refeito(data, index, tmp_path):
    varrer(data, index)
    outro = tmp_path / "outro"
    f.criar_pdf(outro / "X_0001" / "C" / "UM.PDF", 1, "Um")
    r = varrer(outro, index)
    assert caminhos(index) == {"X_0001/C/UM.PDF"} and r.removidos == 0


def test_indice_nunca_dentro_de_data(data):
    with pytest.raises(indice.ErroDeIndice):
        varrer(data, data / "index")
    assert not (data / "index").exists()


def test_e15_duas_varreduras_nunca_ao_mesmo_tempo(data, index):
    trava = varredura._trava(index)
    trava.acquire()
    try:
        with pytest.raises(varredura.VarreduraEmCurso):
            varrer(data, index)
    finally:
        trava.release()
    assert varrer(data, index).documentos > 0


def test_leitura_durante_a_varredura_ve_o_catalogo_inteiro(data, index):
    """Uma transação só: quem lê enquanto a varredura grava vê o antes ou o depois."""
    varrer(data, index)
    total = len(caminhos(index))
    shutil.copytree(data / "MAN_B_0002", data / "MAN_B_0005")
    vistos, parar = set(), threading.Event()

    def ler():
        while not parar.is_set():
            vistos.add(consulta(index, "SELECT COUNT(*) FROM documentos")[0][0])

    leitor = threading.Thread(target=ler)
    leitor.start()
    try:
        varrer(data, index)
    finally:
        parar.set()
        leitor.join()
    assert vistos <= {total, total + 3}


def test_rn01_varredura_nao_escreve_em_data(data, index):  # CA-16
    def fotografia():
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(data.rglob("*"))}

    antes = fotografia()
    varrer(data, index)
    varrer(data, index)
    assert fotografia() == antes


def test_e15_entre_as_etapas_nao_fica_ociosa_nem_comeca_outra(acervo, tmp_path):
    """Entre a etapa 1 e a 2 a trava continua presa: /api/status não vê a varredura "acabar"
    no meio, e um segundo "Verificar acervo" nesse instante não dispara outra."""
    import threading

    index = tmp_path / "index"
    visto = {}
    terminou = threading.Event()

    def no_intervalo(_cat):
        visto["estado"] = varredura.andamento(index).estado
        visto["segunda"] = varredura.varrer_em_fundo(acervo, index, None, threading.Event())

    fio = varredura.varrer_em_fundo(
        acervo, index, None, threading.Event(), no_intervalo, lambda _r: terminou.set()
    )
    assert fio is not None
    fio.join(timeout=60)
    assert terminou.is_set()
    assert visto == {"estado": "indice", "segunda": None}
    assert varredura.andamento(index).estado == "ociosa"
    assert not varredura._trava(index.resolve()).locked()
