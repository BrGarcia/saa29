"""Links entre PDFs no visualizador, no Chrome e com a CSP do SAA29.

Protege também contra regressão ao atualizar o PDF.js.
"""

import re

import fabrica_pdf as f
import pytest

A = "/manuais/doc/" + f.DOC_A
B = "/manuais/doc/" + f.DOC_B


def abrir(pagina, endereco):
    pagina.goto(endereco)
    pagina.wait_for_selector("html[data-pronto='1']")
    return pagina.frame_locator("#quadro")


def link(visualizador, rotulo):
    """O link n-ésimo da página 1 de DOC_A: os rótulos da fábrica começam pelo número de ordem."""
    n = int(f.ROTULOS[rotulo].split()[0])
    return visualizador.locator(
        ".page[data-page-number='1'] .annotationLayer .linkAnnotation a"
    ).nth(n - 1)


def pagina_atual(pagina):
    return (
        pagina.frame_locator("#quadro")
        .locator("#viewer")
        .evaluate("() => window.PDFViewerApplication.pdfViewer.currentPageNumber")
    )


def topo_visivel(pagina):
    """Coordenada y (do PDF) do alto da área visível, como o PDF.js a informa."""
    return pagina.evaluate(
        "() => document.getElementById('quadro').contentWindow.PDFViewerApplication.pdfViewer._location.top"
    )


def esperar_chegada(pagina, caminho):
    pagina.wait_for_url(re.compile(re.escape(caminho) + r"(#.*)?$"))
    pagina.wait_for_selector("html[data-pronto='1']")


def test_t01_link_para_outro_pdf_e_url_resolvida_contra_o_endereco_base(pagina, servidor):
    v = abrir(pagina, servidor + A)
    a = link(v, "exato")
    a.wait_for(state="attached")
    assert a.get_attribute("href") == servidor + B + "#REF-0001"
    assert (
        a.get_attribute("target") == "_top"
    )  # T-02: o link abre na janela de cima, não na moldura
    # caminho com espaço e Launch também viram URL /doc/...
    assert (
        link(v, "espaco").get_attribute("href")
        == servidor + "/manuais/doc/MAN_B_0002/CHAPTER%2006/DOC%20COM%20ESPACO.PDF#REF-E"
    )
    assert link(v, "launch").get_attribute("href") == servidor + "/manuais/doc/" + f.DOC_B2
    assert link(v, "f_simples").get_attribute("href") == servidor + B + "#REF-0001"


def test_ca04_link_chega_ao_destino_e_voltar_devolve_a_origem(pagina, servidor):
    v = abrir(pagina, servidor + A)
    link(v, "exato").click()
    esperar_chegada(pagina, B)
    assert pagina.locator("html").get_attribute("data-destino") == "exato"
    assert pagina_atual(pagina) == 2
    assert topo_visivel(pagina) == pytest.approx(400, abs=2)  # no ponto, não só na página
    pagina.go_back()
    esperar_chegada(pagina, A)
    assert pagina_atual(pagina) == 1


def test_voltar_devolve_a_mesma_posicao_de_leitura(pagina, servidor):
    """Sai de B1 pelo link da página 2 e volta: mesma página, mesma altura."""
    abrir(pagina, servidor + B + "#REF-0001")
    pagina.wait_for_function("() => /^#page=2&zoom=[^,]+,-?\\d+,\\d+/.test(location.hash)")
    antes = topo_visivel(pagina)
    assert antes == pytest.approx(400, abs=2)
    v = pagina.frame_locator("#quadro")
    v.locator(".page[data-page-number='2'] .linkAnnotation a").first.click()
    esperar_chegada(pagina, A)
    assert pagina_atual(pagina) == 3  # LOCAL-3 fica na página 3 de A1
    pagina.go_back()
    esperar_chegada(pagina, B)
    assert pagina_atual(pagina) == 2
    assert topo_visivel(pagina) == pytest.approx(antes, abs=2)


@pytest.mark.parametrize(
    "rotulo, resolucao, pagina_esperada, topo_esperado",
    [
        ("prefixo", "prefixo", 4, 700),
        ("sep_no_link", "normalizado", 3, 600),  # T-03: o separador 0x19 atravessa o fragmento
        (
            "sep_no_destino",
            "normalizado",
            5,
            None,
        ),  # fim da última página: não há como rolar até o ponto
        ("pagina", "pagina", 3, None),  # GoToR com destino explícito [2 /Fit]
        ("sem_destino", None, 1, None),
        ("nao_achado", "primeira_pagina", 1, None),
        ("f_simples", "exato", 2, 400),
    ],
)
def test_rn13_no_navegador(pagina, servidor, rotulo, resolucao, pagina_esperada, topo_esperado):
    v = abrir(pagina, servidor + A)
    link(v, rotulo).click()
    esperar_chegada(pagina, B)
    assert pagina.locator("html").get_attribute("data-destino") == resolucao
    assert pagina_atual(pagina) == pagina_esperada
    if topo_esperado is not None:
        assert topo_visivel(pagina) == pytest.approx(topo_esperado, abs=2)
    aviso = pagina.locator("#aviso")
    if resolucao == "primeira_pagina":
        assert "não localizado" in aviso.inner_text()
    elif resolucao == "prefixo":  # §3.3: aviso discreto de aproximação, não de erro (CA-05)
        assert "início da seção" in aviso.inner_text()
        assert aviso.get_attribute("data-tipo") == "info"
    else:
        assert aviso.is_hidden()


def test_ca06_link_com_caixa_diferente_abre_o_arquivo(pagina, servidor):
    v = abrir(pagina, servidor + A)
    link(v, "caixa").click()
    esperar_chegada(pagina, B)  # RN-15: o endereço final tem a caixa real
    assert pagina_atual(pagina) == 2


def test_ca07_link_quebrado_abre_documento_nao_encontrado(pagina, servidor):
    v = abrir(pagina, servidor + A)
    with pagina.expect_navigation():
        link(v, "ausente").click()
    assert "Documento não encontrado" in pagina.locator(".lista h1").inner_text()
    assert pagina.locator("#sugestao").inner_text() == "75-30-00"
    # §3.5: de onde veio o link, mesmo clicado dentro da moldura do PDF.js
    assert pagina.locator("#origem a").inner_text() == "Documento sintético A1"
    assert pagina.locator("#origem a").get_attribute("href") == A


def test_f32_link_que_pede_janela_nova_abre_na_mesma_aba(pagina, servidor):
    v = abrir(pagina, servidor + A)
    a = link(v, "nova_janela")
    a.wait_for(state="attached")
    pagina.wait_for_function(
        """() => [...document.getElementById('quadro').contentDocument
             .querySelectorAll(".page[data-page-number='1'] .linkAnnotation a")]
             .every(a => !a.href.includes('/manuais/doc/') || a.target === '_top')"""
    )
    a.click()
    esperar_chegada(pagina, B)
    assert len(pagina.context.pages) == 1


def test_link_interno_continua_funcionando(pagina, servidor):
    v = abrir(pagina, servidor + A)
    link(v, "interno").click()
    pagina.wait_for_function(
        "() => document.getElementById('quadro').contentWindow.PDFViewerApplication.pdfViewer.currentPageNumber === 3"
    )
    assert pagina.url.split("#")[0] == servidor + A


def test_ca10_endereco_com_pagina_e_posicao_no_endereco(pagina, servidor):
    abrir(pagina, servidor + B + "#page=4")
    assert pagina_atual(pagina) == 4
    # a posição de leitura fica no endereço de cima, para o voltar e para copiar
    pagina.frame_locator("#quadro").locator("#viewer").evaluate(
        "() => { window.PDFViewerApplication.pdfViewer.currentPageNumber = 2; }"
    )
    pagina.wait_for_function("() => location.hash.startsWith('#page=2')")


def test_ca08_nenhuma_requisicao_sai_da_maquina(pagina, servidor):
    pedidos = []
    pagina.on("request", lambda r: pedidos.append(r.url))
    v = abrir(pagina, servidor + A)
    link(v, "exato").click()
    esperar_chegada(pagina, B)
    # a fonte Inter, do Google, já é a do SAA29
    daqui = (servidor, "data:", "about:", "https://fonts.g")
    fora = [u for u in pedidos if not u.startswith(daqui)]
    assert fora == []
    assert any("/manuais/arquivo/" in u for u in pedidos)


def test_barra_do_visualizador_tem_revisao_e_trilha(pagina, servidor):
    abrir(pagina, servidor + B)
    assert pagina.locator("#revisao").inner_text() == "TSN 7 · 15/03/2019"
    pagina.locator(".trilha a", has_text="MAN B").click()
    pagina.wait_for_url(servidor + "/manuais/manual/MAN_B_0002")


def test_f31_dica_com_o_titulo_do_destino(pagina, servidor):
    v = abrir(pagina, servidor + A)
    exato = link(v, "exato")
    exato.wait_for(state="attached")
    pagina.wait_for_function(
        """() => document.getElementById('quadro').contentDocument
             .querySelector(".page[data-page-number='1'] .linkAnnotation a[title]")"""
    )
    dica = "\nShift+clique: abrir ao lado"
    assert exato.get_attribute("title") == "Documento sintético B1 — MAN B" + dica
    assert (
        link(v, "espaco").get_attribute("title") == "Documento sintético com espaço — MAN B" + dica
    )
    ausente = link(v, "ausente")
    assert ausente.get_attribute("title") == "Documento não encontrado no acervo"
    assert "link-ausente" in ausente.get_attribute("class")


def test_f32_ctrl_clique_abre_em_nova_aba(pagina, servidor):
    v = abrir(pagina, servidor + A)
    with pagina.context.expect_page() as nova:
        link(v, "exato").click(modifiers=["ControlOrMeta"])
    aba = nova.value
    aba.wait_for_selector("html[data-pronto='1']")
    assert aba.url.startswith(servidor + B)
    assert pagina.url.startswith(servidor + A)  # a original continua onde estava


def test_funcoes_do_legado_no_visualizador(pagina, servidor):
    """02-ACERVO §9: View Options, Copying Text, Printing e Shortcut Keys do legado.

    F-11 zoom e rotação, F-12 miniaturas, F-14 texto selecionável, F-15 imprimir e baixar,
    F-16 tela cheia — controles do PDF.js que o programa não pode esconder por engano.
    """
    v = abrir(pagina, servidor + B)
    app = "window.PDFViewerApplication"
    for botao in (
        "#zoomInButton",
        "#zoomOutButton",
        "#printButton",
        "#downloadButton",
        "#viewsManagerToggleButton",
    ):
        assert v.locator(botao).is_visible(), botao
    escala = v.locator("#viewer").evaluate(f"() => {app}.pdfViewer.currentScale")
    v.locator("#zoomInButton").click()
    pagina.wait_for_function(
        f"() => document.getElementById('quadro').contentWindow.{app}.pdfViewer.currentScale > {escala}"
    )
    v.locator("#viewer").evaluate(f"() => {{ {app}.rotatePages(90); }}")
    assert v.locator("#viewer").evaluate(f"() => {app}.pdfViewer.pagesRotation") == 90
    v.locator("#viewsManagerToggleButton").click()
    v.locator("#thumbnailsView .thumbnail").first.wait_for()
    texto = v.locator(".page[data-page-number='1'] .textLayer span").first
    texto.wait_for(state="attached")
    assert texto.evaluate("e => getComputedStyle(e).userSelect !== 'none'")
    for menu in ("#presentationMode", "#pageRotateCw", "#pageRotateCcw"):  # menu "»" do PDF.js
        assert v.locator(menu).count() == 1, menu
        assert v.locator(menu).get_attribute("hidden") is None, menu


# ----------------------------------------------------------------------------- no SAA29


def test_sessao_vencida_no_meio_da_leitura_se_renova(pagina, servidor, acesso_vence):
    abrir(pagina, servidor + A)
    acesso_vence()
    status = pagina.evaluate(
        "async (u) => (await document.getElementById('quadro').contentWindow.fetch(u)).status",
        "/manuais/arquivo/" + f.DOC_B,
    )
    assert status == 200  # é por este fetch que o PDF.js busca as páginas


def test_link_com_a_sessao_vencida_chega_ao_mesmo_ponto(pagina, servidor, acesso_vence):
    v = abrir(pagina, servidor + A)
    link(v, "exato").wait_for(state="attached")
    acesso_vence()
    link(v, "exato").click()
    esperar_chegada(pagina, B)
    assert pagina_atual(pagina) == 2
    assert topo_visivel(pagina) == pytest.approx(400, abs=2)


def test_conexao_interrompida_nao_encerra_a_sessao(pagina, servidor, acesso_vence):
    """LC-118: ao trocar de página, o navegador corta a renovação que estava em curso."""
    abrir(pagina, servidor + A)
    saidas = []
    pagina.on("request", lambda r: saidas.append(r.url) if r.url.endswith("/auth/logout") else None)
    usuario = "() => localStorage.getItem('saa29_user')"

    acesso_vence()
    pagina.route("**/auth/refresh", lambda rota: rota.abort())
    erro = pagina.evaluate("() => apiFetch('/auth/me').then(() => '', (e) => e.message)")
    assert erro == "Falha de conexão ao renovar a sessão."
    assert pagina.evaluate(usuario)

    pagina.unroute("**/auth/refresh")
    assert pagina.evaluate("() => apiFetch('/auth/me').then((u) => u.id)")  # a renovação volta a valer
    pagina.route("**/auth/me", lambda rota: rota.abort())
    with pagina.expect_event("requestfailed", lambda r: r.url.endswith("/auth/me")):
        pagina.goto(servidor + "/dashboard")
    pagina.wait_for_timeout(300)
    assert pagina.url.endswith("/dashboard") and pagina.evaluate(usuario)
    assert saidas == []


def test_miniaturas_aparecem_sob_a_csp(pagina, servidor):
    v = abrir(pagina, servidor + B)
    v.locator("#viewsManagerToggleButton").click()
    imagem = v.locator("#thumbnailsView img[src^='data:image/png']").first
    imagem.wait_for(state="attached")
    assert imagem.evaluate("async (i) => (await i.decode(), i.naturalWidth)") > 0


def test_tema_do_saa29_vale_no_visualizador(pagina, servidor):
    pagina.goto(servidor + "/manuais")
    pagina.evaluate("localStorage.setItem('saa29_theme', 'dark')")
    v = abrir(pagina, servidor + B)
    assert v.locator("html").evaluate("e => getComputedStyle(e).colorScheme") == "dark"


def test_baixar_o_pdf(pagina, servidor, acervo):
    v = abrir(pagina, servidor + B)
    with pagina.expect_download() as baixado:
        v.locator("#downloadButton").click()
    assert baixado.value.suggested_filename == "DOC_B1.PDF"
    assert open(baixado.value.path(), "rb").read() == (acervo / f.DOC_B).read_bytes()


def test_barra_do_leitor_nao_corta_os_botoes(pagina, servidor):
    abrir(pagina, servidor + B)
    barra = pagina.locator("header.barra").bounding_box()
    botao = pagina.locator("#abrir-referencias").bounding_box()
    assert botao["y"] >= barra["y"] + 4
    assert botao["y"] + botao["height"] <= barra["y"] + barra["height"] - 4
