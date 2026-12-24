"""Favoritos, recentes e anotações no Chrome, inclusive com dois militares no mesmo navegador."""

import json
import re

import fabrica_pdf as f

A = "/manuais/doc/" + f.DOC_A
B = "/manuais/doc/" + f.DOC_B


def abrir(pagina, endereco):
    pagina.goto(endereco)
    pagina.wait_for_selector("html[data-pronto='1']")
    return pagina.frame_locator("#quadro")


def pagina_atual(pagina):
    return pagina.evaluate(
        "() => document.getElementById('quadro').contentWindow"
        ".PDFViewerApplication.pdfViewer.currentPageNumber"
    )


def ir_para(pagina, n):
    """Vai à página e espera a posição chegar ao servidor."""
    with pagina.expect_response(
        lambda r: "/api/leituras" in r.url and "posicao" in (r.request.post_data or "")
    ):
        pagina.evaluate(
            "(n) => { document.getElementById('quadro').contentWindow"
            ".PDFViewerApplication.pdfViewer.currentPageNumber = n; }",
            n,
        )


def itens(pagina):
    return [x.split("\n")[0] for x in pagina.locator("li.com-acao").all_inner_texts()]


def guardadas(pagina, servidor):
    r = pagina.context.request.get(servidor + "/manuais/api/anotacoes", params={"doc": f.DOC_B})
    return [a["dados"] for a in r.json()["anotacoes"]]


def esperar_guardadas(pagina, tipos):
    pagina.wait_for_function(
        "(n) => document.documentElement.dataset.anotacoesGuardadas === String(n)", arg=len(tipos)
    )


# ----------------------------------------------------------------------------- favoritos e recentes


def test_estrela_lista_e_remocao(pagina, servidor):
    pagina.goto(servidor + "/manuais/manual/MAN_B_0002")
    pagina.click(".estrela")
    pagina.wait_for_selector(".estrela[aria-pressed='true']")
    abrir(pagina, servidor + B)
    pagina.click(".estrela")
    pagina.wait_for_selector(".estrela[aria-pressed='true']")

    pagina.goto(servidor + "/manuais/favoritos")
    assert itens(pagina) == ["MAN B · Manual sintético B", "MAN B · Documento sintético B1"]
    pagina.locator("[data-remover='favoritos']").first.click()
    pagina.wait_for_function("() => document.querySelectorAll('li.com-acao').length === 1")
    assert pagina.locator(".aba[aria-current] .n").inner_text() == "1"


def test_reabre_na_pagina_em_que_parou_e_o_outro_militar_na_primeira(
    pagina, servidor, trocar_de_militar
):
    abrir(pagina, servidor + B)
    ir_para(pagina, 3)
    pagina.goto(servidor + "/manuais/recentes")
    assert itens(pagina) == ["MAN B · Documento sintético B1"]
    pagina.locator("li.com-acao a").click()
    pagina.wait_for_selector("html[data-pronto='1']")
    assert pagina_atual(pagina) == 3

    trocar_de_militar()
    abrir(pagina, servidor + B)
    assert pagina_atual(pagina) == 1


def test_sair_logo_depois_de_rolar_nao_perde_o_ponto(pagina, servidor):
    abrir(pagina, servidor + B)
    pagina.evaluate(
        "() => { document.getElementById('quadro').contentWindow"
        ".PDFViewerApplication.pdfViewer.currentPageNumber = 4; }"
    )
    pagina.wait_for_function("() => location.hash.startsWith('#page=4')")
    pagina.goto(servidor + "/manuais")  # antes dos 3 segundos de espera
    abrir(pagina, servidor + B)
    assert pagina_atual(pagina) == 4


def test_limpar_historico_pede_segundo_clique(pagina, servidor):
    with pagina.expect_response(lambda r: "/api/leituras" in r.url):
        abrir(pagina, servidor + A)
    pagina.goto(servidor + "/manuais/historico")
    limpar = pagina.locator("button[data-remover='leituras']", has_text="Limpar")
    botao = pagina.locator("p button[data-remover='leituras']")
    limpar.click()
    assert "de novo" in botao.inner_text() and len(itens(pagina)) == 1
    botao.click()
    pagina.get_by_text("Nenhum documento aberto ainda").wait_for()


def test_importar_favoritos_e_filtrar(pagina, servidor, tmp_path):
    arquivo = tmp_path / "favoritos.json"
    lista = [{"tipo": "doc", "id": x} for x in (f.DOC_A, f.DOC_B, "SUMIU/X.PDF")]
    arquivo.write_text(json.dumps({"favoritos": lista}), "utf-8")
    pagina.goto(servidor + "/manuais/favoritos")
    pagina.set_input_files("[data-importar]", arquivo)
    pagina.get_by_text("2 favoritos importados; 1 não está no acervo.").wait_for()
    assert "SUMIU/X.PDF" in pagina.locator(".fora-do-acervo").inner_text()
    pagina.get_by_text("Atualizar a lista").click()
    pagina.wait_for_selector("li.com-acao")
    assert len(itens(pagina)) == 2


def test_telas_pessoais_a_375px_sem_rolagem_horizontal(pagina, servidor):
    pagina.set_viewport_size({"width": 375, "height": 740})
    abrir(pagina, servidor + B)
    pagina.click(".estrela")
    pagina.wait_for_selector(".estrela[aria-pressed='true']")
    for tela in ("favoritos", "recentes", "historico", "anotacoes"):
        pagina.goto(f"{servidor}/manuais/{tela}")
        sobra = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        assert pagina.evaluate(sobra) <= 0, tela


# ----------------------------------------------------------------------------- anotações


def _camada(v, n=1):
    return v.locator(f".page[data-page-number='{n}'] .annotationEditorLayer")


def desenhar(pagina, v, dy=0):
    v.locator("#editorInkButton").click()
    caixa = _camada(v).bounding_box()
    x, y = caixa["x"] + 150, caixa["y"] + 300 + dy
    pagina.mouse.move(x, y)
    pagina.mouse.down()
    pagina.mouse.move(x + 120, y + 40, steps=6)
    pagina.mouse.move(x + 200, y - 20, steps=6)
    pagina.mouse.up()
    return caixa


def anotar_texto(pagina, v, caixa, texto):
    v.locator("#editorFreeTextButton").click()
    pagina.mouse.click(caixa["x"] + 150, caixa["y"] + 450)
    pagina.wait_for_function(
        "() => document.getElementById('quadro').contentDocument.activeElement?.isContentEditable"
    )
    pagina.keyboard.type(texto)
    pagina.mouse.click(caixa["x"] + 420, caixa["y"] + 590)  # sai da edição da nota


def test_desenho_e_nota_voltam_so_para_quem_anotou(pagina, servidor, trocar_de_militar):
    v = abrir(pagina, servidor + B)
    # imagem e assinatura não voltam numa nova sessão: ficam escondidas
    for botao in ("#editorStampButton", "#editorSignatureButton", "#editorCommentButton"):
        assert v.locator(botao).is_hidden(), botao
    caixa = desenhar(pagina, v)
    anotar_texto(pagina, v, caixa, "verificar torque")
    esperar_guardadas(pagina, [3, 15])
    antes = guardadas(pagina, servidor)
    assert sorted(a["annotationType"] for a in antes) == [3, 15]

    pagina.reload()
    pagina.wait_for_selector("html[data-pronto='1']")
    v.locator(".inkEditor").first.wait_for(state="attached")
    assert v.locator(".inkEditor").count() == 1
    assert v.locator(".freeTextEditor").inner_text().replace("\xa0", " ") == "verificar torque"
    gravacoes = []
    pagina.on("request", lambda r: gravacoes.append(r) if r.method == "PUT" and "/anotacoes" in r.url else None)
    pagina.wait_for_timeout(4000)  # mais de um ciclo: só abrir não grava nem duplica
    assert gravacoes == [] and guardadas(pagina, servidor) == antes

    trocar_de_militar()
    v = abrir(pagina, servidor + B)
    pagina.wait_for_selector("html[data-anotacoes-restauradas]")
    assert v.locator(".inkEditor, .freeTextEditor").count() == 0
    pagina.goto(servidor + "/manuais/anotacoes")
    assert itens(pagina) == []


def test_realce_volta_ao_reabrir(pagina, servidor):
    v = abrir(pagina, servidor + B)
    trecho = v.locator(".page[data-page-number='1'] .textLayer span", has_text="Documento B1").first
    caixa = trecho.bounding_box()
    v.locator("#editorHighlightButton").click()
    meio = caixa["y"] + caixa["height"] / 2
    pagina.mouse.move(caixa["x"] + 2, meio)
    pagina.mouse.down()
    pagina.mouse.move(caixa["x"] + caixa["width"] - 2, meio, steps=10)
    pagina.mouse.up()
    esperar_guardadas(pagina, [9])
    abrir(pagina, servidor + "/manuais/doc/" + f.DOC_A)
    abrir(pagina, servidor + B)
    v.locator(".highlightEditor").first.wait_for(state="attached")


def test_sair_logo_depois_de_desenhar_guarda_sem_perguntar(pagina, servidor):
    v = abrir(pagina, servidor + B)
    perguntas = []
    pagina.on("dialog", lambda d: (perguntas.append(d.type), d.dismiss()))
    desenhar(pagina, v)  # sem trocar de ferramenta nem esperar
    pagina.goto(servidor + "/manuais/anotacoes")
    pagina.wait_for_selector("li.com-acao")
    assert perguntas == [] and re.search(r"Documento sintético B1", itens(pagina)[0])
    assert [a["annotationType"] for a in guardadas(pagina, servidor)] == [15]


def test_apagar_e_desfazer_no_visualizador(pagina, servidor):
    v = abrir(pagina, servidor + B)
    desenhar(pagina, v)
    esperar_guardadas(pagina, [15])
    v.locator(".inkEditor").first.click()
    pagina.keyboard.press("Delete")
    esperar_guardadas(pagina, [])
    assert guardadas(pagina, servidor) == []
    pagina.keyboard.press("Control+z")
    esperar_guardadas(pagina, [15])


def test_duas_abas_no_mesmo_documento_somam(pagina, servidor):
    outra = pagina.context.new_page()
    v1, v2 = abrir(pagina, servidor + B), abrir(outra, servidor + B)
    desenhar(pagina, v1)
    esperar_guardadas(pagina, [15])
    outra.bring_to_front()
    desenhar(outra, v2, dy=120)
    esperar_guardadas(outra, [15])
    assert len(guardadas(pagina, servidor)) == 2


def test_anotacao_de_pagina_longe_da_tela_nao_se_perde(pagina, servidor):
    v = abrir(pagina, servidor + B)
    desenhar(pagina, v)
    esperar_guardadas(pagina, [15])
    ir_para(pagina, 5)
    abrir(pagina, servidor + B + "#page=5")
    pagina.wait_for_timeout(3500)
    assert len(guardadas(pagina, servidor)) == 1
    ir_para(pagina, 1)
    v.locator(".inkEditor").first.wait_for(state="attached")


def test_outro_militar_entra_com_o_documento_aberto(pagina, servidor, trocar_de_militar):
    """A aba é de quem saiu: a anotação não pode ser gravada para quem entrou."""
    v = abrir(pagina, servidor + B)
    trocar_de_militar()
    desenhar(pagina, v)
    with pagina.expect_response(lambda r: r.request.method == "PUT" and "/anotacoes" in r.url) as r:
        pass
    assert r.value.status == 409
    assert guardadas(pagina, servidor) == []
    pagina.get_by_text("Outro militar entrou").first.wait_for()


def test_anotar_com_a_sessao_vencida(pagina, servidor, acesso_vence):
    v = abrir(pagina, servidor + B)
    acesso_vence()
    desenhar(pagina, v)
    esperar_guardadas(pagina, [15])
    assert len(guardadas(pagina, servidor)) == 1


def test_apagar_as_anotacoes_pela_lista_pede_confirmacao(pagina, servidor):
    v = abrir(pagina, servidor + B)
    desenhar(pagina, v)
    esperar_guardadas(pagina, [15])
    pagina.goto(servidor + "/manuais/anotacoes")
    botao = pagina.locator("li.com-acao .remover")
    botao.click()
    assert botao.inner_text() == "Apagar?" and len(guardadas(pagina, servidor)) == 1
    botao.click()
    pagina.get_by_text("Nenhuma anotação ainda").wait_for()
    assert guardadas(pagina, servidor) == []


def test_sair_logo_depois_de_desenhar_com_outra_aba_usada_no_meio(pagina, servidor):
    """A outra aba troca o token CSRF; ao sair, não há página para repetir um envio recusado."""
    v = abrir(pagina, servidor + B)
    outra = pagina.context.new_page()
    outra.goto(servidor + "/manuais")
    pagina.bring_to_front()
    desenhar(pagina, v)
    pagina.goto(servidor + "/manuais/anotacoes")
    pagina.wait_for_selector("li.com-acao")
    assert [a["annotationType"] for a in guardadas(pagina, servidor)] == [15]


def test_sair_sem_rede_guarda_na_volta_e_so_na_conta_de_quem_anotou(
    pagina, servidor, sessao, trocar_de_militar
):
    v = abrir(pagina, servidor + B)
    gravar = lambda r: r.abort() if r.request.method == "PUT" else r.continue_()  # noqa: E731
    pagina.route("**/api/anotacoes", gravar)
    desenhar(pagina, v)
    pagina.goto(servidor + "/manuais")
    pagina.unroute("**/api/anotacoes", gravar)
    assert guardadas(pagina, servidor) == []

    trocar_de_militar()  # outro usa o mesmo computador antes de ele voltar
    pagina.goto(servidor + "/manuais/anotacoes")
    pagina.wait_for_load_state("networkidle")
    assert itens(pagina) == [] and guardadas(pagina, servidor) == []

    pagina.context.clear_cookies()
    pagina.context.add_cookies(sessao["cookies"])
    v = abrir(pagina, servidor + B)
    v.locator(".inkEditor").first.wait_for(state="attached")
    assert len(guardadas(pagina, servidor)) == 1
    copias = "() => Object.keys(localStorage).filter((x) => x.includes('anotacoes_saida')).length"
    assert pagina.evaluate(copias) == 0


def test_desenho_grande_ao_sair_nao_pergunta_nem_se_perde(pagina, servidor):
    """Acima de 64 KB o navegador não garante o envio de quem está saindo."""
    v = abrir(pagina, servidor + B)
    perguntas = []
    pagina.on("dialog", lambda d: (perguntas.append(d.type), d.dismiss()))
    caixa = desenhar(pagina, v)
    esperar_guardadas(pagina, [15])
    pagina.evaluate(
        """() => {
          const app = document.getElementById("quadro").contentWindow.PDFViewerApplication;
          const ui = app.pdfViewer._layerProperties.annotationEditorUIManager;
          const [ed] = [...ui.getEditors(0)];
          const original = ed.serialize.bind(ed);
          ed.serialize = (x) => ({ ...original(x), enchimento: "x".repeat(90000) });
        }"""
    )
    assert caixa
    pagina.goto(servidor + "/manuais/anotacoes")
    pagina.wait_for_load_state("networkidle")
    assert perguntas == [] and len(guardadas(pagina, servidor)[0]["enchimento"]) == 90000
