"""Da pane ao procedimento do FIM e o cadastro das avulsas, com o Chrome (etapa 10.5)."""

import re

import pytest

from app.modules.manuais import falhas, varredura
from tests.manuais.test_falhas import MPP, PROC_ADC, data  # noqa: F401 (FIM sintético)


@pytest.fixture(scope="module")
def servidor(subir_saa29, data, tmp_path_factory):  # noqa: F811
    indice = tmp_path_factory.mktemp("indice-da-pane")
    varredura.varrer(data, indice)
    falhas.gravar(data, indice)
    return subir_saa29(data, indice)


@pytest.fixture(scope="module")
def do_chefe(abrir_sessao, servidor):
    return abrir_sessao(servidor, "chefe")


@pytest.fixture()
def tela(navegador, servidor, do_chefe):
    contexto = navegador.new_context(locale="pt-BR", storage_state=do_chefe)
    pag = contexto.new_page()
    pag.set_default_timeout(15000)
    erros = []
    contexto.on(
        "console", lambda m: erros.append(m.text) if "Content Security Policy" in m.text else None
    )
    pag.on("pageerror", lambda e: erros.append(str(e)))
    yield pag
    contexto.close()
    assert erros == []


@pytest.fixture()
def pane(tela, servidor):
    """Uma pane de navegação (ATA 34), aberta na tela de detalhes."""
    tela.goto(servidor + "/panes")
    id_ = tela.evaluate(
        """async () => {
            const [aeronave] = await apiFetch("/aeronaves/");
            const [ata] = await apiFetch("/panes/sistemas");
            const pane = await apiFetch("/panes/", {method: "POST", body: {
                aeronave_id: aeronave.id, sistema_ata_id: ata.id, descricao: "ADC 001 no EICAS"}});
            return pane.id;
        }"""
    )
    tela.goto(f"{servidor}/panes/{id_}/detalhes")
    return tela


def test_lc122_manuais_do_sistema_na_pane_do_celular(pane, servidor):
    id_ = pane.locator("#pane-data").get_attribute("data-pane-id")
    pane.set_viewport_size({"width": 390, "height": 800})
    pane.goto(f"{servidor}/m/pane/{id_}")
    pane.locator("#pane-fim-total:not([hidden])").wait_for()
    assert pane.locator("#pane-manuais-sistema").inner_text().startswith("34 ")
    assert not pane.locator("#pane-fim-lista").is_visible()  # abre só no toque

    pane.click("#pane-fim summary")
    linhas = pane.locator("#pane-fim-lista a.mobile-manual")
    total = linhas.count()
    pane.fill("#pane-fim-filtro", "adc 001")
    assert linhas.count() == 1 < total and "34-15-00-810-801-A" in linhas.inner_text()
    pane.fill("#pane-fim-filtro", "nada disso")
    pane.get_by_text("Nada com esse texto neste sistema.").wait_for()
    pane.fill("#pane-fim-filtro", "adc 001")
    with pane.context.expect_page() as nova:
        linhas.click()
    nova.value.wait_for_load_state()
    assert nova.value.url.split("?")[0].endswith(f"/manuais/doc/{PROC_ADC}")
    # A trilha do leitor não é espremida pelo título do documento.
    nova.value.set_viewport_size({"width": 390, "height": 800})
    assert nova.value.locator(".trilha a").first.bounding_box()["height"] < 60
    nova.value.close()

    pane.click("#pane-publicacoes summary")
    manuais = pane.locator("#pane-publicacoes-lista a.mobile-manual")
    assert manuais.count() == int(pane.locator("#pane-publicacoes-total").inner_text()) > 4
    assert pane.evaluate("document.documentElement.scrollWidth") <= 390
    with pane.context.expect_page() as nova:
        manuais.filter(has_text="FIM").click()
    nova.value.wait_for_load_state()
    assert nova.value.url.endswith("/FIM_9999/040_FISEC_CHAPTER_34")
    nova.value.close()

    # Sem sistema na pane, não há o que mostrar.
    sem = pane.evaluate("""async () => {
        const [a] = await apiFetch("/aeronaves/");
        return (await apiFetch("/panes/", {method: "POST", body: {aeronave_id: a.id, descricao: "sem sistema"}})).id;
    }""")
    pane.goto(f"{servidor}/m/pane/{sem}")
    pane.get_by_text("sem sistema", exact=True).wait_for()
    assert pane.locator("#pane-manuais").is_hidden()


def test_da_pane_ao_procedimento_e_ao_amm(pane):
    pane.locator("#fim-ata-titulo", has_text=re.compile(r"ATA 34 \(\d+\)")).wait_for()
    assert pane.locator("#fim-ata-lista .fim-linha").count() > 3

    pane.fill("#fim-mensagem-input", "adc")
    pane.press("#fim-mensagem-input", "Enter")
    pane.click("#fim-mensagem-resultados button:text-is('ADC 001')")
    linha = pane.locator("#fim-mensagem-resultados a.fim-linha")
    linha.wait_for()
    assert "34-15-00-810-801-A" in linha.inner_text() and "P_PITOT 002" in linha.inner_text()
    with pane.context.expect_page() as nova:
        linha.click()
    nova.value.wait_for_load_state()
    assert nova.value.url.split("?")[0].endswith(f"/manuais/doc/{PROC_ADC}")

    with pane.context.expect_page() as nova:
        pane.click(".fim-tudo")
    nova.value.locator(f'a[href="/manuais/doc/{MPP}"]').first.wait_for()


def test_mensagem_desconhecida(pane):
    pane.fill("#fim-mensagem-input", "nada disso")
    pane.click("#fim-mensagem-btn")
    pane.get_by_text("O FIM não traz procedimento para esta mensagem.").wait_for()


def test_cadastra_edita_e_substitui_uma_avulsa(tela, servidor):
    tela.goto(servidor + "/publicacoes/avulsas")

    def cadastrar(numero, aeronave=None):
        tela.click("#av-novo-btn")
        tela.locator("#modal-avulsa").wait_for()
        tela.select_option("#av-tipo", "BS")
        for campo, valor in {
            "numero": numero, "ano": "2026", "emissor": "Embraer", "titulo": f"Boletim {numero}",
            "data-emissao": "2026-01-10", "data-recebimento": "2026-01-15",
            "ementa": "Inspeção da válvula de sangria do compressor.",
        }.items():
            tela.fill(f"#av-{campo}", valor)
        if aeronave:
            tela.get_by_label(aeronave, exact=True).check()
        tela.click("#btn-salvar-avulsa")
        tela.locator("#modal-avulsa").wait_for(state="hidden")

    cadastrar("0021", aeronave="5901")
    cadastrar("0022")
    detalhe = tela.locator("#modal-avulsa-detalhe")
    tela.get_by_text("Boletim 0021").first.click()
    detalhe.get_by_text("5901").wait_for()

    tela.click("#btn-editar-avulsa")
    tela.locator("#modal-avulsa").wait_for()
    assert tela.get_by_label("5901", exact=True).is_checked()
    assert tela.locator("#av-sucessora").is_hidden()
    tela.get_by_label("5901", exact=True).uncheck()
    tela.select_option("#av-status", "SUBSTITUIDO")
    opcoes = tela.locator("#av-sucessora option").all_inner_texts()
    assert len(opcoes) == 2 and "0022" in opcoes[1]  # ela mesma não aparece
    tela.locator("#av-sucessora").select_option(index=1)
    tela.click("#btn-salvar-avulsa")
    detalhe.get_by_text("Substituída por BS 0022/2026").wait_for()
    assert "Frota inteira" in detalhe.inner_text()
