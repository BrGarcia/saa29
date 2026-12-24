"""Telas e API da busca, filtros e sugestões."""

import re

import fabrica_pdf as f
import pytest

from app.modules.manuais import varredura


def test_api_busca(cliente):
    j = cliente.get("/manuais/api/busca", params={"q": "marcador documento b1-3"}).json()
    assert j["consulta"] == "marcador documento b1-3" and isinstance(j["ms"], int)
    assert j["total_paginas"] == 1 and j["parcial"] is False
    p = j["paginas"][0]
    assert p["pagina"] == 3 and p["manual"] == "MAN_B_0002" and p["colecao"] == "operacional"
    assert p["url"].startswith(f"/manuais/doc/{f.DOC_B}#page=3&search=")
    assert "<mark>" in p["trecho"]


def test_api_busca_q_vazio_e_400(cliente):
    assert cliente.get("/manuais/api/busca").status_code == 400
    assert cliente.get("/manuais/api/busca", params={"q": "  "}).status_code == 400


@pytest.mark.parametrize(
    "q", ['"', "(((", "a OR", "NEAR(", "x" * 5000, "*", "'; DROP TABLE documentos; --", "^-"]
)
def test_e06_nunca_500(cliente, q):
    assert cliente.get("/manuais/api/busca", params={"q": q}).status_code == 200
    assert cliente.get("/manuais/busca", params={"q": q}).status_code == 200


def test_s34_tela_de_resultados(cliente):
    r = cliente.get("/manuais/busca", params={"q": "documento b1"})
    assert r.status_code == 200
    assert 'id="res-documentos"' in r.text and 'id="res-paginas"' in r.text
    assert f'href="/manuais/doc/{f.DOC_B}#page=' in r.text and "search=documento%20b1" in r.text
    assert "Operacional</span>" in r.text  # coleção indicada quando a busca abrange várias


def test_s34_coleção_nao_repetida_quando_filtrada(cliente):
    r = cliente.get("/manuais/busca", params={"q": "documento b1", "colecao": "operacional"})
    assert 'class="colecao"' not in r.text


def test_e07_sem_resultado_com_sugestoes(cliente):
    r = cliente.get("/manuais/busca", params={"q": "zzzinexistente", "colecao": "boletins"})
    assert 'id="sem-resultado"' in r.text
    assert "Buscar em todo o acervo" in r.text and "grafia" in r.text


def test_carregar_mais(cliente):
    r = cliente.get("/manuais/busca", params={"q": "texto"})
    assert "Carregar mais ocorrências" in r.text
    mais = cliente.get("/manuais/busca", params={"q": "texto", "mais_texto": 20})
    assert mais.text.count('id="t') > r.text.count('id="t')


def test_campo_de_busca_no_inicio_e_no_manual(cliente):
    assert 'action="/manuais/busca"' in cliente.get("/manuais").text
    pagina = cliente.get(f"/manuais/manual/{f.CMM}").text
    assert 'action="/manuais/busca"' in pagina and f'name="manual" value="{f.CMM}"' in pagina


def test_nao_encontrado_oferece_a_busca_no_texto(cliente):
    r = cliente.get("/manuais/doc/MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF")
    assert r.status_code == 404 and 'href="/manuais/busca?q=75-30-00"' in r.text


def test_e21_busca_parcial_durante_a_indexacao(abrir_telas, acervo, tmp_path):
    varredura.varrer_catalogo(acervo, tmp_path)  # só o catálogo: nada lido para a busca
    c = abrir_telas(acervo, tmp_path)
    j = c.get("/manuais/api/busca", params={"q": "documento sintético b1"}).json()
    assert [d["caminho"] for d in j["documentos"]] == [f.DOC_B]  # título já busca
    assert j["paginas"] == [] and j["parcial"] is True
    assert j["indexados"] == 0 and j["total_acervo"] > 0
    assert "busca parcial: 0 de" in c.get("/manuais/busca", params={"q": "documento"}).text
    assert "ainda não lê todo o acervo" in c.get("/manuais").text


def test_faixa_some_quando_a_indexacao_termina(cliente):
    assert "ainda não lê todo o acervo" not in cliente.get("/manuais").text


def _opcoes(html, nome):
    bloco = re.search(rf'<select name="{nome}"[^>]*>(.*?)</select>', html, re.S)
    return re.findall(r'<option value="([^"]*)"', bloco.group(1)) if bloco else None


def _manuais_nos_resultados(html):
    return set(re.findall(r'href="/manuais/doc/([^/"]+)/', html))


def test_filtro_por_categoria(cliente):
    r = cliente.get("/manuais/busca", params={"q": "sintetico", "colecao": "manutencao"}).text
    assert _opcoes(r, "categoria") == ["", "1", "3"]  # as da coleção; "Outros" não tem número
    r = cliente.get("/manuais/busca", params={"q": "sintetico", "colecao": "manutencao", "categoria": "1"}).text
    assert _manuais_nos_resultados(r) == {"MAN_A_0001"}
    assert _opcoes(r, "manual") == ["", "MAN_A_0001"]  # só os manuais da categoria
    assert "selected>Manutenção da aeronave" in r
    # categoria que não é número: ignorada, sem erro
    assert cliente.get("/manuais/busca", params={"q": "sintetico", "categoria": "x"}).status_code == 200


def test_filtro_por_capitulo(cliente):
    r = cliente.get("/manuais/busca", params={"q": "sintetico", "manual": "MAN_B_0002"}).text
    assert _opcoes(r, "capitulo") == ["", "CHAPTER_05", "CHAPTER 06"]
    r = cliente.get(
        "/manuais/busca", params={"q": "sintetico", "manual": "MAN_B_0002", "capitulo": "chapter_05"}
    ).text
    docs = set(re.findall(r'href="/manuais/doc/(MAN_B_0002/[^"#]+)', r))
    assert docs and all(d.startswith("MAN_B_0002/CHAPTER_05/") for d in docs)
    assert re.search(r'<option value="CHAPTER_05" selected>', r)  # caixa corrigida
    # sem manual, não há capítulo: o filtro é ignorado
    r = cliente.get("/manuais/busca", params={"q": "sintetico", "capitulo": "CHAPTER_05"}).text
    assert _opcoes(r, "capitulo") is None and len(_manuais_nos_resultados(r)) > 1


def test_api_sugestoes(cliente):
    itens = cliente.get("/manuais/api/sugestoes", params={"q": "sintético b1"}).json()["itens"]
    assert itens and itens[0]["tipo"] == "documento"
    assert any(i["url"] == "/manuais/doc/" + f.DOC_B for i in itens)
    assert all(len(i) == 4 and i["url"].startswith("/") for i in itens)
    man = cliente.get("/manuais/api/sugestoes", params={"q": "man b"}).json()["itens"]
    assert man[0] == {
        "tipo": "manual",
        "rotulo": "MAN B",
        "sub": "Manual sintético B",
        "url": "/manuais/manual/MAN_B_0002",
    }
    # o filtro do formulário vale: só documentos daquele manual
    so_a = cliente.get("/manuais/api/sugestoes", params={"q": "sintetico", "manual": "MAN_A_0001"}).json()
    assert {i["url"].split("/")[3] for i in so_a["itens"] if i["tipo"] == "documento"} == {
        "MAN_A_0001"
    }
    assert len(cliente.get("/manuais/api/sugestoes", params={"q": "sintetico"}).json()["itens"]) <= 8
    for q in ("", "x", "a" * 81, '"', "*"):
        assert cliente.get("/manuais/api/sugestoes", params={"q": q}).status_code == 200
