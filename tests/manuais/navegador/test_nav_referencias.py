"""Painel de referências no Chrome."""

import re
import urllib.parse

import fabrica_pdf as f


def _abrir_painel(pagina, endereco, doc):
    pagina.goto(f"{endereco}/manuais/doc/{urllib.parse.quote(doc, safe='/')}")
    pagina.wait_for_selector("html[data-pronto='1']")
    if pagina.get_attribute("#abrir-referencias", "aria-expanded") != "true":
        pagina.click("#abrir-referencias")
    pagina.wait_for_selector("#referencias[data-carregado='1']")


def _pagina_atual(pagina):
    return pagina.evaluate(
        "() => document.getElementById('quadro').contentWindow"
        ".PDFViewerApplication.pdfViewer.currentPageNumber"
    )


def test_ca13_citado_por_abre_a_pagina_de_origem(servidor, pagina):
    _abrir_painel(pagina, servidor, f.DOC_A)
    entrada = pagina.locator("[data-bloco='entrada'] li")
    assert entrada.count() == 1 and "Documento sintético B1" in entrada.inner_text()
    entrada.locator(".paginas a", has_text="2").click()
    pagina.wait_for_url(re.compile(re.escape(f.DOC_B) + r"#page=2"))
    pagina.wait_for_selector("html[data-pronto='1']")
    assert _pagina_atual(pagina) == 2
    # o painel aberto fica lembrado: o documento seguinte já abre com ele
    pagina.wait_for_selector("#referencias[data-carregado='1']")
    assert pagina.get_attribute("#abrir-referencias", "aria-expanded") == "true"


def test_cita_leva_ao_destino_e_aqui_rola_este_documento(servidor, pagina):
    _abrir_painel(pagina, servidor, f.DOC_B)
    item = pagina.locator("[data-bloco='saida'] li").first
    item.locator(".paginas button", has_text="2").click()
    pagina.wait_for_function(
        "() => document.getElementById('quadro').contentWindow"
        ".PDFViewerApplication.pdfViewer.currentPageNumber === 2"
    )
    item.locator("a").first.click()
    pagina.wait_for_url(re.compile(re.escape(f.DOC_A) + r"#page=3"))
    pagina.wait_for_selector("html[data-pronto='1']")
    assert _pagina_atual(pagina) == 3


def test_filtro_e_fechar(servidor, pagina):
    _abrir_painel(pagina, servidor, f.DOC_A)
    itens = pagina.locator("[data-bloco='saida'] li")
    assert itens.count() == 3
    pagina.fill("#filtro-referencias", "espaço")
    assert pagina.locator("[data-bloco='saida'] li:visible").count() == 1
    pagina.keyboard.press("Escape")
    assert pagina.locator("#referencias").is_hidden()
    assert pagina.get_attribute("#abrir-referencias", "aria-expanded") == "false"


def test_ca11_painel_a_375px(servidor, pagina):
    pagina.set_viewport_size({"width": 375, "height": 800})
    _abrir_painel(pagina, servidor, f.DOC_A)
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 375
    pagina.click("#abrir-referencias")  # o botão continua alcançável com o painel aberto
    assert pagina.locator("#referencias").is_hidden()
