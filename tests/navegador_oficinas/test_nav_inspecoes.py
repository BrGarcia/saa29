"""Inspeção de duas oficinas na tela: cartões, Finalizar, incluir oficina, documentos e Configurações."""

from tests.navegador_oficinas.test_nav_equipamentos import _foto, _pills


def _abrir_ficticia(p):
    """Abre a inspeção dos dados fictícios a partir da lista."""
    p.locator("#lista-inspecoes a.card", has_text="TESTE").last.click()
    p.locator("#tabela-tarefas-body tr").first.wait_for()
    return p.locator("#tabela-tarefas-body tr")


def _responder(p):
    """Aceita os popups e guarda o texto de cada um."""
    textos = []
    p.on("dialog", lambda d: (textos.append(d.message), d.accept()))
    return textos


def _cumprir(p, titulo):
    linha = p.locator("#tabela-tarefas-body tr", has_text=titulo)
    linha.locator(".btn-executar").click()
    p.click("#btnSalvarTarefa")
    linha.locator("span", has_text="CONCLUIDA").wait_for()


def test_encarregado_ve_as_duas_e_o_mantenedor_so_a_dele(abrir):
    enc = abrir("t.enc", "/inspecoes")
    cartao = enc.locator("#lista-inspecoes a.card", has_text="TESTE").last
    cartao.wait_for()
    assert _pills(cartao) == ["BET", "BEI"] and "BET 0/2" in cartao.inner_text().replace("\n", " ")
    _foto(enc, "inspecoes_lista_enc")
    linhas = _abrir_ficticia(enc)
    assert _pills(linhas) == ["BET", "BET", "BEI"]
    # Um documento por oficina, checklist só da que tem, e os obrigatórios seguram o Finalizar.
    assert [t.strip() for t in enc.locator("[data-documento]").all_inner_texts()] == [
        "Imprimir (Checklist) BET", "Imprimir (PDF) BET", "Imprimir (PDF) BEI"]
    assert enc.locator("[data-finalizar]").count() == 2 and enc.locator("[data-finalizar]:enabled").count() == 0
    _foto(enc, "inspecao_enc")

    bet = abrir("t.mant.bet", "/inspecoes")
    linhas = _abrir_ficticia(bet)
    assert linhas.count() == 2 and _pills(linhas) == [] and "TESTE-BEI" not in bet.content()
    assert [b.get_attribute("data-oficina") for b in bet.locator("[data-documento]").all()] == ["BET", "BET"]
    assert bet.locator("[data-finalizar], #btn-cancelar-inspecao, [data-incluir]").count() == 0
    with bet.expect_download() as baixado:
        bet.click('[data-documento="pdf"]')
    assert baixado.value.suggested_filename.endswith("_BET.pdf")


def test_quem_so_consulta_abre_o_cartao_travado(abrir):
    p = abrir("t.consulta", "/inspecoes")
    _abrir_ficticia(p).filter(has_text="TESTE-BEI").locator(".btn-executar").click()
    assert p.locator("#tarefaStatusInput").is_disabled() and p.locator("#btnSalvarTarefa").is_hidden()


def test_da_abertura_a_liberacao(abrir):
    enc = abrir("t.enc", "/inspecoes")
    enc.click("#btn-nova-inspecao")
    enc.locator("#novaInspecaoTipos option", has_text="TESTE").wait_for(state="attached")
    assert enc.locator("#novaInspecaoOficinas input:checked").count() == 2
    enc.select_option("#novaInspecaoAeronave", index=5)
    enc.select_option("#novaInspecaoTipos", label="TESTE - Inspeção fictícia (10d)")
    enc.uncheck('#novaInspecaoOficinas input[value="BEI"]')
    _foto(enc, "inspecao_nova")
    enc.click("#btnSalvarInspecao")
    enc.wait_for_url("**/detalhes")
    enc.locator("#tabela-tarefas-body tr").first.wait_for()
    endereco = "/inspecoes/" + enc.url.split("/inspecoes/")[1]

    # A Elétrica vê a inspeção, sem cartões, e o Encarregado dela inclui a oficina.
    assert "Sem cartões abertos" in _texto_da_tabela(abrir("t.mant.bei", endereco))
    bei = abrir("t.enc.bei", endereco)
    popups_bei = _responder(bei)
    bei.click('[data-incluir="BEI"]')
    bei.locator("#tabela-tarefas-body tr", has_text="TESTE-BEI").wait_for()
    assert "BEI" in _pills(bei.locator(".partes-oficinas")) and bei.locator("[data-incluir]").count() == 0

    # A BET finaliza com um opcional em aberto; o popup diz o que falta.
    enc.reload()
    popups = _responder(enc)
    _cumprir(enc, "TESTE-BET: teste do rádio")
    enc.click('[data-finalizar="BET"]')
    enc.locator(".parte-oficina", has_text="finalizada em").wait_for()
    assert "1 tarefa(s)" in popups[0] and "Falta finalizar: Elétrica" in popups[0]
    assert enc.locator('[data-finalizar="BET"]').count() == 0
    _foto(enc, "inspecao_finalizada_bet")

    # Cartão extra desfaz a finalização, e o botão volta.
    enc.click("#btn-open-modal-add-tarefa")
    enc.select_option("#addTarefaOficinaInput", "BET")
    enc.fill("#addTarefaTituloInput", "Extra da BET")
    enc.uncheck("#addTarefaObrigatoriaInput")
    enc.click("#btnSalvarAddTarefa")
    enc.locator('[data-finalizar="BET"]').wait_for()
    assert "desfaz a finalização" in popups[1]
    enc.click('[data-finalizar="BET"]')
    enc.locator(".parte-oficina", has_text="finalizada em").wait_for()

    _cumprir(bei, "TESTE-BEI")
    bei.click('[data-finalizar="BEI"]')
    bei.locator("#inspecao-header span", has_text="CONCLUIDA").wait_for()
    assert "É a última oficina" in popups_bei[-1]
    assert bei.locator("[data-finalizar], #btn-cancelar-inspecao").count() == 0


def _texto_da_tabela(p):
    p.locator("#inspecao-header h2").wait_for()
    return p.locator("#tabela-tarefas-body").inner_text()


def test_cartao_do_catalogo_tem_oficina(abrir):
    p = abrir("t.admin", "/configuracoes")
    p.evaluate("openModalCatalogoTarefas()")
    p.click("#btn-nova-tarefa-catalogo")
    p.fill("#tituloTarefaCatalogoInput", "Cartão novo")
    p.click("#btnSalvarTarefaCatalogo")
    assert p.locator("#modal-form-tarefa-catalogo").is_visible(), "Sem oficina, o formulário não segue."
    p.select_option("#oficinaTarefaCatalogoInput", "BEI")
    p.click("#btnSalvarTarefaCatalogo")
    linha = p.locator("#lista-tarefas-catalogo-body tr", has_text="Cartão novo")
    linha.wait_for()
    assert _pills(linha) == ["BEI"]
    p.evaluate("closeModalCatalogoTarefas()")

    # No tipo, a tarefa entra no fim sem a pessoa precisar saber quais posições estão ocupadas.
    p.evaluate("openModalTiposInspecao()")
    p.locator("tr", has_text="Inspeção fictícia").locator(".btn-tarefas-tipo").click()
    p.locator("#lista-tarefas-template-body tr").first.wait_for()
    p.locator("#tarefaCatalogoSelect option", has_text="Cartão novo").wait_for(state="attached")
    p.select_option("#tarefaCatalogoSelect", label="BEI · [Geral] Cartão novo")
    p.uncheck("#tarefaObrigatoriaInput")
    p.click("#btnSalvarTarefaTemplate")
    linha = p.locator("#lista-tarefas-template-body tr", has_text="Cartão novo")
    linha.wait_for()
    assert linha.locator("td").first.inner_text() == "4" and _pills(linha) == ["BEI"]
    _foto(p, "tarefas_do_tipo")
    # Volta ao que os outros testes esperam.
    p.on("dialog", lambda d: d.accept())
    linha.locator(".btn-remover-tarefa").click()
    linha.wait_for(state="detached")


def test_celular_acrescenta_tarefa_na_oficina_escolhida(abrir):
    enc = abrir("t.enc", "/inspecoes")
    _abrir_ficticia(enc)
    id_ = enc.url.split("/inspecoes/")[1].split("/")[0]
    p = abrir("t.enc", f"/m/inspecao/{id_}")
    p.locator(".mobile-task-row").first.wait_for()
    p.click("#btn-checklist-tarefa-extra")
    p.select_option("#extra-oficina", "BEI")
    p.fill("#extra-titulo", "Extra do celular")
    p.click("#btn-tarefa-extra-salvar")
    linha = p.locator(".mobile-task-row", has_text="Extra do celular")
    linha.wait_for()
    assert _pills(linha) == ["BEI"]

    bet = abrir("t.mant.bet", f"/m/inspecao/{id_}")
    bet.locator(".mobile-task-row").first.wait_for()
    bet.click('[data-filtro="todas"]')
    assert "Extra do celular" not in bet.content()
    bet.click("#btn-checklist-tarefa-extra")
    assert bet.locator("#extra-oficina").is_hidden()
