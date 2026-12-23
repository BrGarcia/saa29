"""A pasta escolhida no navegador: formatos aceitos e caminhos que não podem ser gravados."""

from pathlib import Path

import fabrica_pdf as f
import pytest

from app.modules.manuais import catalogo, origem


def ler(pasta: Path, conhecidos=()):
    arquivos = [
        (p.relative_to(pasta.parent).as_posix(), p) for p in sorted(pasta.rglob("*")) if p.is_file()
    ]
    lista = [(c, p.stat().st_size, p.stat().st_mtime) for c, p in arquivos]
    textos = {
        i: p.read_bytes() for i, (c, p) in enumerate(arquivos) if origem.precisa_do_conteudo(c)
    }
    return origem.ler(lista, textos, conhecidos), arquivos


def test_midia_original_usa_a_geracao_mais_nova_inteira(midia):
    o, arquivos = ler(midia)
    assert {n: x.revisao.rotulo for n, x in o.fontes.items()}["VOO_OP_0001"] == "TSN 3"
    x = o.fontes["MAN_X_1111"]
    assert sum(c.endswith(".PDF") for c in x.arquivos) == 3 and x.revisao.data == "2020-01-02"
    # nada misturado: todo arquivo vem da mesma geração
    origens = {arquivos[a.indice][0].split("/MAN_X_1111/")[0] for a in x.arquivos.values()}
    assert len(origens) == 1 and next(iter(origens)).endswith("Program/Data/Data-ALX/Data")
    # o mesmo manual com outro nome conta uma vez só
    assert "BO_314PT" in o.fontes and "BO_314PT_0000" not in o.fontes
    assert set(o.raiz) >= {"manual_type.xml", "manual_details.xml"}


def test_revisao_vem_do_version_quando_o_manual_nao_a_traz(midia):
    o, _ = ler(midia)
    x = o.fontes["1BS_ALX_0000"]
    assert x.version_txt is not None and x.revisao.data and not x.revisao.aprox


def test_acervo_inteiro_e_uma_subpasta_so(acervo):
    o, _ = ler(acervo)
    assert set(o.fontes) == {"MAN_A_0001", "MAN_B_0002", f.CMM, f.BOLETINS, f.SEM_TIPO}
    um, _ = ler(acervo / "MAN_A_0001")
    assert set(um.fontes) == {"MAN_A_0001"}
    assert "CHAPTER_01/DOC_A1.PDF" in um.fontes["MAN_A_0001"].arquivos


def test_manual_sem_marca_so_entra_se_ja_existir_no_acervo(acervo):
    with pytest.raises(origem.OrigemInvalida):
        ler(acervo / f.SEM_TIPO)
    assert set(ler(acervo / f.SEM_TIPO, [f.SEM_TIPO.lower()])[0].fontes) == {f.SEM_TIPO}


def test_arquivos_ocultos_ficam_de_fora():
    lista = [
        ("M_0001/ADM_M_0001_PUB.xml", 3, 0), ("M_0001/C/A.PDF", 9, 0), ("M_0001/C/._A.PDF", 9, 0),
        ("M_0001/C/Thumbs.db", 9, 0), ("M_0001/.git/x", 9, 0),
    ]  # fmt: skip
    o = origem.ler(lista, {}, [])
    assert set(o.fontes["M_0001"].arquivos) == {"ADM_M_0001_PUB.xml", "C/A.PDF"}


@pytest.mark.parametrize(
    "caminho",
    ["../x.PDF", "a/../../x.PDF", "a/./x.PDF", "C:/x.PDF", "a\\..\\x.PDF", "a/x.PDF:fluxo",
     "a/CON", "a/nul.PDF", "a/x.PDF.", "a/ x.PDF", "a/x\x00.PDF", "a/x\n.PDF", "", "/"],
)  # fmt: skip
def test_caminhos_que_nao_podem_ser_gravados(caminho):
    assert origem.caminho_seguro(caminho) is None


def test_caminho_perigoso_nunca_vira_destino():
    lista = [("M_0001/ADM_M_0001_PUB.xml", 3, 0), ("M_0001/A.PDF", 9, 0), ("M_0001/../../B.PDF", 9, 0)]
    assert set(origem.ler(lista, {}, []).fontes["M_0001"].arquivos) == {"ADM_M_0001_PUB.xml", "A.PDF"}


def test_nomes_que_colidem_no_windows():
    lista = [("M_0001/A.PDF", 9, 0), ("M_0001/a.pdf", 9, 0)]
    with pytest.raises(origem.OrigemInvalida, match="mesmo nome"):
        origem.ler(lista, {}, ["M_0001"])


def test_javascript_e_servidor_concordam_sobre_os_textos():
    """atualizar.js repete a regra de `precisa_do_conteudo` para saber o que mandar."""
    js = (Path(__file__).parents[2] / "app/web/static/js/manuais/atualizar.js").read_text("utf-8")
    for nome in origem.ARQUIVOS_DA_RAIZ:
        assert nome.removesuffix(".xml") in js
        assert origem.precisa_do_conteudo(f"data/{nome}")
    assert origem.precisa_do_conteudo("CD/Program/version/M.txt")
    assert not origem.precisa_do_conteudo("CD/M/A.PDF") and not origem.precisa_do_conteudo("CD/M/a.txt")
    assert catalogo.PASTA_VERSION in js
