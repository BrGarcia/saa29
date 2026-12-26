"""Pedidos, Calendário, Dashboard e Ciência de duas oficinas, na tela."""

from tests.navegador_oficinas.test_nav_equipamentos import _foto, _pills


def test_pedidos_com_etiqueta_e_sem_oficina(abrir):
    enc = abrir("t.enc", "/pedidos")
    linhas = enc.locator("#pedidos-body .pedido-expanded", has_text="TESTE-")
    linhas.first.wait_for()
    assert sorted(_pills(linhas)) == ["ELE", "ELT", "Sem oficina"]
    _foto(enc, "pedidos_enc")

    # P/N cadastrado: a oficina vem dele. Fora do cadastro e em branco: é das duas.
    for numero, pn, oficina in (("T-1", "TESTE-ELE-01", "Elétrica"), ("T-2", "FITA", "Sem oficina")):
        enc.click("#btn-novo-pedido")
        enc.select_option("#input-aeronave", index=1)
        enc.fill("#input-part-number", pn)
        enc.fill("#input-nomenclatura", "Novo")
        enc.fill("#input-numero-pedido", numero)
        enc.click("#btn-salvar-pedido")
        enc.locator(".toast", has_text=f"Oficina: {oficina}.").wait_for()
    _foto(enc, "pedido_novo")
    # Trocar só o P/N troca a oficina, sem mexer no campo dela.
    for pn, oficina in (("TESTE-ELT-01", "Eletrônica"), ("TESTE-ELE-01", "Elétrica")):
        enc.locator("#pedidos-body .pedido-expanded", has_text="T-1").locator('[data-action="alterar"]').click()
        enc.fill("#input-part-number", pn)
        enc.click("#btn-salvar-pedido")
        enc.locator(".toast", has_text=f"Pedido atualizado. Oficina: {oficina}.").wait_for()

    bet = abrir("t.mant.bet", "/pedidos")
    bet.locator("#pedidos-body .pedido-expanded").first.wait_for()
    texto = bet.locator("#pedidos-body").inner_text()
    assert "TESTE-ELE" not in texto and "T-1" not in texto and "T-2" in texto
    assert _pills(bet.locator("#pedidos-body")) == ["Sem oficina", "Sem oficina"]


def test_dashboard_com_a_parte_de_cada_oficina(abrir):
    enc = abrir("t.enc", "/dashboard")
    enc.locator("#stat-panes-abertas .partes-oficinas").wait_for()
    assert _pills(enc.locator("#stat-panes-abertas")) == ["ELT", "ELE"]
    total = int(enc.locator("#val-panes-abertas").inner_text())
    partes = [int(t.split()[-1]) for t in enc.locator("#stat-panes-abertas .parte-oficina").all_inner_texts()]
    assert max(partes) < total < sum(partes), "A pane em conjunto conta uma vez no total."
    assert _pills(enc.locator("#card-vencimentos")) == ["ELT", "ELE"] * 4
    _foto(enc, "dashboard_enc")

    bet = abrir("t.mant.bet", "/dashboard")
    bet.locator("#panes-criticas-list a").first.wait_for()
    assert bet.locator(".partes-oficinas").count() == 0
    assert "TESTE-ELE" not in bet.locator("body").inner_text()


def test_ciencia_separada_por_oficina(abrir):
    enc = abrir("t.enc", "/encarregado")
    inventario = enc.locator('.enc-categoria[data-categoria="INVENTARIO"]')
    inventario.nth(1).locator(".enc-card").first.wait_for()
    assert [t.split()[0] for t in enc.locator(".enc-oficina-titulo").all_inner_texts()] == ["Eletrônica", "Elétrica"]
    da_bei = inventario.nth(1).locator(".enc-card").count()
    _foto(enc, "ciencia_enc")

    textos = []
    enc.on("dialog", lambda d: (textos.append(d.message), d.accept()))
    inventario.nth(0).locator(".enc-btn-todos").click()
    inventario.nth(0).locator(".estado-vazio").wait_for()
    assert "Inventário da Eletrônica" in textos[0]
    assert inventario.nth(1).locator(".enc-card").count() == da_bei, "A Elétrica continua pendente."
    enc.click("#enc-undo-btn")
    inventario.nth(0).locator(".enc-card").first.wait_for()

    bei = abrir("t.enc.bei", "/encarregado")
    bei.locator(".enc-card").first.wait_for()
    assert bei.locator(".enc-oficina").count() == 1 and bei.locator(".enc-oficina-titulo").is_hidden()
    assert "TESTE-ELT" not in bei.locator("#enc-oficinas").inner_text()


def test_calendario_so_com_os_vencimentos_de_quem_ve(abrir):
    enc = abrir("t.enc", "/calendario")
    enc.click('.calendar-view-btn[data-view="year"]') if enc.locator('.calendar-view-btn[data-view="year"]').count() else None
    dados = enc.evaluate("""async () => {
        const fim = new Date(Date.now() + 300 * 864e5).toISOString();
        const url = `/api/v1/calendario/eventos?start_date=${new Date().toISOString()}&end_date=${fim}`;
        return (await apiFetch(url)).filter((e) => e.source === "vencimento" && e.title.includes("TESTE")).map(eventLabel);
    }""")
    assert len(dados) == 2 and dados[0].startswith("ELE · Venc.") and dados[1].startswith("ELT · Venc.")
