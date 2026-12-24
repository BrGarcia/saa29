"""Atualizar um manual pela tela, com o Chrome, e desfazer (validação da etapa 10.4)."""

import shutil

import fabrica_pdf as f
import pytest

from app.modules.manuais import atualizacao, varredura
from app.modules.manuais.atualizacao import Lugar

NOVO = "NOVO_0005"


@pytest.fixture(scope="module")
def lugar(acervo, tmp_path_factory) -> Lugar:
    base = tmp_path_factory.mktemp("manuais")
    shutil.copytree(acervo, base / "acervo", copy_function=shutil.copy2)
    lugar = Lugar.de(base / "acervo", base / "indice")
    varredura.varrer(lugar.data, lugar.index)
    return lugar


@pytest.fixture(scope="module")
def servidor(subir_saa29, lugar):
    """Servidor próprio: estes testes mudam o acervo."""
    return subir_saa29(lugar.data, lugar.index)


@pytest.fixture(scope="module")
def do_chefe(abrir_sessao, servidor):
    return abrir_sessao(servidor, "chefe")


@pytest.fixture()
def tela(navegador, servidor, do_chefe):
    yield from _abrir(navegador, servidor, do_chefe)


@pytest.fixture()
def tela_do_admin(navegador, servidor, abrir_sessao):
    """Configurações é só do Administrador."""
    yield from _abrir(navegador, servidor, abrir_sessao(servidor, "admin"))


def _abrir(navegador, servidor, sessao):
    contexto = navegador.new_context(locale="pt-BR", storage_state=sessao)
    pag = contexto.new_page()
    pag.set_default_timeout(20000)
    barrados = []
    contexto.on(
        "console", lambda m: barrados.append(m.text) if "Content Security Policy" in m.text else None
    )
    pag.on("pageerror", lambda e: barrados.append(str(e)))
    pag.goto(servidor + "/manuais/atualizar")
    yield pag
    contexto.close()
    assert barrados == []


@pytest.fixture()
def pendrive(acervo, tmp_path):
    d = tmp_path / "PENDRIVE" / "data"
    shutil.copytree(acervo / "MAN_B_0002", d / "MAN_B_0002", copy_function=shutil.copy2)
    shutil.copytree(acervo / "MAN_A_0001", d / "MAN_A_0001", copy_function=shutil.copy2)
    f.pub_xml(d / "MAN_B_0002", 8, "20210101")
    pdf = f.criar_pdf(d / "MAN_B_0002" / "CHAPTER_05" / "DOC_B9.PDF", 1, "Revisao nova B9")
    # maior que um lote de 8 MB: segue em pedaços
    with open(pdf, "ab") as arq:
        arq.write(b"\n%" + b"x" * (9 * 1024 * 1024))
    f.auxiliar_xml(pdf, "Documento da revisão nova")
    f.auxiliar_xml(d / f.DOC_B2, "Documento sintético B2")
    return d.parent


def _escolher(tela, pasta):
    tela.set_input_files("#pasta", str(pasta))
    tela.wait_for_selector("#plano:not([hidden])")


def _ultima(tela):
    return tela.evaluate("document.querySelector('#feitas li')?.dataset.id")


def _terminar(tela, antes, estado="concluida"):
    """Espera a tela recarregar com o resultado de uma operação posterior a `antes`."""
    tela.wait_for_function(
        """([antes, estado]) => {
             const li = document.querySelector("#feitas li");
             return li && li.dataset.id !== antes && li.dataset.estado === estado;
           }""",
        arg=[antes, estado], timeout=60000,
    )  # fmt: skip


def test_atualizar_e_desfazer_pela_tela(tela, servidor, lugar, pendrive):
    _escolher(tela, pendrive)
    linhas = tela.locator("#plano tbody tr")
    assert linhas.count() == 2
    assert "Revisão mais nova" in linhas.first.inner_text()
    assert linhas.first.locator("input").is_checked()
    assert not linhas.nth(1).locator("input").is_checked()
    antes = _ultima(tela)
    tela.click("[data-iniciar]")
    _terminar(tela, antes)
    assert "Substituídos: MAN_B_0002" in tela.inner_text("#feitas li")
    assert (lugar.data / "MAN_B_0002/CHAPTER_05/DOC_B9.PDF").stat().st_size > 9 * 1024 * 1024
    tela.goto(servidor + "/manuais/manual/MAN_B_0002/CHAPTER_05")
    assert "Documento da revisão nova" in tela.inner_text(".lista")

    tela.goto(servidor + "/manuais/atualizar")
    voltar = tela.locator("[data-acao=voltar]")
    voltar.click()
    assert voltar.inner_text() == "Confirmar a volta?"
    assert lugar.data.joinpath("MAN_B_0002/CHAPTER_05/DOC_B9.PDF").exists()  # só perguntou
    antes = _ultima(tela)
    voltar.click()
    _terminar(tela, antes)
    assert not lugar.data.joinpath("MAN_B_0002/CHAPTER_05/DOC_B9.PDF").exists()

    apagar = tela.locator("[data-acao=apagar]")
    apagar.click()
    apagar.click()
    tela.wait_for_selector("#guardados", state="detached")
    assert atualizacao.guardados(lugar) == []


def test_cancelar_o_envio(tela, lugar, pendrive):
    _escolher(tela, pendrive)
    # segura os lotes para dar tempo de cancelar
    tela.route("**/partes", lambda rota: None)
    antes = _ultima(tela)
    tela.click("[data-iniciar]")
    tela.wait_for_selector("[data-cancelar]:not([hidden])")
    tela.on("dialog", lambda d: d.accept())
    tela.click("[data-cancelar]")
    _terminar(tela, antes, "cancelada")
    assert atualizacao.em_curso(lugar) is None


def test_rede_que_falha_uma_vez_nao_perde_o_envio(tela, pendrive):
    vezes = []

    def falhar_na_primeira(rota):
        vezes.append(1)
        rota.abort() if len(vezes) == 1 else rota.continue_()

    _escolher(tela, pendrive)
    tela.route("**/partes", falhar_na_primeira)
    antes = _ultima(tela)
    tela.click("[data-iniciar]")
    _terminar(tela, antes)
    assert len(vezes) > 2


def test_pasta_errada_explica_e_deixa_escolher_de_novo(tela, tmp_path):
    f.criar_pdf(tmp_path / "fotos" / "viagem" / "RECIBO.PDF", 1, "Recibo")
    tela.set_input_files("#pasta", str(tmp_path / "fotos"))
    tela.wait_for_function(
        "() => document.querySelector('#escolha-aviso').textContent.includes('Não há manuais')"
    )
    assert tela.locator("#pasta").is_enabled()


def test_cabe_na_tela_do_celular(tela, pendrive):
    tela.set_viewport_size({"width": 375, "height": 800})
    _escolher(tela, pendrive)
    assert tela.evaluate("document.documentElement.scrollWidth") <= 375


def test_atualizar_por_configuracoes_e_consultar_a_edicao_antiga(
    tela_do_admin, servidor, lugar, tmp_path
):
    tela = tela_do_admin
    # um DVD Program: raiz com Data e version, e a geração nova dentro da Data
    dvd = tmp_path / "DVD_VIDEO"
    novo = dvd / "Data" / "Data-ALX" / "Data" / "MAN_B_0002"
    shutil.copytree(lugar.data / "MAN_B_0002", novo, copy_function=shutil.copy2)
    f.pub_xml(novo, 12, "20261201")
    f.auxiliar_xml(novo.parent / f.DOC_B2, "Documento sintético B2")
    (dvd / "version").mkdir()
    (dvd / "version" / "MAN_B_0002.txt").write_text("Rev. 1", encoding="cp1252")

    tela.goto(servidor + "/configuracoes")
    _escolher(tela, dvd)
    assert "Program (manutenção)" in tela.inner_text("[data-disco]")
    assert tela.locator("#plano input:checked").count() == 1
    tela.click("[data-iniciar]")
    tela.wait_for_url("**/manuais/atualizar#feitas", timeout=60000)
    assert "MAN_B_0002" in tela.inner_text("#feitas li >> nth=0")

    tela.goto(servidor + "/manuais/manual/MAN_B_0002")
    assert "TSN 12" in tela.inner_text(".cabeca")
    tela.click("#edicoes-antigas a >> nth=0")
    assert "não vale para o serviço" in tela.inner_text(".faixa.antiga")
    tela.click(".itens li.pasta a >> nth=0")
    tela.click(".itens.documentos a >> nth=0")
    tela.wait_for_selector("html[data-pronto='1']", state="attached")
    assert "Edição antiga" in tela.inner_text("#revisao")
    quadro = tela.frame_locator("#quadro")
    quadro.locator(".textLayer span").first.wait_for()
    # os links do documento continuam dentro da edição antiga
    quadro.locator(".annotationLayer a[href]").first.wait_for(state="attached")
    enderecos = tela.evaluate(
        "[...document.getElementById('quadro').contentDocument.querySelectorAll('.annotationLayer a[href]')]"
        ".map((a) => a.href)"
    )
    de_pdf = [e for e in enderecos if ".PDF" in e.upper()]
    assert de_pdf and all("/manuais/edicoes/" in e for e in de_pdf)
