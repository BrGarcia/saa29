"""Pills de oficina da barra superior, nome no alto da tela e ativação de oficina, com as sete contas."""

import pytest

from tests.navegador import SENHA
from tests.navegador_oficinas.test_nav_equipamentos import _foto

SELETOR = "#seletor-oficina button"
TELAS = ("/dashboard", "/panes", "/inspecoes", "/inventario", "/vencimentos", "/pedidos", "/encarregado",
         "/calendario", "/frota")


def _marcadas(pagina) -> list[str]:
    return pagina.locator(f'{SELETOR}[aria-pressed="true"]').all_inner_texts()


def _alternar(pagina, texto: str) -> None:
    with pagina.expect_navigation():
        pagina.locator(SELETOR, has_text=texto).click()
    pagina.wait_for_load_state("networkidle")


@pytest.mark.parametrize(("conta", "nome", "seletor", "proibidos"), [
    ("t.mant.bet", "Eletrônica A-29", False, ("TESTE-ELE",)),
    ("t.mant.bei", "Elétrica A-29", False, ("TESTE-ELT",)),
    ("t.consulta", "Eletrônica A-29", True, ()),
    ("t.inspetor", "Manutenção A-29", True, ()),
    ("t.enc", "Manutenção A-29", True, ()),
    ("t.enc.bei", "Elétrica A-29", False, ("TESTE-ELT",)),
    ("t.admin", "Manutenção A-29", True, ()),
])
def test_cada_conta_em_todas_as_telas(abrir, conta, nome, seletor, proibidos):
    pagina = abrir(conta)
    for tela in TELAS:
        pagina.goto(pagina.url.split("/", 3)[0] + "//" + pagina.url.split("/", 3)[2] + tela)
        pagina.wait_for_load_state("networkidle")
        assert pagina.locator("#nome-sistema").inner_text() == nome, tela
        assert pagina.locator("#seletor-oficina").is_visible() is seletor, tela
        texto = pagina.locator("main").inner_text()
        assert not [p for p in proibidos if p in texto], tela
        assert pagina.locator(".toast", has_text="Erro").count() == 0, tela


def test_seletor_estreita_as_telas_e_volta_no_login(abrir, servidor, _sessoes):
    pagina = abrir("t.enc", "/panes")
    pagina.locator("#panes-table-body tr, tbody tr").first.wait_for()
    # Sem nenhuma marcada, aparece tudo.
    assert pagina.locator(SELETOR).all_inner_texts() == ["ELT", "ELE"] and _marcadas(pagina) == []
    texto = pagina.locator("main").inner_text()
    assert "TESTE-ELT" in texto and "TESTE-ELE" in texto
    _foto(pagina, "seletor_nenhuma")
    _alternar(pagina, "ELE")
    assert _marcadas(pagina) == ["ELE"]
    assert pagina.locator("#nome-sistema").inner_text() == "Elétrica A-29"
    texto = pagina.locator("main").inner_text()
    assert "TESTE-ELE" in texto and "TESTE-CONJUNTO" in texto and "TESTE-ELT" not in texto
    _foto(pagina, "seletor_bei")

    # Vale para as outras telas até sair.
    for tela in ("/pedidos", "/encarregado", "/dashboard"):
        pagina.goto(servidor + tela)
        pagina.wait_for_load_state("networkidle")
        texto = pagina.locator("main").inner_text()
        assert "TESTE-ELE" in texto and "TESTE-ELT" not in texto, tela
    # No dashboard, etiqueta de oficina só com mais de uma à vista.
    assert pagina.locator("#inspecoes-list .chip").count() > 0
    assert pagina.locator("main .oficina-pill").count() == 0
    _alternar(pagina, "ELT")
    assert _marcadas(pagina) == ["ELT", "ELE"]
    assert pagina.locator("#nome-sistema").inner_text() == "Manutenção A-29"
    assert pagina.locator("#inspecoes-list .oficina-pill").count() > 0
    _foto(pagina, "seletor_todas")
    _alternar(pagina, "ELT")

    # Onde nada é filtrado, o seletor não aparece.
    pagina.goto(servidor + "/efetivo")
    assert pagina.locator("#seletor-oficina").count() == 0
    assert pagina.locator("#nome-sistema").inner_text() == "Manutenção A-29"

    pagina.goto(servidor + "/panes")
    _alternar(pagina, "ELE")
    assert _marcadas(pagina) == [] and "TESTE-ELT" in pagina.locator("main").inner_text()
    _alternar(pagina, "ELT")
    _sessoes.pop("t.enc")  # sair encerra a sessão que os outros testes reaproveitariam
    pagina.click("#logout-btn")
    pagina.wait_for_url("**/login*")
    assert pagina.locator("h1").inner_text() == "MANUTENÇÃO A-29"
    _foto(pagina, "login")
    pagina.fill("#username", "t.enc")
    pagina.fill("#password", SENHA)
    pagina.click("#loginBtn")
    pagina.wait_for_url("**/dashboard")
    pagina.locator(SELETOR).first.wait_for()
    assert _marcadas(pagina) == []


def test_efetivo_hoje_segue_as_pills(abrir):
    pagina = abrir("t.enc")

    def nomes() -> str:
        pagina.locator("#efetivo-lista .efetivo-situacao").first.wait_for()
        return pagina.locator("#efetivo-lista").inner_text()

    bet, bei, das_duas = "TESTE Mantenedor ELT", "TESTE Mantenedor ELE", "TESTE Inspetor das duas"
    assert all(n in nomes() for n in (bet, bei, das_duas))
    _alternar(pagina, "ELT")
    assert bet in nomes() and das_duas in nomes() and bei not in nomes()
    total = pagina.locator("#efetivo-lista li").count()
    assert pagina.locator("#efetivo-total").inner_text().endswith(f"de {total} disponíveis")
    _alternar(pagina, "ELE")
    assert all(n in nomes() for n in (bet, bei, das_duas))
    _alternar(pagina, "ELT")
    assert bei in nomes() and das_duas in nomes() and bet not in nomes()


def test_consulta_de_uma_janela_so_mostra_o_seletor_nela(abrir, servidor):
    """t.consulta vê todas as janelas da ELE; aqui, a sessão guardada fica só com Panes."""
    pagina = abrir("t.consulta", "/panes")
    pagina.wait_for_load_state("networkidle")
    visto = pagina.evaluate("""() => {
        const s = JSON.parse(localStorage.getItem("saa29_user"));
        s.consultas = [{oficina: "ELE", janela: "PANES"}];
        localStorage.setItem("saa29_user", JSON.stringify(s));
        const seletor = document.getElementById("seletor-oficina");
        return ["PANES", "PEDIDOS", ""].map((j) => { seletor.dataset.janela = j; Oficinas.montarBarra(); return !seletor.hidden; });
    }""")
    assert visto == [True, False, True]


def test_administrador_desativa_e_ativa_a_eletrica(abrir, servidor):
    admin = abrir("t.admin", "/configuracoes")
    admin.on("dialog", lambda d: d.accept())
    admin.click("#btn-oficinas")
    linha = admin.locator(".linha-oficina", has_text="Elétrica")
    linha.wait_for()
    _foto(admin, "oficinas_config")
    # Com inspeção por finalizar, é recusada, e o aviso diz qual.
    linha.locator("button").click()
    admin.locator(".toast", has_text="tem inspeção por finalizar: 5905").wait_for()
    assert linha.locator("button").inner_text() == "Desativar"
    admin.evaluate("""async () => {
        for (const i of await apiFetch("/inspecoes/"))
            if (["ABERTA", "EM_ANDAMENTO"].includes(i.status)) await apiFetch(`/inspecoes/${i.id}/cancelar`, { method: "POST" });
    }""")
    linha.locator("button").click()
    admin.locator(".toast", has_text="desativada").wait_for()
    try:
        assert admin.locator(".linha-oficina", has_text="Eletrônica").locator("button").is_disabled()
        assert admin.locator("#nome-sistema").inner_text() == "Eletrônica A-29"
        enc = abrir("t.enc", "/panes")
        enc.wait_for_load_state("networkidle")
        assert enc.locator("#seletor-oficina").is_hidden()
        assert set(enc.locator(".oficina-pill").all_inner_texts()) == {"ELT"}  # só na coluna Seção
        assert enc.locator("#nome-sistema").inner_text() == "Eletrônica A-29"
        assert "TESTE-ELE" not in enc.locator("main").inner_text()
    finally:
        linha.locator("button").click()
        admin.locator(".toast", has_text="Oficina Elétrica ativada").wait_for()
    enc.reload()
    enc.wait_for_load_state("networkidle")
    assert "TESTE-ELE" in enc.locator("main").inner_text() and enc.locator("#seletor-oficina").is_visible()
