"""Defeitos do celular, etapa 13: LC-09, LC-56, LC-92, LC-95 e LC-109."""

import base64
import os
from pathlib import Path

CELULAR = {"viewport": {"width": 390, "height": 800}}
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def _foto(p, nome):
    """Guarda a tela se SAA29_FOTOS disser onde. Serve para a conferência visual."""
    if pasta := os.environ.get("SAA29_FOTOS"):
        p.screenshot(path=Path(pasta) / f"{nome}.png")


def _aeronave(p, indice=0):
    return p.evaluate("(i) => apiFetch('/aeronaves/').then(a => a.sort((x, y) => x.matricula.localeCompare(y.matricula))[i].id)", indice)


def _aba(p, aeronave, nome):
    p.goto(p.url[: p.url.index("/m/")] + f"/m/aeronave/{aeronave}")
    p.locator(f'.mobile-tab-btn[data-tab="{nome}"]').click()


def test_lc09_previa_da_foto_aparece(abrir):
    """A fixture também reprova qualquer bloqueio da CSP."""
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    p.goto(p.url + f"pane/nova?aeronave_id={_aeronave(p)}")
    previa = p.locator("#btn-pane-nova-foto img")
    p.locator("#pane-nova-sistema option:nth-child(2)").wait_for(state="attached")  # formulário pronto
    p.set_input_files("#pane-nova-foto-input", {"name": "foto.png", "mimeType": "image/png", "buffer": PNG})
    previa.wait_for()
    assert previa.evaluate("i => i.decode().then(() => i.naturalWidth)") == 1
    _foto(p, "lc09")
    p.set_input_files("#pane-nova-foto-input", [])
    p.locator("#btn-pane-nova-foto svg").wait_for()
    assert previa.count() == 0


def test_lc56_prorrogado_mostra_a_data_nova(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)

    def prorrogar(rota):
        matriz = rota.fetch().json()
        for a in matriz["aeronaves"]:
            for s in a["slots"]:
                if s["nome_posicao"] == "TESTE-ELT":
                    s["controles"][0].update(
                        status="PRORROGADO", prorrogado=True, data_vencimento="2026-05-10",
                        data_nova_vencimento="2026-06-09", numero_documento_prorrogacao="DOC-1")
        rota.fulfill(json=matriz)

    p.route("**/vencimentos/matriz*", prorrogar)
    _aba(p, _aeronave(p), "vencimentos")
    cartao = p.locator("#tab-vencimentos .mobile-task-card", has_text="TESTE-ELT")
    cartao.wait_for()
    assert "prorrogado até 09/06/2026 · original 10/05/2026 · DOC-1" in cartao.inner_text()
    _foto(p, "lc56")


def test_lc95_estocada_nao_conta_como_disponivel(abrir):
    frota = [
        {"aeronave_id": str(n), "matricula": f"590{n}", "status": s}
        for n, s in enumerate(("DISPONIVEL", "ESTOCADA", "INDISPONIVEL", "INSPEÇÃO", "OPERACIONAL"))
    ]
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    p.route("**/dashboard/frota", lambda rota: rota.fulfill(json=frota))
    p.reload()
    p.locator(".mobile-stat", has_text="Estocadas").wait_for()
    assert [t.split() for t in p.locator(".mobile-stat").all_inner_texts()] == [
        ["2", "Disponíveis"], ["1", "Em", "inspeção"], ["1", "Indisponível"], ["1", "Estocadas"]]
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    _foto(p, "lc95")
    assert p.locator(".mobile-anv-card h3").all_inner_texts()[-1] == "5901"
    p.get_by_role("button", name="Disponíveis").click()
    assert p.locator(".mobile-anv-card h3").all_inner_texts() == ["5900", "5904"]
    p.get_by_role("button", name="Estocadas").click()
    assert p.locator(".mobile-anv-card h3").all_inner_texts() == ["5901"]

    frota[1]["status"] = "DISPONIVEL"
    p.reload()
    p.locator(".mobile-anv-card").first.wait_for()
    assert p.locator(".mobile-stat").count() == 3 and p.get_by_role("button", name="Estocadas").count() == 0


def test_lc109_remove_e_instala_o_mesmo_item(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    p.on("dialog", lambda d: d.accept())
    aeronave = _aeronave(p)
    _aba(p, aeronave, "inventario")
    cartao = p.locator("#tab-inventario .mobile-task-card", has_text="TESTE-ELT")
    cartao.get_by_role("button", name="Remover").click()
    cartao.get_by_role("button", name="Instalar").click()
    p.locator("#inv-select-sn").wait_for()
    assert p.locator("#inv-select-sn option").all_inner_texts() == ["SN-ELT"]
    p.click("#btn-inv-confirmar")
    cartao.get_by_role("button", name="Remover").wait_for()
    assert "SN-ELT" in cartao.inner_text()

    # Em outra aeronave, o item instalado não é oferecido.
    _aba(p, _aeronave(p, 1), "inventario")
    p.locator("#tab-inventario .mobile-task-card", has_text="TESTE-ELT").get_by_role("button", name="Instalar").click()
    p.get_by_text("Nenhum item deste P/N está em estoque").wait_for()


def test_lc92_manuais_sem_o_cabecalho_do_computador(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    p.click("#btn-mobile-menu")
    p.click('.mobile-drawer-item[href="/manuais"]')
    volta = p.locator(".volta-celular")
    volta.wait_for()
    assert p.locator(".top-header").is_hidden()
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    _foto(p, "lc92")
    volta.click()
    p.wait_for_url("**/m/")

    grande = abrir("t.mant.bet", "/manuais")
    grande.locator(".top-header").wait_for()
    assert grande.locator(".volta-celular").is_hidden()
    # Configurações usa o mesmo manuais.css e mantém o cabeçalho.
    config = abrir("t.admin", "/configuracoes", **CELULAR)
    config.locator(".top-header").wait_for()
