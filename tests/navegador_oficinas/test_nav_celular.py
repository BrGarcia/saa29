"""Celular, etapa 13: LC-09, LC-56, LC-92, LC-95, LC-109, LC-119 a LC-121, LC-123 e LC-124. O LC-122 está em tests/manuais/navegador."""

import base64
import io
import os
from pathlib import Path

import pytest
from PIL import Image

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
    previa = p.locator("#pane-nova-previa img")
    p.locator("#pane-nova-sistema option:nth-child(2)").wait_for(state="attached")  # formulário pronto
    p.set_input_files("#foto-camera", {"name": "foto.png", "mimeType": "image/png", "buffer": PNG})
    previa.wait_for()
    assert previa.evaluate("i => i.decode().then(() => i.naturalWidth)") == 1
    _foto(p, "lc09")
    p.click("#btn-pane-nova-retirar-foto")
    p.locator("#pane-nova-previa").wait_for(state="hidden")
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


def _cartao(p, aeronave):
    _aba(p, aeronave, "inventario")
    return p.locator("#tab-inventario .mobile-task-card", has_text="TESTE-ELT")


def _digitar(p, sn):
    p.locator("#inv-sn").fill(sn)
    p.click("#btn-inv-confirmar")


def test_lc109_remove_e_instala_o_mesmo_item(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    p.on("dialog", lambda d: d.accept())
    cartao = _cartao(p, _aeronave(p))
    cartao.get_by_role("button", name="Remover").click()
    cartao.get_by_role("button", name="Instalar").click()
    p.locator("#inv-livres button", has_text="SN-ELT").click()
    p.click("#btn-inv-confirmar")
    cartao.get_by_role("button", name="Remover").wait_for()
    assert "SN-ELT" in cartao.inner_text()


def test_lc121_troca_pelo_sn_da_plaqueta(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    primeira, segunda = _aeronave(p), _aeronave(p, 1)
    cartao = _cartao(p, primeira)
    cartao.get_by_role("button", name="Trocar").click()
    botao, aviso = p.locator("#btn-inv-confirmar"), p.locator("#inv-aviso")
    assert "Sai: S/N SN-ELT" in p.locator("#inv-sheet").inner_text()

    _digitar(p, " sn-elt ")
    assert "já consta nesta posição" in aviso.inner_text()

    # S/N novo: avisa antes de cadastrar, e mudar o texto desfaz a pergunta.
    _digitar(p, "elt-novo")
    assert "ELT-NOVO ainda não está cadastrado" in aviso.inner_text() and botao.is_disabled()
    _foto(p, "lc121-novo")
    p.locator("#inv-sn").fill("elt-novo2")
    assert aviso.is_hidden() and botao.inner_text() == "Trocar"

    # Sem sinal, nada é gravado e o S/N continua no campo.
    _digitar(p, "elt-novo")
    p.context.set_offline(True)
    botao.click()
    p.get_by_text("Sem conexão: não foi salvo").wait_for()
    assert p.locator("#inv-sn").input_value() == "elt-novo"
    p.context.set_offline(False)
    botao.click()
    cartao.filter(has_text="ELT-NOVO").wait_for()
    assert p.locator("#inv-sheet").count() == 0

    # O que saiu fica fora de aeronave e é oferecido em outra.
    outro = _cartao(p, segunda)
    outro.get_by_role("button", name="Instalar").click()
    p.locator("#inv-livres button", has_text="SN-ELT").wait_for()
    # O que está em outra aeronave só sai de lá com confirmação.
    _digitar(p, "elt-novo")
    p.get_by_role("button", name="Tirar de lá e instalar aqui").wait_for()
    assert "está instalado na aeronave" in aviso.inner_text()
    _foto(p, "lc121-transferencia")
    botao.click()
    outro.filter(has_text="ELT-NOVO").wait_for()

    # Devolve os registros que os outros testes usam.
    p.on("dialog", lambda d: d.accept())
    outro.get_by_role("button", name="Remover").click()
    outro.get_by_role("button", name="Instalar").wait_for()
    cartao = _cartao(p, primeira)
    cartao.get_by_role("button", name="Instalar").click()
    p.locator("#inv-livres button", has_text="SN-ELT").click()
    botao.click()
    cartao.filter(has_text="SN-ELT").wait_for()


def test_lc121_avisa_do_controle_e_quem_so_consulta_nao_troca(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    modelo = p.evaluate("""apiFetch('/equipamentos/').then(l => l.find(m => m.part_number === 'TESTE-ELT-01').id)""")
    p.route("**/vencimentos/regras", lambda r: r.fulfill(json=[
        {"modelo_id": modelo, "tipo_nome": "CRI"}, {"modelo_id": "outro", "tipo_nome": "TBO"}]))
    _cartao(p, _aeronave(p)).get_by_role("button", name="Trocar").click()
    _digitar(p, "outro-novo")
    assert "controle de vencimento (CRI)" in p.locator("#inv-aviso").inner_text()

    so_ve = abrir("t.consulta", "/m/", **CELULAR)
    _aba(so_ve, _aeronave(so_ve), "inventario")
    da_outra = so_ve.locator("#tab-inventario .mobile-task-card", has_text="TESTE-ELE")
    da_outra.wait_for()
    assert da_outra.get_by_role("button").count() == 0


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


def test_lc123_solucao_logo_abaixo_da_descricao(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    pane = p.evaluate("""async () => {
        const [a] = await apiFetch('/aeronaves/');
        return (await apiFetch('/panes/', {method: 'POST', body: {aeronave_id: a.id, descricao: 'ordem das caixas'}})).id;
    }""")
    p.goto(p.url[: p.url.index("/m/")] + f"/m/pane/{pane}")
    p.locator("#btn-pane-concluir").wait_for()

    def topo(seletor):
        return p.locator(seletor).bounding_box()["y"]

    ordem = ["#pane-detalhe-descricao", "#pane-concluir-observacao", "#foto-origem",
             "#btn-pane-assumir", "#pane-comentarios-input", "#btn-pane-concluir"]
    assert [topo(s) for s in ordem] == sorted(topo(s) for s in ordem)

    # O texto lá de cima não se perde ao assumir e vai junto com o botão do fim da tela.
    p.fill("#pane-concluir-observacao", "conector reapertado")
    p.click("#btn-pane-assumir")
    p.locator("#btn-pane-assumir").wait_for(state="hidden")
    _foto(p, "lc123")
    p.click("#btn-pane-concluir")
    p.get_by_text("Solução aplicada: conector reapertado").wait_for()
    assert p.locator("#pane-area-solucao").is_hidden() and p.locator("#btn-pane-concluir").is_hidden()
    assert topo("#pane-detalhe-descricao") < topo("#pane-observacao-conclusao") < topo("#pane-comentarios-input")
    _foto(p, "lc123-concluida")


def _jpeg(largura, altura):
    saida = io.BytesIO()
    Image.effect_noise((largura, altura), 40).convert("RGB").save(saida, "JPEG", quality=60)
    return saida.getvalue()


def _arquivo(dados, nome="foto.jpg"):
    return {"name": nome, "mimeType": "image/jpeg", "buffer": dados}


def _nova_pane(p, descricao):
    return p.evaluate("""async (descricao) => {
        const [a] = await apiFetch('/aeronaves/');
        return (await apiFetch('/panes/', {method: 'POST', body: {aeronave_id: a.id, descricao}})).id;
    }""", descricao)


def test_lc119_foto_grande_e_aceita_e_acima_do_limite_avisa(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    site = p.url[: p.url.index("/m/")]
    pane = _nova_pane(p, "foto grande")
    grande = _jpeg(4000, 3000)
    assert 2 * 1024 * 1024 < len(grande) < 5 * 1024 * 1024
    demais = grande.ljust(int(7.15 * 1024 * 1024), b"\0")
    envios = []
    p.on("request", lambda r: envios.append(r.url) if r.method == "POST" and r.url.endswith("/anexos") else None)

    p.goto(f"{site}/m/pane/{pane}")
    p.locator("#btn-pane-concluir").wait_for()
    p.set_input_files("#foto-camera", _arquivo(demais))
    p.get_by_text("A foto tem 7,2 MB e o limite é 5 MB. Não foi anexada.").wait_for()
    _foto(p, "lc119-aviso")
    assert envios == []

    # Comentário ainda não salvo continua lá depois da foto, que aparece quando fica pronta.
    p.fill("#pane-comentarios-input", "ainda não salvei")
    p.set_input_files("#foto-camera", _arquivo(grande))
    p.get_by_text("Processando", exact=True).wait_for()
    _foto(p, "lc119-processando")
    p.locator("#pane-detalhe-galeria img").wait_for()
    p.wait_for_function("document.querySelector('#pane-detalhe-galeria img').naturalWidth > 0")
    assert len(envios) == 1 and p.locator("#pane-comentarios-input").input_value() == "ainda não salvei"
    tipo, tamanho = p.evaluate("""async () => {
        const r = await fetch(document.querySelector('#pane-detalhe-galeria img').src);
        return [r.headers.get('content-type'), (await r.blob()).size];
    }""")
    assert tipo == "image/webp" and tamanho < len(grande) / 2

    # Na abertura da pane, a foto grande demais nem chega a ser escolhida.
    p.goto(f"{site}/m/pane/nova?aeronave_id={_aeronave(p)}")
    p.locator("#pane-nova-sistema option:nth-child(2)").wait_for(state="attached")
    p.set_input_files("#foto-galeria", _arquivo(demais))
    p.get_by_text("o limite é 5 MB").wait_for()
    assert p.locator("#pane-nova-previa").is_hidden()


def test_lc119_computador_avisa_e_mostra_o_processamento(abrir):
    p = abrir("t.mant.bet", "/panes")
    pane = _nova_pane(p, "foto no computador")
    p.goto(p.url[: p.url.index("/panes")] + f"/panes/{pane}/detalhes")
    p.locator("#arquivoInput").wait_for()
    p.set_input_files("#arquivoInput", _arquivo(b"\xff\xd8\xff".ljust(6 * 1024 * 1024, b"\0")))
    p.get_by_text("A foto tem 6 MB e o limite é 5 MB").wait_for()
    p.set_input_files("#arquivoInput", _arquivo(_jpeg(4000, 3000)))
    p.click("#btnUpload")
    botao = p.locator("#lista-anexos .btn-abrir-anexo")
    p.get_by_text("PROCESSANDO", exact=True).wait_for()
    assert botao.is_disabled()
    p.get_by_text("VISUALIZAR", exact=True).wait_for()
    assert botao.is_enabled()


def _escolher(p, botao, largura=300):
    """Toca no botão e escolhe uma foto na janela que o aparelho abre. A largura diz qual foi."""
    with p.expect_file_chooser() as janela:
        p.get_by_role("button", name=botao).click()
    janela.value.set_files(_arquivo(_jpeg(largura, 200)))
    return janela.value.element


def test_lc124_tirar_foto_ou_anexar_da_galeria(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    site = p.url[: p.url.index("/m/")]

    def galeria(total):
        """Larguras das fotos da pane, depois que as `total` ficam prontas."""
        return p.wait_for_function("""(total) => {
            const larguras = [...document.querySelectorAll('#pane-detalhe-galeria img')].map((i) => i.naturalWidth);
            return larguras.filter(Boolean).length === total && larguras;
        }""", arg=total).json_value()

    # Nova pane: vale a última escolha, venha de onde vier.
    p.goto(f"{site}/m/pane/nova?aeronave_id={_aeronave(p)}")
    p.locator("#pane-nova-sistema option:nth-child(2)").wait_for(state="attached")
    assert _escolher(p, "Tirar foto", 300).get_attribute("capture") == "environment"
    assert _escolher(p, "Anexar imagem", 240).get_attribute("capture") is None
    p.locator("#pane-nova-previa img").wait_for()
    _foto(p, "lc124-nova")
    p.fill("#pane-nova-descricao", "foto da galeria")
    p.click("#btn-pane-nova-submit")
    p.wait_for_url("**/m/pane/*-*")
    assert galeria(1) == [240]

    # Detalhe: a mesma imagem pode ser escolhida duas vezes seguidas.
    for total in (2, 3):
        _escolher(p, "Anexar imagem", 260)
        assert sorted(galeria(total)) == [240, 260, 260][:total]
    _foto(p, "lc124-detalhe")

    # Tela estreita: os botões cabem.
    p.set_viewport_size({"width": 320, "height": 640})
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_lc124_foto_escolhida_antes_de_a_tela_terminar_de_carregar(abrir):
    p = abrir("t.mant.bet", "/m/", **CELULAR)
    liberar = []
    p.route("**/panes/sistemas", lambda rota: liberar.append(rota))
    p.goto(p.url[: p.url.index("/m/")] + f"/m/pane/nova?aeronave_id={_aeronave(p)}")
    p.locator("#pane-nova-aeronave-label", has_text="5902").wait_for()
    _escolher(p, "Anexar imagem")
    p.locator("#pane-nova-previa img").wait_for()
    liberar[0].continue_()


CONTRASTE = """(seletor) => {
    const rgb = (t) => t.match(/[\\d.]+/g).map(Number);
    const luz = (c) => c.slice(0, 3).map((v) => v / 255)
        .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
        .reduce((soma, v, i) => soma + v * [0.2126, 0.7152, 0.0722][i], 0);
    const fundo = luz(rgb(getComputedStyle(document.body).backgroundColor));
    return [...document.querySelectorAll(seletor)].filter((e) => e.checkVisibility())
        .map((e) => [e.textContent.trim(), (luz(rgb(getComputedStyle(e).color)) + 0.05) / (fundo + 0.05)]);
}"""


@pytest.mark.parametrize("preferencia", ["light", "dark"])
def test_lc120_titulos_e_etiquetas_legiveis(abrir, preferencia):
    """A preferência do computador não apaga os textos do celular, e continua guardada."""
    p = abrir("t.mant.bet", "/panes", **CELULAR)
    p.evaluate("(t) => localStorage.setItem('saa29_theme', t)", preferencia)
    site = p.url[: p.url.index("/panes")]
    aeronave = _aeronave(p)
    pane = _nova_pane(p, "contraste")
    vistos = {}
    for tela, pronto in {
        "/m/": ".mobile-section-title", f"/m/pane/nova?aeronave_id={aeronave}": ".mobile-section-title",
        f"/m/aeronave/{aeronave}": "#tab-panes .oficina-pill", f"/m/pane/{pane}": "#btn-pane-concluir",
    }.items():
        p.goto(site + tela)
        p.locator(pronto).first.wait_for()
        vistos.update(p.evaluate(CONTRASTE, "h1, h2, h3, .oficina-pill"))
    assert {"Aeronaves na Linha de Voo", "Nova Pane", "ELT", "ELE"} <= set(vistos)
    assert {texto: razao for texto, razao in vistos.items() if razao < 4.5} == {}
    p.goto(f"{site}/panes")
    assert p.evaluate("document.documentElement.dataset.theme") == preferencia
