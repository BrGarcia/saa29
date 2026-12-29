"""Ciência de Alterações no Chrome: motivo, observação e um cartão por troca."""

import re

import pytest

LISTA = '.enc-oficina:first-child .enc-categoria[data-categoria="INVENTARIO"]'

POSICAO = """async () => {
    for (const a of await apiFetch("/aeronaves/")) {
        const p = (await apiFetch(`/equipamentos/inventario/${a.id}`))
            .find((p) => p.part_number === "TESTE-ELT-01" && p.numero_serie);
        if (p) return { aeronave_id: a.id, slot_id: p.slot_id, numero_serie_real: p.numero_serie };
    }
}"""
AJUSTAR = """(body) => apiFetch("/equipamentos/inventario/ajuste", { method: "POST", body })"""


@pytest.fixture()
def trocar(abrir):
    """Trocas seguidas na mesma posição, feitas por um Mantenedor da Eletrônica. No fim, a peça
    original volta: os outros testes contam com ela."""
    mant = abrir("t.mant.bet", "/inventario")
    mant.wait_for_function("typeof apiFetch === 'function'")
    original = mant.evaluate(POSICAO)

    def _trocar(*seriais: str) -> None:
        for sn in seriais:
            assert mant.evaluate(AJUSTAR, {**original, "numero_serie_real": sn})["sucesso"]

    yield _trocar
    _trocar(original["numero_serie_real"])


def _cartao(pagina, sn: str):
    return pagina.locator(f"{LISTA} .enc-card", has_text=re.compile(rf"Entrou: S/N {sn}$", re.M))


def test_o_que_foi_escrito_sobrevive_a_ciencia_de_outro_cartao_e_ao_desfazer(abrir, trocar):
    trocar("NAV-A", "NAV-B")
    enc = abrir("t.enc", "/encarregado")
    a, b = _cartao(enc, "NAV-A"), _cartao(enc, "NAV-B")
    b.wait_for()
    assert "Saiu: S/N NAV-A → Entrou: S/N NAV-B" in b.inner_text()
    assert enc.locator(f"{LISTA} .enc-card", has_text="NAV-A").count() == 2, "Um cartão por troca."

    a.locator("select").select_option("TROCA_EXPERIMENTAL")
    b.locator("select").select_option("PANE_CONFIRMADA")
    b.locator("input").fill("Sem áudio")
    pendentes = int(enc.locator("#enc-total").inner_text())
    a.locator(".enc-btn-visto").click()
    b.locator("input").evaluate("(c) => { c.focus(); c.setSelectionRange(99, 99); }")
    b.locator("input").press_sequentially(" na fonia", delay=60)  # escreve enquanto a lista recarrega
    a.wait_for(state="detached")
    enc.wait_for_function(f"document.getElementById('enc-total').textContent === '{pendentes - 1}'")
    assert b.locator("input").input_value() == "Sem áudio na fonia"
    assert b.locator("select").input_value() == "PANE_CONFIRMADA"
    assert enc.evaluate("document.activeElement.dataset.campo") == "observacao", "O cursor continua no campo."

    enc.click("#enc-undo-btn")
    a.wait_for()
    enc.wait_for_function(f"document.getElementById('enc-total').textContent === '{pendentes}'")
    assert a.locator("select").input_value() == "TROCA_EXPERIMENTAL"
    assert "enc-card-saindo" not in a.get_attribute("class")


def test_todos_leva_o_que_foi_escrito(abrir, trocar):
    trocar("NAV-C")
    enc = abrir("t.enc", "/encarregado")
    c = _cartao(enc, "NAV-C")
    c.wait_for()
    c.locator("input").fill("Peça da reserva")
    total = enc.locator(f"{LISTA} .enc-categoria-contador").inner_text()
    textos, corpos = [], []
    enc.on("dialog", lambda d: (textos.append(d.message), d.accept()))
    enc.on("request", lambda r: corpos.append(r.post_data_json) if r.url.endswith("/ciencia/lote") else None)
    enc.locator(f"{LISTA} .enc-btn-todos").click()
    enc.locator(f"{LISTA} .estado-vazio").wait_for()
    assert "Preenchidos: 1." in textos[0]
    assert [x["observacao"] for x in corpos[0]["anotacoes"]] == ["Peça da reserva"]
    assert re.search(rf"em {total} ite(m|ns) ", enc.locator("#enc-undo-texto").inner_text())
    enc.click("#enc-undo-btn")
    c.wait_for()


def test_campos_so_para_quem_da_ciencia_e_cabem_no_celular(abrir):
    mant = abrir("t.mant.bet", "/encarregado")
    mant.locator(f"{LISTA} .enc-card").first.wait_for()
    assert mant.locator("[data-campo]").count() == 0 and mant.locator(".enc-ajuda:visible").count() == 0

    enc = abrir("t.enc", "/encarregado", viewport={"width": 390, "height": 844})
    enc.locator(f"{LISTA} .enc-card").first.wait_for()
    assert enc.locator(f"{LISTA} .enc-ajuda").is_visible()
    assert enc.evaluate("document.documentElement.scrollWidth <= innerWidth")
    motivos = enc.locator('[data-campo="motivo"]')
    assert motivos.count() == enc.locator('[data-categoria="INVENTARIO"] .enc-card').count()
    assert motivos.first.locator("option").all_inner_texts() == [
        "Motivo (opcional)", "Retirada temporária", "Troca experimental", "Pane confirmada", "Correção de S/N"]
