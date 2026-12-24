"""A fábrica reproduz a estrutura medida no acervo — e nada além de conteúdo sintético."""

import fabrica_pdf as f
import pikepdf
import pytest


def test_acervo_tem_os_documentos_esperados(acervo):
    for rel in (f.DOC_A, f.DOC_B, f.DOC_B2, f.DOC_ESPACO, f.DOC_CORROMPIDO):
        assert (acervo / rel).is_file(), rel
    assert (acervo / f.DOC_A).with_suffix(".xml").is_file()
    assert (acervo / f.DOC_ESPACO).with_suffix(".title").is_file()
    assert (acervo / "MAN_A_0001/ADM_MAN_A_0001_PUB.xml").is_file()
    assert (acervo / "manual_type.xml").is_file()


def test_links_tem_as_formas_do_acervo(acervo):
    with pikepdf.open(acervo / f.DOC_A) as doc:
        acoes = [nota.A for nota in doc.pages[0].obj.Annots]
        tipos = [str(a.S) for a in acoes]
        em_dicionario = [a for a in acoes if isinstance(a.get("/F"), pikepdf.Dictionary)]
    assert len(tipos) == len(f.ROTULOS)
    assert [tipos.count(t) for t in ("/GoToR", "/Launch", "/GoTo", "/URI")] == [12, 1, 1, 1]
    assert len(em_dicionario) == 12  # /F em dicionário de arquivo


def test_destinos_nos_dois_formatos_de_separador(acervo):
    with pikepdf.open(acervo / f.DOC_B) as doc:
        nomes = {bytes(n) for n in doc.Root.Names.Dests.Names if isinstance(n, pikepdf.String)}
    assert {b"REF-0001", b"SEC-ALFA", b"SEC\x19BETA"} <= nomes


def test_arquivo_corrompido_nao_abre(acervo):
    with pytest.raises(pikepdf.PdfError):
        pikepdf.open(acervo / f.DOC_CORROMPIDO)


def test_hash_do_auxiliar_confere_e_o_divergente_diverge(acervo):
    assert f.md5(acervo / f.DOC_A) in (acervo / f.DOC_A).with_suffix(".xml").read_text("utf-8")
    assert f.md5(acervo / f.DOC_B2) not in (acervo / f.DOC_B2).with_suffix(".xml").read_text(
        "utf-8"
    )


def test_midia_legada_tem_as_tres_geracoes(midia):
    assert (midia / "Program/Data/Data-ALX/Data/MAN_X_1111/ADM_MAN_X_1111_PUB.xml").is_file()
    assert (midia / "Program/Data/MAN_X_1111").is_dir()
    assert (midia / "Program_Operational/Data/BO_314PT_0000").is_dir()
    assert (midia / "Program_Operational/version/1BS_ALX_0000.txt").is_file()
