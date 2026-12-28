"""Inventário, Vencimentos, cadastro do P/N e horas de voo de duas oficinas, na tela."""

import io
import os
from pathlib import Path

from openpyxl import Workbook

MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _pills(local):
    return local.locator(".oficina-pill").all_inner_texts()


def _foto(p, nome):
    """Guarda a tela se SAA29_FOTOS disser onde. Serve para a conferência visual."""
    if pasta := os.environ.get("SAA29_FOTOS"):
        p.screenshot(path=Path(pasta) / f"{nome}.png")


def _inventario(p):
    """Linhas da aeronave dos dados fictícios."""
    p.locator("#aeronave-select option:nth-child(2)").wait_for(state="attached")
    p.select_option("#aeronave-select", index=1)
    linhas = p.locator("#inventory-tbody tr", has_text="TESTE-")
    linhas.first.wait_for()
    return linhas


def test_inventario_mostra_a_oficina_e_quem_consulta_nao_altera(abrir):
    enc = abrir("t.enc", "/inventario")
    linhas = _inventario(enc)
    assert _pills(linhas) == ["ELE", "ELT"] or _pills(linhas) == ["ELT", "ELE"]
    assert linhas.locator(".real-input").count() == 2
    _foto(enc, "inventario_enc")

    consulta = _inventario(abrir("t.consulta", "/inventario"))
    so_ve = consulta.filter(has_text="TESTE-ELE")
    assert "Só consulta" in so_ve.inner_text() and so_ve.locator(".real-input, .badge-sn-siloms").count() == 0
    assert consulta.filter(has_text="TESTE-ELT").locator(".real-input").count() == 1

    bei = _inventario(abrir("t.mant.bei", "/inventario"))
    assert bei.count() == 1 and "TESTE-ELE" in bei.inner_text() and _pills(bei) == []


def test_ajuste_do_inventario_pela_oficina_dona(abrir):
    p = abrir("t.mant.bei", "/inventario")
    linha = _inventario(p)
    # O segundo ajuste devolve o item original, que os outros testes usam.
    for sn in ("SN-NOVO", "SN-ELE"):
        linha.locator(".real-input").fill(sn)
        linha.locator(".btn-sync").click()
        p.locator("#inventory-tbody tr", has_text=sn).wait_for()


def test_conferencia_com_siloms_diz_a_oficina(abrir):
    wb = Workbook()
    wb.active.append(["-", "PN", "-", "-", "POS", "SN"])
    wb.active.append([None, "TESTE-ELT-01", None, None, "T1", "OUTRO"])
    arquivo = io.BytesIO()
    wb.save(arquivo)
    p = abrir("t.enc", "/inventario")
    _inventario(p)
    p.click("#btn-conferir-siloms")
    p.set_input_files("#conf-arquivo", {"name": "siloms.xlsx", "mimeType": MIME, "buffer": arquivo.getvalue()})
    p.click("#conf-comparar")
    linha = p.locator("#conf-linhas tr", has_text="TESTE-ELT")
    linha.wait_for()
    assert _pills(linha) == ["ELT"] and "SN diferente" in linha.inner_text()
    assert "TESTE-ELE (ELE)" in p.locator("#conf-folha-linhas").text_content()


def test_vencimentos_com_etiqueta_e_consulta_sem_clique(abrir):
    enc = abrir("t.enc", "/vencimentos")
    enc.locator(".acft-card-header").first.click()
    chips = enc.locator(".acft-card").first.locator(".equip-chip", has_text="TESTE-")
    chips.first.wait_for()
    assert sorted(_pills(chips)) == ["ELE", "ELT"] and chips.locator(".clickable-control").count() == 2
    cronograma = enc.locator("#cronograma-body tr", has_text="TESTE-ELE")
    assert _pills(cronograma) == ["ELE"] and "A VENCER" in cronograma.inner_text()
    _foto(enc, "vencimentos_enc")

    consulta = abrir("t.consulta", "/vencimentos")
    consulta.locator(".acft-card-header").first.click()
    chips = consulta.locator(".acft-card").first.locator(".equip-chip", has_text="TESTE-")
    assert chips.filter(has_text="TESTE-ELE").locator(".clickable-control").count() == 0
    assert chips.filter(has_text="TESTE-ELT").locator(".clickable-control").count() == 1

    bet = abrir("t.mant.bet", "/vencimentos")
    bet.locator(".acft-card-header").first.click()
    assert "TESTE-ELE" not in bet.locator("body").inner_text() and _pills(bet.locator("body")) == []


def test_cadastro_do_pn_e_aviso_do_controle(abrir):
    p = abrir("t.admin", "/configuracoes")
    p.evaluate("openModalNovoPN()")
    p.locator("#oficinaPnInput").wait_for()
    p.fill("#pnInput", "TESTE-NOVO")
    p.fill("#nomePnInput", "BATERIA")
    p.click("#btnSalvarPN")
    assert p.locator("#modal-novo-pn").is_visible(), "Sem oficina, o formulário não segue."
    p.select_option("#oficinaPnInput", "ELE")
    p.click("#btnSalvarPN")
    p.locator("#modal-novo-pn").wait_for(state="hidden")

    p.evaluate("openModalCatalogo()")
    linha = p.locator("#lista-catalogo-body tr", has_text="TESTE-NOVO")
    linha.wait_for()
    assert _pills(linha) == ["ELE"]
    linha.locator(".btn-editar-pn").click()
    assert p.input_value("#editarOficinaPnInput") == "ELE"
    p.select_option("#editarOficinaPnInput", "ELT")
    _foto(p, "pn_editar")
    p.click("#btnSalvarEditarPN")
    p.locator("#lista-catalogo-body tr", has_text="TESTE-NOVO").locator('.oficina-pill[data-oficina="ELT"]').wait_for()
    p.evaluate("closeModalCatalogo()")

    p.evaluate("openModalEditarTipo()")
    p.locator("#editarTipoSelect option", has_text="TESTE").wait_for(state="attached")
    p.select_option("#editarTipoSelect", label="TESTE — Controle fictício")
    assert p.input_value("#editarDiasAvisoInput") == "30"
    p.fill("#editarDiasAvisoInput", "365")
    p.click("#btnSalvarEditarTipo")
    p.locator("#modal-editar-tipo-controle").wait_for(state="hidden")
    bet = abrir("t.mant.bet", "/vencimentos")
    bet.locator("#cronograma-body tr, #cronograma-vazio").first.wait_for(state="attached")
    assert bet.locator("#cnt-warn").inner_text() == "1", "200 dias agora é 'a vencer'."


def test_horas_de_voo(abrir):
    p = abrir("t.enc", "/frota")
    p.click("#btn-horas-voo")
    linhas = p.locator("#horas-linhas tr[data-matricula]")
    linhas.first.wait_for()
    linhas.first.locator(".horas-nova").fill("1234.5")
    p.click("#btn-salvar-horas")
    linhas.first.locator("strong", has_text="1.234,5").wait_for()
    assert "TEN" in linhas.first.inner_text()

    # Menor que a anterior: pergunta antes e não grava se a pessoa desistir.
    perguntas = []
    p.once("dialog", lambda d: (perguntas.append(d.message), d.dismiss()))
    linhas.first.locator(".horas-nova").fill("1200")
    p.click("#btn-salvar-horas")
    p.wait_for_timeout(200)
    assert "de 1.234,5 para 1.200" in perguntas[0] and "1.234,5" in linhas.first.inner_text()
    p.once("dialog", lambda d: d.accept())
    p.click("#btn-salvar-horas")
    linhas.first.locator("strong", has_text="1.200").wait_for()
    linhas.first.get_by_role("button", name="Histórico").click()
    historico = p.locator(".horas-historico")
    historico.wait_for()
    assert "1.200" in historico.inner_text() and "1.234,5" in historico.inner_text()
    _foto(p, "horas")

    mant = abrir("t.mant.bet", "/frota")
    mant.click("#btn-horas-voo")
    mant.locator("#horas-linhas strong").first.wait_for()
    assert mant.locator(".horas-nova:visible").count() == 0 and mant.locator("#btn-salvar-horas").is_hidden()


def test_celular_mostra_so_a_oficina_e_esconde_as_acoes_de_quem_consulta(abrir):
    p = abrir("t.consulta", "/frota")
    aeronave = p.evaluate("apiFetch('/aeronaves/').then(a => a[0].id)")
    p.goto(p.url[: p.url.index("/frota")] + f"/m/aeronave/{aeronave}?tab=inventario")
    p.get_by_text("Inventário").first.click()
    bei = p.locator("#tab-inventario .mobile-task-card", has_text="TESTE-ELE")
    bei.wait_for()
    assert _pills(bei) == ["ELE"] and bei.locator("button").count() == 0
    assert p.locator("#tab-inventario .mobile-task-card", has_text="TESTE-ELT").locator("button").all_inner_texts() == ["Trocar", "Remover"]
