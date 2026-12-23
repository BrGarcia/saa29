"""Referências cruzadas: quem um documento cita e quem o cita."""

import fabrica_pdf as f

from app.modules.manuais import varredura

AUSENTE = "MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF"
# links de DOC_A1 (página 1) que chegam em DOC_B1 — ver fabrica_pdf.criar_acervo
PARA_B1 = 10


def _links(c, doc, **params):
    r = c.get("/manuais/api/links", params={"doc": doc, **params})
    assert r.status_code == 200, r.text
    return r.json()


def test_f35_citado_por(cliente):
    j = _links(cliente, f.DOC_B)
    assert j["completo"] is True and j["saida_do"] == "indice"
    assert [(e["origem"], e["vezes"], e["paginas"]) for e in j["entrada"]] == [
        (f.DOC_A, PARA_B1, [1])
    ]
    e = j["entrada"][0]
    assert e["origem_titulo"] == "Documento sintético A1" and e["sigla"] == "MAN A"


def test_f35_este_documento_cita(cliente):
    j = _links(cliente, f.DOC_A)
    por_alvo = {s["alvo"]: s for s in j["saida"]}
    assert set(por_alvo) == {f.DOC_B, f.DOC_B2, f.DOC_ESPACO, AUSENTE}
    b1 = por_alvo[f.DOC_B]
    assert b1["existe"] and b1["vezes"] == PARA_B1 and b1["paginas"] == [1]
    assert b1["alvo_titulo"] == "Documento sintético B1" and b1["alvo_pagina"] >= 1
    assert por_alvo[f.DOC_B2]["vezes"] == 1  # o Launch
    assert por_alvo[AUSENTE]["existe"] is False
    assert j["saida"][-1]["alvo"] == AUSENTE  # fora do acervo vem por último


def test_f35_caixa_trocada_conta_no_documento_certo(cliente):
    # o link com caixa trocada ("man_b_0002/.../doc_b1.pdf") é agrupado no DOC_B1 real
    j = _links(cliente, f.DOC_A)
    assert sum(1 for s in j["saida"] if s["alvo"].lower() == f.DOC_B.lower()) == 1


def test_api_links_por_pagina(cliente):
    j = _links(cliente, f.DOC_A, pagina=1)
    assert len(j["saida"]) == 13  # os 15 links da página, menos o interno e o da web
    assert all(len(s["area"]) == 4 for s in j["saida"])
    exato = next(s for s in j["saida"] if s["resolucao"] == "exato")
    assert exato["alvo"] == f.DOC_B and exato["alvo_pagina"] == 2
    # entrada filtrada pela página de chegada: os links de B1 chegam na página 3 de A1
    assert _links(cliente, f.DOC_A, pagina=3)["entrada"][0]["origem"] == f.DOC_B
    assert _links(cliente, f.DOC_A, pagina=2)["entrada"] == []


def test_api_links_caixa_diferente_e_inexistente(cliente):
    assert _links(cliente, f.DOC_B.lower())["doc"] == f.DOC_B
    assert cliente.get("/manuais/api/links", params={"doc": "NAO/EXISTE.PDF"}).status_code == 404
    assert cliente.get("/manuais/api/links", params={"doc": "../fora.pdf"}).status_code == 404
    assert cliente.get("/manuais/api/links").status_code == 422


def test_api_links_pdf_corrompido(cliente):
    j = _links(cliente, f.DOC_CORROMPIDO)
    assert j["saida"] == [] and j["entrada"] == []


def test_e22_saida_lida_do_pdf_antes_da_etapa_2(abrir_telas, acervo, tmp_path):
    varredura.varrer_catalogo(acervo, tmp_path / "index")
    c = abrir_telas(acervo, tmp_path / "index")
    j = _links(c, f.DOC_A)
    assert j["saida_do"] == "pdf" and j["completo"] is False and j["entrada"] == []
    por_alvo = {s["alvo"]: s for s in j["saida"]}
    assert set(por_alvo) == {f.DOC_B, f.DOC_B2, f.DOC_ESPACO, AUSENTE}
    assert por_alvo[f.DOC_B]["vezes"] == PARA_B1 and por_alvo[f.DOC_B]["sigla"] == "MAN B"
    assert por_alvo[AUSENTE]["existe"] is False
    pag = _links(c, f.DOC_A, pagina=1)["saida"]
    assert len(pag) == 13 and {s["resolucao"] for s in pag} == {"pendente", "ausente"}


def test_botao_referencias_no_visualizador(cliente):
    r = cliente.get("/manuais/doc/" + f.DOC_A)
    assert 'id="abrir-referencias"' in r.text and 'id="referencias"' in r.text
    assert "/static/js/manuais/referencias.js" in r.text
