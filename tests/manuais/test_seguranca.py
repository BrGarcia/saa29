"""Login em todas as rotas, molduras, CSRF e conformidade das telas com a CSP."""

import re
from pathlib import Path

import fabrica_pdf as f
import pytest
from fastapi.testclient import TestClient

from app.bootstrap.main import app
from app.modules.manuais.router import router
from app.shared.middleware.csrf import TESTING_CSRF_BYPASS_SECRET

VISUALIZADOR = "/static/vendor/pdfjs/web/viewer.html"


def _exemplo(rota: str) -> str:
    return "/manuais" + rota.replace("{caminho:path}", f.DOC_A).replace("{pasta}", "MAN_A_0001")


def test_toda_rota_exige_login():
    c = TestClient(app, follow_redirects=False)
    rotas = [(r.path, m) for r in router.routes for m in r.methods]
    assert len(rotas) >= 14
    for rota, metodo in rotas:
        if metodo == "GET":
            assert c.get(_exemplo(rota)).status_code == 401, rota
        else:
            r = c.request(metodo, _exemplo(rota), headers={"X-Skip-CSRF": TESTING_CSRF_BYPASS_SECRET})
            assert r.status_code == 401, rota


def test_sem_login_a_tela_vai_para_o_login_e_a_api_responde_erro():
    c = TestClient(app, follow_redirects=False, headers={"accept": "text/html"})
    r = c.get("/manuais/doc/" + f.DOC_A)
    assert r.headers["location"] == "/login?voltar=/manuais/doc/" + f.DOC_A
    # o PDF e a API não redirecionam: quem pede é o visualizador, que renova a sessão e repete
    for endereco in ("/manuais/arquivo/" + f.DOC_A, "/manuais/api/links?doc=" + f.DOC_A):
        assert c.get(endereco).status_code == 401


@pytest.mark.parametrize(
    "endereco, esperado",
    [
        ("/manuais", "SAMEORIGIN"),
        ("/manuais/lado", "SAMEORIGIN"),
        ("/manuais/doc/" + f.DOC_A, "SAMEORIGIN"),
        (VISUALIZADOR, "SAMEORIGIN"),
        ("/login?voltar=/manuais/doc/X.PDF", "SAMEORIGIN"),
        ("/login", "DENY"),
        ("/login?voltar=/dashboard", "DENY"),
        ("/login?voltar=/manuaisX", "DENY"),
        ("/dashboard", "DENY"),
        ("/static/css/index.css", "DENY"),
    ],
)
def test_moldura_so_nas_telas_de_manuais(cliente, endereco, esperado):
    r = cliente.get(endereco)
    assert r.headers["x-frame-options"] == esperado
    csp = r.headers["content-security-policy"]
    assert "blob:" not in csp and "unsafe-eval" not in csp and "script-src 'self';" in csp


def test_titulos_dos_links_exigem_csrf(cliente):
    pedido = {"documentos": [f.DOC_B.lower(), "NAO/HA.PDF", "../fora.pdf"]}
    r = cliente.post("/manuais/api/itens", json=pedido, headers={"X-Skip-CSRF": "nao"})
    assert r.status_code == 403
    d = cliente.post("/manuais/api/itens", json=pedido).json()["documentos"]
    assert d["NAO/HA.PDF"] == {"existe": False} == d["../fora.pdf"]
    b = d[f.DOC_B.lower()]
    assert b["url"] == "/manuais/doc/" + f.DOC_B and b["titulo"] == "Documento sintético B1"
    assert b["manual"] == "MAN B" and b["revisao"] == "TSN 7 · 15/03/2019"


def test_telas_sem_script_inline(cliente):
    for endereco in ("/manuais", "/manuais/busca?q=x", "/manuais/lado", "/manuais/revisoes",
                     "/manuais/doc/" + f.DOC_A, "/manuais/doc/NAO_HA.PDF"):
        texto = cliente.get(endereco).text
        assert all("src=" in s for s in re.findall(r"<script[^>]*>", texto)), endereco
        assert not re.search(r"<[^>]+\son\w+=", texto) and "javascript:" not in texto, endereco


def test_pdfjs_completo_no_repositorio():
    """`build/` e `*.pdf` são ignorados pelo Git: o visualizador não pode ficar pela metade."""
    raiz = Path("app/web/static/vendor/pdfjs")
    for nome in ("build/pdf.mjs", "build/pdf.worker.mjs", "web/viewer.html", "web/viewer.mjs",
                 "web/locale/pt-BR/viewer.ftl", "web/cmaps", "web/standard_fonts", "LICENSE"):
        assert (raiz / nome).exists(), nome
