"""Panes de duas oficinas na tela: etiquetas, abertura, consulta e mudança de oficina."""

CONJUNTO = "TESTE-CONJUNTO"


def _linha(p, texto):
    return p.locator("#panes-table-body tr", has_text=texto)


def _pills(local):
    return local.locator(".oficina-pill").all_inner_texts()


def _abrir_pane(p, descricao, oficina=None, conjunto=()):
    p.click("#btn-registrar-pane")
    p.locator("#grid-aeronaves button").first.click()
    if oficina:
        p.select_option("#oficinaInput", oficina)
    for outra in conjunto:
        p.locator(f'#conjuntoCaixas input[value="{outra}"]').check()
    p.fill("#descricaoInput", descricao)
    p.click("#btnSalvarPane")
    _linha(p, descricao).wait_for()


def test_cada_um_ve_as_panes_da_sua_oficina(abrir):
    enc = abrir("t.enc", "/panes")
    _linha(enc, "TESTE-ELT").wait_for()
    assert _pills(_linha(enc, "TESTE-ELT")) == ["ELT"] and _pills(_linha(enc, "TESTE-ELE")) == ["ELE"]
    assert _pills(_linha(enc, CONJUNTO)) == ["ELE", "ELT"]
    faixa = "tr => getComputedStyle(tr.cells[0]).backgroundImage"
    assert _linha(enc, "TESTE-ELT").evaluate(faixa) != _linha(enc, "TESTE-ELE").evaluate(faixa)

    # A coluna Seção aparece para todos; a descrição fica sem etiqueta.
    bet = abrir("t.mant.bet", "/panes")
    _linha(bet, "TESTE-ELT").wait_for()
    assert "TESTE-ELE" not in bet.locator("#panes-table-body").inner_text()
    assert _pills(_linha(bet, "TESTE-ELT").locator("td").nth(1)) == ["ELT"] and _pills(_linha(bet, CONJUNTO)) == ["ELE", "ELT"]


def test_pane_de_outra_oficina_nao_e_encontrada(abrir):
    bei = abrir("t.mant.bei", "/panes")
    _linha(bei, "TESTE-ELE").click()
    bei.locator("#det-id", has_text="/ELE/").wait_for()
    bet = abrir("t.mant.bet", bei.url[bei.url.index("/panes/"):])
    bet.get_by_text("Pane não encontrada").first.wait_for()
    assert "TESTE-ELE" not in bet.locator("body").inner_text() and bet.locator("#btn-concluir").count() == 0


def test_abertura_pergunta_a_oficina_so_a_quem_atua_em_duas(abrir):
    p = abrir("t.mant.bei", "/panes")
    p.click("#btn-registrar-pane")
    p.locator("#grid-aeronaves button").first.click()
    p.locator('#conjuntoCaixas input[value="ELT"]').wait_for()
    assert p.input_value("#oficinaInput") == "ELE" and p.locator("#oficinaInput option").count() == 1
    responsaveis = "#mantenedorResponsavelSelect"
    p.locator(f"{responsaveis} option", has_text="TESTE Mantenedor ELE").wait_for(state="attached")
    assert p.locator(f"{responsaveis} option", has_text="TESTE Mantenedor ELT").count() == 0
    # Em conjunto, quem atua na outra também pode receber a pane.
    p.locator('#conjuntoCaixas input[value="ELT"]').check()
    p.locator(f"{responsaveis} option", has_text="TESTE Mantenedor ELT").first.wait_for(state="attached")
    assert p.locator('#sistemaInput optgroup[label="Mais usados"]').count() == 1

    enc = abrir("t.enc", "/panes")
    _abrir_pane(enc, "Aberta pelo Encarregado", "ELT", ["ELE"])
    assert _pills(_linha(enc, "Aberta pelo Encarregado")) == ["ELT", "ELE"]


def test_quem_so_consulta_nao_ve_os_botoes(abrir):
    p = abrir("t.consulta", "/panes")
    _linha(p, "TESTE-ELE").click()
    p.locator("#det-consulta-alerta", has_text="Você só consulta").wait_for()
    for botao in ("#btn-concluir", "#btn-delegar", "#btn-mudar-oficina", "#btn-salvar-comentarios", "#formUpload"):
        assert p.locator(botao).is_hidden(), botao
    assert p.locator("#resolucao-texto").is_disabled()


def test_mudar_de_oficina_e_concluir_dizendo_quem_resolveu(abrir):
    p = abrir("t.enc", "/panes")
    _abrir_pane(p, "Transponder intermitente", "ELT")
    _linha(p, "Transponder intermitente").click()
    p.click("#btn-mudar-oficina")
    p.locator('#mudar-caixas input[value="ELE"]').check()
    p.fill("#mudar-motivo", "Equipamento trocado, sem efeito.")
    p.locator("#formMudarOficina button[type=submit]").click()
    p.locator("#lista-mudancas li", has_text="ELT → ELT e ELE").wait_for()
    assert _pills(p.locator("#det-oficinas")) == ["ELT", "ELE"]

    p.fill("#resolucao-texto", "Refeita a emenda do conector.")
    p.click("#btn-concluir")
    p.get_by_text("Diga qual oficina resolveu a pane.").wait_for()
    p.select_option("#oficina-resolveu", "ELE")
    p.click("#btn-concluir")
    p.locator("#det-assinatura", has_text="TEN").wait_for()
    assert _pills(p.locator("#det-assinatura")) == ["ELE"]


def test_pane_passada_adiante_sai_da_lista_e_fica_em_passadas(abrir):
    p = abrir("t.enc.bei", "/panes")
    _abrir_pane(p, "Tomada auxiliar sem energia")
    _linha(p, "Tomada auxiliar sem energia").click()
    p.click("#btn-mudar-oficina")
    p.locator('#mudar-caixas input[value="ELE"]').uncheck()
    p.locator('#mudar-caixas input[value="ELT"]').check()
    p.fill("#mudar-motivo", "Fiação perfeita até o conector.")
    p.locator("#formMudarOficina button[type=submit]").click()
    # A pane que a oficina passou continua para consulta, sem os botões.
    p.locator("#det-consulta-alerta", has_text="Eletrônica").wait_for()
    assert p.locator("#btn-concluir").is_hidden()
    # Resolvida pela outra, quem passou vê a ação corretiva e quem assinou.
    bet = abrir("t.mant.bet", p.url[p.url.index("/panes/"):])
    bet.fill("#resolucao-texto", "Trocado o relé.")
    bet.click("#btn-concluir")
    bet.locator("#det-assinatura", has_text="TMB").wait_for()
    p.reload()
    p.locator("#det-assinatura", has_text="TMB").wait_for()
    assert p.input_value("#resolucao-texto") == "Trocado o relé." and p.locator("#resolucao-texto").is_disabled()
    p.goto(p.url[: p.url.index("/panes/")] + "/panes")
    _linha(p, "TESTE-ELE").wait_for()
    assert _linha(p, "Tomada auxiliar").count() == 0
    p.select_option("#filter-status", "PASSADAS")
    _linha(p, "Tomada auxiliar").wait_for()
    assert p.locator("#panes-table-body tr").count() == 1


def test_frota_diz_que_ha_pendencia_em_outra_oficina_sem_dizer_qual(abrir):
    p = abrir("t.enc", "/frota")
    p.locator("#frota-table-body .oficina-pill").first.wait_for()
    assert p.locator(".pendencia-outra").count() == 0
    bet = abrir("t.mant.bet", "/frota")
    bet.locator(".pendencia-outra").first.wait_for()
    assert bet.locator("#frota-table-body .oficina-pill").count() == 0


def test_celular_pergunta_a_oficina_e_mostra_a_pane(abrir):
    tela = {"viewport": {"width": 390, "height": 800}}
    p = abrir("t.enc", "/m/", **tela)
    p.locator('a[href^="/m/aeronave/"]').first.click()
    p.wait_for_url("**/m/aeronave/*")
    raiz, aeronave = p.url.split("/m/aeronave/")
    nova = f"{raiz}/m/pane/nova?aeronave_id={aeronave.split('?')[0]}"
    # A sessão guardada no login é conferida: o acesso pode ter mudado depois dele.
    p.evaluate("""() => {
        const s = JSON.parse(localStorage.getItem("saa29_user"));
        localStorage.setItem("saa29_user", JSON.stringify({ ...s, oficinas: ["ELT"], oficinas_ativas: s.oficinas_ativas.slice(0, 1) }));
    }""")
    p.goto(nova)
    p.locator('#pane-nova-oficina option[value="ELE"]').wait_for(state="attached")
    p.select_option("#pane-nova-oficina", "ELE")
    p.fill("#pane-nova-descricao", "Relato pelo celular")
    p.click("#btn-pane-nova-submit")
    p.locator("#pane-detalhe-codigo", has_text="/ELE/").wait_for()
    assert _pills(p.locator("#pane-detalhe-oficinas")) == ["ELE"]
    so_uma = abrir("t.mant.bei", p.url[p.url.index("/m/pane/"):], **tela)
    so_uma.locator("#btn-pane-concluir").wait_for()
    assert so_uma.locator("#pane-concluir-oficina").is_hidden()
