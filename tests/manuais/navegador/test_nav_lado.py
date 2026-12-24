"""Tela lado a lado no Chrome."""

import re
import urllib.parse

import fabrica_pdf as f
import pytest

A = "/manuais/doc/" + f.DOC_A
B = "/manuais/doc/" + f.DOC_B


def _lado(pagina, n):
    return pagina.frame(name=f"lado-{n}")


def _pronto(moldura, caminho):
    moldura.wait_for_url(re.compile(re.escape(caminho) + r"(#.*)?$"))
    moldura.wait_for_selector("html[data-pronto='1']")


def _pagina_atual(moldura):
    return moldura.evaluate(
        "() => document.getElementById('quadro').contentWindow"
        ".PDFViewerApplication.pdfViewer.currentPageNumber"
    )


def _link_pdf(raiz, rotulo):
    """O link de DOC_A (página 1) com esse rótulo da fábrica — `raiz` é página ou moldura."""
    n = int(f.ROTULOS[rotulo].split()[0])
    return (
        raiz.frame_locator("#quadro")
        .locator(".page[data-page-number='1'] .annotationLayer .linkAnnotation a")
        .nth(n - 1)
    )


def _parametros(pagina):
    q = urllib.parse.urlsplit(pagina.url).query
    return dict(urllib.parse.parse_qsl(q))


def _abrir_lado_a_lado(pagina, servidor, a, b):
    pagina.goto(f"{servidor}/manuais/lado?" + urllib.parse.urlencode({"a": a, "b": b}))
    for n, caminho in (("a", a), ("b", b)):
        if caminho.startswith("/manuais/doc/"):
            _pronto(_lado(pagina, n), caminho.split("#")[0])


def test_f36_shift_clique_no_pdf_abre_o_destino_ao_lado(pagina, servidor):
    pagina.goto(servidor + A)
    pagina.wait_for_selector("html[data-pronto='1']")
    _link_pdf(pagina, "exato").click(modifiers=["Shift"])
    pagina.wait_for_url(re.compile(r"/lado\?"))
    b = _lado(pagina, "b")
    _pronto(b, B)
    assert _pagina_atual(b) == 2  # o destino do link, como num clique comum
    a = _lado(pagina, "a")
    _pronto(a, A)  # a origem continua visível
    assert _pagina_atual(a) == 1
    # voltar devolve o documento sozinho, como estava
    pagina.go_back()
    pagina.wait_for_url(re.compile(re.escape(A) + r"(#.*)?$"))


def test_f18_botao_lado_a_lado_abre_o_inicio_do_outro_lado(pagina, servidor):
    pagina.goto(servidor + A)
    pagina.wait_for_selector("html[data-pronto='1']")
    pagina.click("#abrir-lado")
    pagina.wait_for_url(re.compile(r"/lado\?"))
    b = _lado(pagina, "b")
    b.wait_for_selector(".abas, .lista")
    assert urllib.parse.urlsplit(b.url).path == "/manuais"
    # do início, um manual e um documento: tudo dentro do lado direito
    b.locator("a[href^='/manuais/manual/']").first.click()
    b.wait_for_url(re.compile(r"/manual/"))
    _pronto(_lado(pagina, "a"), A)


def test_dentro_da_tela_cada_lado_navega_sozinho(pagina, servidor):
    _abrir_lado_a_lado(pagina, servidor, A, B)
    a, b = _lado(pagina, "a"), _lado(pagina, "b")
    # Shift+clique no lado esquerdo troca só o direito
    _link_pdf(pagina.frame_locator("#lado-a"), "espaco").click(modifiers=["Shift"])
    _pronto(b, "/manuais/doc/MAN_B_0002/CHAPTER%2006/DOC%20COM%20ESPACO.PDF")
    assert urllib.parse.urlsplit(a.url).path == A
    # clique comum navega dentro do próprio lado, e a tela segue em /lado
    _link_pdf(pagina.frame_locator("#lado-a"), "exato").click()
    _pronto(a, B)
    assert _pagina_atual(a) == 2
    assert "/manuais/lado?" in pagina.url
    # o endereço de cima acompanha os dois lados
    pagina.wait_for_function(
        "() => new URL(location.href).searchParams.get('a').includes('page=2')"
    )
    p = _parametros(pagina)
    assert p["a"].startswith(B + "#page=2") and "ESPACO" in p["b"]


def test_recarregar_devolve_os_dois_documentos(pagina, servidor):
    _abrir_lado_a_lado(pagina, servidor, A, B + "#page=3")
    pagina.wait_for_function(
        "() => new URL(location.href).searchParams.get('b').includes('page=3')"
    )
    pagina.reload()
    _pronto(_lado(pagina, "a"), A)  # recarregar troca as molduras: busca de novo
    _pronto(_lado(pagina, "b"), B)
    assert _pagina_atual(_lado(pagina, "b")) == 3


def test_referencias_abrem_ao_lado(pagina, servidor):
    _abrir_lado_a_lado(pagina, servidor, A, "/manuais")
    a = pagina.frame_locator("#lado-a")
    if a.locator("#abrir-referencias").get_attribute("aria-expanded") != "true":
        a.locator("#abrir-referencias").click()
    a.locator("#referencias[data-carregado='1']").wait_for()
    a.locator("[data-bloco='entrada'] .ao-lado").first.click()
    _pronto(_lado(pagina, "b"), B)
    assert urllib.parse.urlsplit(_lado(pagina, "a").url).path == A


def test_so_este_e_fechar_este_lado(pagina, servidor):
    _abrir_lado_a_lado(pagina, servidor, A, B)
    # dentro da tela o botão "Lado a lado" dá lugar a "Só este" e ×
    a = pagina.frame_locator("#lado-a")
    assert a.locator("#abrir-lado").is_hidden()
    pagina.frame_locator("#lado-b").locator("[data-lado='fechar']").click()
    pagina.wait_for_url(re.compile(re.escape(A) + r"(#.*)?$"))
    pagina.go_back()
    pagina.wait_for_url(re.compile(r"/lado\?"))
    _pronto(_lado(pagina, "b"), B)
    pagina.frame_locator("#lado-b").locator("[data-lado='so-este']").click()
    pagina.wait_for_url(re.compile(re.escape(B) + r"(#.*)?$"))


def test_divisor_pelo_teclado_e_pelo_mouse(pagina, servidor):
    pagina.set_viewport_size({"width": 1000, "height": 700})
    _abrir_lado_a_lado(pagina, servidor, "/manuais", "/manuais")
    divisor = pagina.locator(".divisor")
    largura = lambda: pagina.locator("#lado-a").bounding_box()["width"]  # noqa: E731
    assert largura() == pytest.approx(496, abs=2)
    divisor.focus()
    pagina.keyboard.press("ArrowRight")
    assert divisor.get_attribute("aria-valuenow") == "55"
    assert largura() == pytest.approx(546, abs=2)
    caixa = divisor.bounding_box()
    pagina.mouse.move(caixa["x"] + 4, caixa["y"] + 100)
    pagina.mouse.down()
    pagina.mouse.move(300, caixa["y"] + 100, steps=5)  # passa por cima da moldura
    pagina.mouse.up()
    assert divisor.get_attribute("aria-valuenow") == "30"
    divisor.dblclick()
    assert divisor.get_attribute("aria-valuenow") == "50"
    caixa = divisor.bounding_box()
    pagina.mouse.move(caixa["x"] + 4, caixa["y"] + 100)
    pagina.mouse.down()
    pagina.mouse.move(20, caixa["y"] + 100, steps=3)
    pagina.mouse.up()
    assert divisor.get_attribute("aria-valuenow") == "20"  # nenhum lado some


def test_ca11_lado_a_lado_a_375px(pagina, servidor):
    pagina.set_viewport_size({"width": 375, "height": 800})
    _abrir_lado_a_lado(pagina, servidor, A, B)
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 375
    caixa_a = pagina.locator("#lado-a").bounding_box()
    caixa_b = pagina.locator("#lado-b").bounding_box()
    assert caixa_b["y"] > caixa_a["y"] and caixa_a["width"] == pytest.approx(375, abs=1)
    for n in ("a", "b"):
        largura = _lado(pagina, n).evaluate("document.documentElement.scrollWidth")
        assert largura <= 375, n


def test_sessao_vencida_dentro_de_um_lado(pagina, servidor, acesso_vence):
    """A tela de login renova a sessão dentro da moldura e volta ao mesmo ponto."""
    _abrir_lado_a_lado(pagina, servidor, A, "/manuais")
    _link_pdf(pagina.frame_locator("#lado-a"), "exato").wait_for(state="attached")
    acesso_vence()
    _link_pdf(pagina.frame_locator("#lado-a"), "exato").click(modifiers=["Shift"])
    b = _lado(pagina, "b")
    _pronto(b, B)
    assert _pagina_atual(b) == 2


def test_num_lado_o_menu_do_saa29_nao_aparece(pagina, servidor):
    _abrir_lado_a_lado(pagina, servidor, "/manuais", "/manuais/revisoes")
    for n in ("a", "b"):
        lado = pagina.frame_locator(f"#lado-{n}")
        lado.locator(".lista").wait_for()
        assert lado.locator(".top-header").is_hidden()
        assert lado.locator("[data-lado='fechar']").is_visible()
