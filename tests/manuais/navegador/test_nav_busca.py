"""Busca, sugestões e tamanho de celular no Chrome."""

import re



def test_sugestoes_pelo_teclado(pagina, servidor):
    pagina.goto(servidor + "/manuais")
    campo = pagina.locator("form.campo-busca input[name=q]")
    campo.fill("sintético b1")
    lista = pagina.locator("ul.sugestoes")
    lista.locator("[role=option]").first.wait_for()
    assert campo.get_attribute("aria-expanded") == "true"
    campo.press("ArrowDown")
    assert lista.locator("[aria-selected=true]").count() == 1
    assert campo.get_attribute("aria-activedescendant") == lista.locator(
        "[aria-selected=true]"
    ).get_attribute("id")
    alvo = lista.locator("[aria-selected=true]").get_attribute("data-url")
    campo.press("Enter")
    pagina.wait_for_url(servidor + alvo)

    # Esc fecha; Enter sem escolher faz a busca normal
    pagina.goto(servidor + "/manuais")
    campo.fill("sintetico")
    lista.locator("[role=option]").first.wait_for()
    campo.press("Escape")
    assert lista.is_hidden() and campo.get_attribute("aria-expanded") == "false"
    campo.press("Enter")
    pagina.wait_for_url(re.compile(r"/busca\?q=sintetico"))


def test_sugestao_pelo_clique_e_filtros_em_cascata(pagina, servidor):
    pagina.goto(servidor + "/manuais/busca?q=sintetico&colecao=manutencao&categoria=1")
    pagina.select_option("select[name=colecao]", "operacional")  # limpa categoria e manual
    pagina.wait_for_url(re.compile(r"colecao=operacional"))
    assert "categoria=1" not in pagina.url
    campo = pagina.locator("#q")
    campo.fill("man b")
    pagina.locator("ul.sugestoes [data-tipo=manual]").first.click()
    pagina.wait_for_url(servidor + "/manuais/manual/MAN_B_0002")


def test_sugestoes_a_375px(pagina, servidor):
    pagina.set_viewport_size({"width": 375, "height": 800})
    pagina.goto(servidor + "/manuais")
    pagina.locator("form.campo-busca input[name=q]").fill("sintetico")
    pagina.locator("ul.sugestoes [role=option]").first.wait_for()
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 375
    caixa = pagina.locator("ul.sugestoes").bounding_box()
    assert caixa["x"] >= 0 and caixa["x"] + caixa["width"] <= 375


def test_f17_resultado_abre_na_pagina_com_o_termo_destacado(servidor, pagina):
    pagina.goto(f"{servidor}/manuais/busca?q=marcador+documento+b1-4")
    pagina.locator("#res-paginas a").first.click()
    pagina.wait_for_selector("html[data-pronto='1']")
    quadro = pagina.frame_locator("#quadro")
    quadro.locator(".textLayer .highlight").first.wait_for()
    assert pagina.frames[1].evaluate("PDFViewerApplication.pdfViewer.currentPageNumber") == 4
    assert quadro.locator(".page[data-page-number='4'] .textLayer .highlight").count() >= 3


def test_filtro_aplica_ao_mudar(servidor, pagina):
    pagina.goto(f"{servidor}/manuais/busca?q=texto+sintetico")
    pagina.select_option("select[name=colecao]", "boletins")
    pagina.wait_for_url("**colecao=boletins**")
    colecoes = pagina.locator("#res-paginas .onde").all_inner_texts()
    assert colecoes and all("MAN" not in t for t in colecoes)


def test_ca11_busca_a_375px_sem_rolagem_horizontal(servidor, pagina):
    pagina.set_viewport_size({"width": 375, "height": 800})
    for endereco in ("/manuais/busca?q=texto+sintetico", "/manuais"):
        pagina.goto(servidor + endereco)
        assert pagina.evaluate("document.documentElement.scrollWidth") <= 375, endereco


def test_painel_a_375px(pagina, servidor):
    pagina.set_viewport_size({"width": 375, "height": 800})
    pagina.goto(servidor + "/manuais/revisoes")
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 375
    # cada manual vira um cartão: o nome ocupa a largura, nada rola dentro da tabela
    nome = pagina.locator("tr[data-pasta='MAN_B_0002'] td.manual").bounding_box()
    assert nome["width"] > 250
    assert pagina.evaluate(
        "[...document.querySelectorAll('.rolagem')].every(e => e.scrollWidth <= e.clientWidth)"
    )
    pagina.goto(servidor + "/manuais/revisoes/MAN_A_0001")
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 375
