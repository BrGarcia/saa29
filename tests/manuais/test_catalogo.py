"""Metadados do acervo: RN-02 a RN-07 e RN-11 — com os arquivos da fábrica, sem abrir PDF."""

import fabrica_pdf as f
import pytest

from app.modules.manuais import catalogo
from app.modules.manuais.config import Categorias

PARTE = f"{f.CMM}/CMM_Y/010_PARTE"


# ------------------------------------------------------------------ RN-02 / RN-11


def test_rn02_titulo_do_auxiliar_xml(acervo):
    pdf = acervo / f.DOC_A
    aux = catalogo.ler_auxiliar(pdf)
    assert catalogo.titulo(pdf, aux) == "Documento sintético A1"
    assert aux.md5_declarado == f.md5(pdf)


def test_rn02_entidades_do_xml_sao_desfeitas(acervo):
    aux = catalogo.ler_auxiliar(acervo / PARTE / "010-OMEGA.PDF")
    assert aux.titulo == "Omega & companhia"


def test_rn02_titulo_do_title_sem_o_prefixo_do_nome(acervo):  # RN-07: .title em cp1252
    aux = catalogo.ler_auxiliar(acervo / f.DOC_ESPACO)
    assert aux.titulo == "Documento sintético com espaço"
    assert aux.revisao == "R"


def test_rn02_auxiliar_malformado_ainda_da_titulo_e_selo(acervo):
    aux = catalogo.ler_auxiliar(acervo / PARTE / "DOC_2.PDF")
    assert (aux.titulo, aux.revisao, aux.md5_declarado) == (
        "Documento dois",
        "R",
        f.md5(acervo / PARTE / "DOC_2.PDF"),
    )


def test_e03_sem_auxiliar_titulo_pelo_nome_e_sem_selo(acervo):
    pdf = next((acervo / f.SEM_TIPO).rglob("*.PDF"))
    aux = catalogo.ler_auxiliar(pdf)
    assert aux == catalogo.Auxiliar()
    assert catalogo.titulo(pdf, aux) == "SEM AUXILIAR 76-12-51"
    assert catalogo.selos(aux.revisao, aux.rev_temporaria) == []


def test_rn02_nivel3_metadados_genericos_nao_valem():
    assert catalogo.titulo_dos_metadados("  Manual   de teste ") == "Manual de teste"
    for generico in (None, "", "Untitled", "doc.pdf", "Microsoft Word - x.docx", "ab"):
        assert catalogo.titulo_dos_metadados(generico) is None


@pytest.mark.parametrize(
    "arquivo, esperado",
    [
        ("010-OMEGA.PDF", ["Novo", "Rev. temporária"]),
        ("020-ZETA.PDF", []),  # chg="0": fora do padrão → sem selo
        ("DOC_2.PDF", ["Revisado"]),
        ("DOC_10.PDF", ["Novo"]),  # .title com NEW
    ],
)
def test_rn11_selos(acervo, arquivo, esperado):
    aux = catalogo.ler_auxiliar(acervo / PARTE / arquivo)
    assert catalogo.selos(aux.revisao, aux.rev_temporaria) == esperado


def test_rn11_inalterado_nao_tem_selo(acervo):
    aux = catalogo.ler_auxiliar(acervo / f.DOC_B2)
    assert aux.revisao == "U" and catalogo.selos(aux.revisao, aux.rev_temporaria) == []


# ------------------------------------------------------------------ RN-03 / RN-04


def test_rn03_descricao_por_tipo_e_pn(acervo):
    raiz = catalogo.Raiz.ler(acervo)
    assert raiz.descricao("MAN_A_0001") == "Manual sintético A"
    assert raiz.descricao("MAN_A_9999") == "Manual sintético A"  # PN não casa: vale o do tipo
    assert raiz.descricao(f.BOLETINS) == "Boletins sintéticos"  # sem sufixo numérico → 0000
    assert raiz.descricao(f.SEM_TIPO) == f.SEM_TIPO  # E-04


def test_rn04_categoria_colecao_e_outros(acervo):
    raiz, cats = catalogo.Raiz.ler(acervo), Categorias.carregar()
    assert raiz.categoria("MAN_A_0001", cats).colecao == "manutencao"
    assert raiz.categoria("MAN_B_0002", cats).colecao == "operacional"
    assert raiz.categoria(f.BOLETINS, cats).colecao == "boletins"
    outros = raiz.categoria(f.SEM_TIPO, cats)  # E-04
    assert (outros.nome, outros.colecao) == ("Outros", "manutencao")
    assert outros.ordem > max(c.ordem for c in cats.por_catid.values())


def test_rn04_remanejamento_de_tipo():
    cats = Categorias.carregar()
    raiz = catalogo.Raiz({}, {"5NPO_ALX": "5"})
    assert raiz.categoria("5NPO_ALX_0000", cats).colecao == "boletins"


def test_sigla_do_tipo():
    assert catalogo.sigla("AMM_PART1") == "AMM Parte I"
    assert catalogo.sigla("SRM_PART2") == "SRM Parte II"
    assert catalogo.sigla("CMM_EMBRAERALX") == "CMM EMBRAERALX"


# ------------------------------------------------------------------ RN-05


def test_rn05_nomes_do_tree_com_acentuacao_corrigida(acervo):
    nomes = catalogo.nomes_dos_capitulos(acervo / f.CMM)
    assert nomes["CMM_Y"] == f.NOME_CORROMPIDO
    assert nomes["CMM_Y/010_PARTE"] == "010 - Primeira parte"


@pytest.mark.parametrize("vezes", [1, 2, 3])
def test_rn05_desfaz_codificacao_repetida(vezes):
    for texto in ("Índice", "Instalação e remoção", "Ação — 3º"):
        assert catalogo.corrigir_acentuacao(f.dupla_codificacao(texto, vezes)) == texto


def test_rn05_texto_correto_nao_e_tocado():
    for texto in ("75 - Ar do Motor", "Manutenção", "Ãrea", "São Paulo — Âmbito"):
        assert catalogo.corrigir_acentuacao(texto) == texto


def test_e19_trecho_irrecuperavel_fica_como_esta():
    estragado = f.dupla_codificacao("peça") + " ÃÂ\x8d?"
    assert catalogo.corrigir_acentuacao(estragado).startswith("peça")
    assert catalogo.corrigir_acentuacao("ÃÂ") == "ÃÂ"


def test_rn05_ordem_das_pastas():
    nomes = ["EXTRA", "CHAPTER_10", "020_PARTE", "CHAPTER_2", "010_PARTE", "apendice"]
    assert sorted(nomes, key=catalogo.ordem_da_pasta) == [
        "010_PARTE",
        "020_PARTE",
        "CHAPTER_2",
        "CHAPTER_10",
        "apendice",
        "EXTRA",
    ]


def test_rn05_ordem_dos_documentos():
    assert sorted(reversed(f.DOC_ORDEM), key=catalogo.ordem_do_documento) == list(f.DOC_ORDEM)


# ------------------------------------------------------------------ RN-06


def test_rn06_nivel1_pub_xml(acervo):
    rev = catalogo.revisao_do_manual(acervo, "MAN_B_0002", None)
    assert (rev.rotulo, rev.data, rev.data_br, rev.aprox) == (
        "TSN 7",
        "2019-03-15",
        "15/03/2019",
        False,
    )


def test_rn06_nivel2_version_txt_em_data(acervo):
    rev = catalogo.revisao_do_manual(acervo, f.BOLETINS, 1.0)
    assert (rev.rotulo, rev.data_br, rev.aprox) == ("Rev. N/A", "31/03/2014", False)


def test_rn06_nivel3_data_do_pdf_mais_recente(acervo):
    rev = catalogo.revisao_do_manual(acervo, f.SEM_TIPO, f.MTIME_SEM_TIPO)
    assert (rev.rotulo, rev.data, rev.aprox) == ("", "2014-04-03", True)
    assert catalogo.revisao_do_manual(acervo, f.SEM_TIPO, None) == catalogo.Revisao("", "")


def test_rn06_data_invalida_nao_quebra(tmp_path):
    (tmp_path / "M_0001").mkdir()
    (tmp_path / "M_0001" / "ADM_M_0001_PUB.xml").write_text('<manual revdate="20201399" tsn="">')
    rev = catalogo.revisao_do_manual(tmp_path, "M_0001", None)
    assert (rev.rotulo, rev.data) == ("TSN ?", "")


# ------------------------------------------------------------------ RN-10 (código)


def test_codigo_do_nome_ou_do_titulo():
    assert catalogo.codigo("SDS1651_75-30-00.PDF") == "75-30-00"
    assert catalogo.codigo("MPP1651_06-30-00-01-1.PDF") == "06-30-00-01"
    assert catalogo.codigo("FRONTPAGE.PDF", "AMM - 52-44-00 - PORTAS") == "52-44-00"
    assert catalogo.codigo("DOC_10.PDF", "sem código") is None
