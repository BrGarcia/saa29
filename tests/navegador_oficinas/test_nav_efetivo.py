"""Acesso por oficina na tela Efetivo."""


def _marcados(modal, campo):
    return modal.locator(f"[data-{campo}]:checked").evaluate_all(f"els => els.map(e => e.dataset.{campo})")


def test_especialidade_sugere_a_oficina_e_as_consultas_vem_desmarcadas(abrir):
    p = abrir("t.admin", "/efetivo")
    p.locator("#efetivo-table-body tr", has_text="TESTE Encarregado das duas").locator(".oficina-pill").nth(1).wait_for()
    p.click("#btn-add-membro")
    modal = p.locator("#modal-membro")
    p.select_option("#espInput", "BEI")
    assert _marcados(modal, "atua") == ["ELE"] and _marcados(modal, "janela") == []
    assert modal.locator('[data-consulta-de="ELE"]').is_hidden()

    for campo, valor in (("posto", "Sgt"), ("nome", "Sgt Novo da ELE"), ("trigrama", "NVB"), ("nip", "novo.bei"), ("pass", "senha-1")):
        p.fill(f"#{campo}Input", valor)
    p.select_option("#funcaoInput", "MANTENEDOR")
    modal.locator('[data-consulta-de="ELT"] [data-janela="PANES"]').check()
    p.click("#btnSalvarMembro")
    linha = p.locator("#efetivo-table-body tr", has_text="Sgt Novo da ELE")
    linha.wait_for()
    assert linha.locator(".oficina-pill").all_inner_texts() == ["ELE"]

    # Reabrir mostra o que foi gravado; sem oficina marcada, não salva.
    linha.locator('button[title="Editar"]').click()
    modal = p.locator("#modal-editar-membro")
    assert _marcados(modal, "atua") == ["ELE"] and _marcados(modal, "janela") == ["PANES"]
    modal.locator('[data-atua="ELE"]').uncheck()
    p.click("#btnSalvarEdicao")
    p.get_by_text("Marque em qual oficina o militar atua.").wait_for()
    modal.locator('[data-atua="ELT"]').check()
    p.click("#btnSalvarEdicao")
    modal.wait_for(state="hidden")
    linha.locator(".oficina-pill", has_text="ELT").wait_for()
    assert linha.locator(".oficina-pill").all_inner_texts() == ["ELT"]


def test_o_efetivo_e_aberto_a_todos(abrir):
    p = abrir("t.mant.bei", "/efetivo")
    p.locator("#efetivo-table-body tr", has_text="TESTE Mantenedor ELT com consulta").wait_for()
    assert p.locator("#btn-add-membro").is_hidden()
