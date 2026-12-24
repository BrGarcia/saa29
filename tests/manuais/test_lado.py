"""Tela lado a lado: o que cada moldura pode abrir."""

import html
import re

import fabrica_pdf as f
import pytest

from app.modules.manuais.service import endereco_interno

A = "/manuais/doc/" + f.DOC_A
B = "/manuais/doc/" + f.DOC_B


def _molduras(texto):
    return [
        html.unescape(s) for s in re.findall(r'<iframe id="lado-[ab]"[^>]* src="([^"]*)"', texto)
    ]


def test_tela_lado_a_lado_vazia_abre_o_inicio_dos_dois_lados(cliente):
    r = cliente.get("/manuais/lado")
    assert r.status_code == 200
    assert _molduras(r.text) == ["/manuais", "/manuais"]
    assert 'role="separator"' in r.text


def test_tela_lado_a_lado_com_dois_enderecos(cliente):
    a = A + "#page=3&zoom=auto"
    b = "/manuais/busca?q=sangria&colecao=AMM"
    r = cliente.get("/manuais/lado", params={"a": a, "b": b})
    assert _molduras(r.text) == [a, b]


@pytest.mark.parametrize(
    "endereco",
    [
        "javascript:alert(1)",
        "http://exemplo.invalid/doc/x.pdf",
        "//exemplo.invalid/x",
        "/\\exemplo.invalid/x",
        "doc/relativo.pdf",
        "/dashboard",
        "/manuaisX",
        "/manuais/doc/x.pdf\n",
        "/manuais/lado",
        "/manuais/lado?a=/&b=/",
        "",
    ],
)
def test_so_endereco_interno_entra_numa_moldura(endereco):
    assert endereco_interno(endereco) == "/manuais"


@pytest.mark.parametrize("endereco", ["/manuais", "/manuais?colecao=boletins", A, "/manuais/busca?q=x"])
def test_endereco_interno_passa_como_veio(endereco):
    assert endereco_interno(endereco) == endereco


def test_botao_lado_a_lado_no_visualizador_e_script_em_toda_pagina(cliente):
    doc = cliente.get(A).text
    assert 'id="abrir-lado"' in doc
    for pagina in (A, "/manuais", "/manuais/busca?q=x"):
        assert "/static/js/manuais/lado.js" in cliente.get(pagina).text, pagina
