"""Telas de navegação e barra do visualizador. PDFs sintéticos."""

import re
import shutil

import fabrica_pdf as f
import pytest

from app.modules.manuais import varredura


def ligacoes(html: str, prefixo: str) -> list[str]:
    return re.findall(rf'href="({re.escape(prefixo)}[^"]*)"', html)


# ------------------------------------------------------------------ página inicial


def test_f01_inicio_abre_em_manutencao_com_as_tres_abas(cliente):
    r = cliente.get("/manuais")
    assert r.status_code == 200
    abas = re.findall(r'<a class="aba" href="/manuais\?colecao=(\w+)"( aria-current="page")?>', r.text)
    assert [(c, bool(a)) for c, a in abas] == [
        ("manutencao", True),
        ("operacional", False),
        ("boletins", False),
    ]
    # Manutenção: A (cat. 1), CMM (cat. 3) e, no fim, os de categoria desconhecida (E-04, E-05)
    assert ligacoes(r.text, "/manuais/manual/") == [
        "/manuais/manual/MAN_A_0001",
        "/manuais/manual/CMM_Y_0003",
        "/manuais/manual/SEM_TIPO_9999",
        "/manuais/manual/~avulsos",
    ]
    assert "Manual sintético A" in r.text and "Manutenção da aeronave" in r.text


def test_f01_contagem_por_colecao_nas_abas(cliente):
    r = cliente.get("/manuais")
    contagens = dict(re.findall(r'colecao=(\w+)"[^>]*>[^<]*<span class="n">(\d+)</span>', r.text))
    assert contagens == {"manutencao": "4", "operacional": "1", "boletins": "1"}


def test_f06_cada_aba_lista_sua_colecao_e_fica_lembrada(cliente):
    r = cliente.get("/manuais?colecao=operacional")
    assert ligacoes(r.text, "/manuais/manual/") == ["/manuais/manual/MAN_B_0002"]
    assert "colecao=operacional" in r.headers["set-cookie"]
    # sem parâmetro, volta à última aba usada (o navegador lembra)
    r = cliente.get("/manuais")
    assert ligacoes(r.text, "/manuais/manual/") == ["/manuais/manual/MAN_B_0002"]
    r = cliente.get("/manuais?colecao=boletins")
    assert ligacoes(r.text, "/manuais/manual/") == [f"/manuais/manual/{f.BOLETINS}"]
    assert cliente.get("/manuais?colecao=invalida").status_code == 200


def test_rn06_revisao_e_data_na_lista_de_manuais(cliente):
    r = cliente.get("/manuais?colecao=manutencao")
    assert "TSN 3 · 02/01/2020" in r.text  # MAN_A, do PUB.xml
    assert "≈ 03/04/2014" in r.text and "data do arquivo mais recente" in r.text  # nível 3
    r = cliente.get("/manuais?colecao=boletins")
    assert "Rev. N/A · 31/03/2014" in r.text  # version/<MANUAL>.txt


def test_e12_acervo_vazio_explica_o_que_fazer(abrir_telas, tmp_path):
    (tmp_path / "data").mkdir()
    r = abrir_telas(tmp_path / "data", tmp_path / "index").get("/manuais")
    assert r.status_code == 200
    assert "Nenhum manual no acervo" in r.text and "scripts.manuais.varrer" in r.text
    assert not (tmp_path / "index").exists()  # abrir a tela não cria índice


# ------------------------------------------------------------------ manual e capítulo


def test_f02_manual_lista_capitulos_com_nome_por_extenso(cliente):
    r = cliente.get("/manuais/manual/MAN_B_0002")
    assert r.status_code == 200
    assert ligacoes(r.text, "/manuais/manual/MAN_B_0002/") == [
        "/manuais/manual/MAN_B_0002/CHAPTER_05",
        "/manuais/manual/MAN_B_0002/CHAPTER%2006",  # E-13: espaço codificado
    ]
    assert "05 - Outro capítulo" in r.text and "06 - Com espaço" in r.text
    assert "Revisão <strong>TSN 7 · 15/03/2019</strong>" in r.text


def test_f02_capitulo_aninhado_mostra_subcapitulos_e_depois_documentos(cliente):
    r = cliente.get(f"/manuais/manual/{f.CMM}")
    assert ligacoes(r.text, f"/manuais/manual/{f.CMM}/") == [f"/manuais/manual/{f.CMM}/CMM_Y"]
    assert f.NOME_CORROMPIDO in r.text  # RN-05: acentuação desfeita
    r = cliente.get(f"/manuais/manual/{f.CMM}/CMM_Y")
    assert ligacoes(r.text, f"/manuais/manual/{f.CMM}/CMM_Y/") == [
        f"/manuais/manual/{f.CMM}/{c}" for c in f.CAP_ORDEM
    ]
    r = cliente.get(f"/manuais/manual/{f.CMM}/CMM_Y/010_PARTE")
    assert ligacoes(r.text, "/manuais/doc/") == [f"/manuais/doc/{f.CMM}/CMM_Y/010_PARTE/{n}" for n in f.DOC_ORDEM]
    # trilha: Início › CMM Y › Índice de peças › 010 - Primeira parte
    trilha = r.text.split('<nav class="trilha"')[1].split("</nav>")[0]
    assert ligacoes(trilha, "/") == ["/manuais", f"/manuais/manual/{f.CMM}", f"/manuais/manual/{f.CMM}/CMM_Y"]
    assert "<strong>010 - Primeira parte</strong>" in trilha


def test_f03_titulo_oficial_e_selos(cliente):
    r = cliente.get(f"/manuais/manual/{f.CMM}/CMM_Y/010_PARTE")
    assert "Omega &amp; companhia" in r.text
    itens = re.findall(r'<li><a href="/manuais/doc/[^"]*/([^"/]+)">(.*?)</a></li>', r.text, re.DOTALL)
    selos = {nome: re.findall(r'<span class="selo">([^<]+)</span>', html) for nome, html in itens}
    assert selos == {
        "010-OMEGA.PDF": ["Novo", "Rev. temporária"],
        "020-ZETA.PDF": [],
        "DOC_2.PDF": ["Revisado"],
        "DOC_10.PDF": ["Novo"],
    }


def test_e05_documentos_avulsos(cliente):
    r = cliente.get("/manuais/manual/~avulsos")
    assert r.status_code == 200 and ligacoes(r.text, "/manuais/doc/") == [f"/manuais/doc/{f.AVULSO}"]


def test_f04_enderecos_com_caixa_diferente_redirecionam(cliente):
    r = cliente.get("/manuais/manual/man_b_0002")
    assert (r.status_code, r.headers["location"]) == (301, "/manuais/manual/MAN_B_0002")
    r = cliente.get("/manuais/manual/man_b_0002/chapter_05")
    assert (r.status_code, r.headers["location"]) == (301, "/manuais/manual/MAN_B_0002/CHAPTER_05")


@pytest.mark.parametrize(
    "endereco",
    ["/manuais/manual/NAO_HA", "/manuais/manual/MAN_A_0001/NAO_HA", "/manuais/manual/MAN_A_0001/%2e%2e/MAN_B_0002"],
)
def test_manual_ou_capitulo_inexistente(cliente, endereco):
    r = cliente.get(endereco)
    assert r.status_code == 404 and "não encontrado" in r.text


# ------------------------------------------------------------------ barra do visualizador


def test_r2_visualizador_mostra_trilha_titulo_e_revisao(cliente):
    r = cliente.get("/manuais/doc/" + f.DOC_B)
    assert r.status_code == 200
    assert "<title>Documento sintético B1 — Manuais</title>" in r.text
    trilha = r.text.split('<nav class="trilha"')[1].split("</nav>")[0]
    assert ligacoes(trilha, "/") == ["/manuais", "/manuais/manual/MAN_B_0002", "/manuais/manual/MAN_B_0002/CHAPTER_05"]
    assert (
        '<strong class="atual" title="Documento sintético B1">Documento sintético B1</strong>'
        in trilha
    )
    assert '<span class="rev" id="revisao">TSN 7 · 15/03/2019</span>' in r.text


def test_e22_documento_fora_do_catalogo_abre_do_mesmo_jeito(abrir_telas, acervo, tmp_path):
    data = tmp_path / "data"
    shutil.copytree(acervo, data)
    varredura.varrer_catalogo(data, tmp_path / "index")
    cliente = abrir_telas(data, tmp_path / "index")
    shutil.copytree(data / "MAN_B_0002", data / "MAN_B_0007")  # copiado com o programa aberto
    r = cliente.get("/manuais/doc/MAN_B_0007/CHAPTER_05/DOC_B1.PDF")
    assert r.status_code == 200 and "fora do índice" in r.text
    assert cliente.get("/manuais/arquivo/MAN_B_0007/CHAPTER_05/DOC_B1.PDF").status_code == 200
    # a varredura seguinte o põe no catálogo, sem reiniciar o programa
    varredura.varrer_catalogo(data, tmp_path / "index")
    assert "TSN 7" in cliente.get("/manuais/doc/MAN_B_0007/CHAPTER_05/DOC_B1.PDF").text
    assert "/manuais/manual/MAN_B_0007" in cliente.get("/manuais?colecao=operacional").text


def test_menu_do_saa29_leva_aos_manuais_e_marca_a_tela_atual(cliente):
    menu = cliente.get("/manuais").text.split('aria-label="Manuais"')[1].split(">")[0]
    assert "var(--primary-color)" in menu
    assert 'href="/publicacoes/avulsas"' in cliente.get("/manuais").text


@pytest.mark.parametrize(
    "antigo, novo",
    [
        ("/publicacoes", "/manuais"),
        ("/publicacoes?q=sangria do motor", "/manuais/busca?q=sangria+do+motor"),
        ("/publicacoes/viewer/0f3c?page=2", "/manuais"),
        ("/publicacoes/manuais/FIM_1741/CHAPTER_34?origem=MANUTENCAO", "/manuais"),
        ("/m/publicacoes", "/manuais"),
    ],
)
def test_enderecos_do_modulo_anterior_levam_aos_manuais(cliente, antigo, novo):
    r = cliente.get(antigo)
    assert (r.status_code, r.headers["location"]) == (307, novo)


def test_publicacoes_avulsas_continuam_no_mesmo_endereco(cliente):
    assert "Publicações avulsas" in cliente.get("/publicacoes/avulsas").text
