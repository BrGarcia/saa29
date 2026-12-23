"""Leitura do PDF, destinos de links e página de documento não encontrado."""

import re

import fabrica_pdf as f


def test_doc_abre_a_pagina_do_visualizador(cliente):
    r = cliente.get("/manuais/doc/" + f.DOC_A)
    assert r.status_code == 200
    assert f'data-caminho="{f.DOC_A}"' in r.text and "integracao.js" in r.text


def test_rn15_caixa_diferente_redireciona_para_a_forma_canonica(cliente):
    r = cliente.get("/manuais/doc/man_b_0002/chapter_05/doc_b1.pdf")
    assert r.status_code == 301
    assert r.headers["location"] == "/manuais/doc/" + f.DOC_B


def test_rn15_espaco_vai_codificado(cliente):
    r = cliente.get("/manuais/doc/man_b_0002/chapter%2006/doc%20com%20espaco.pdf")
    assert r.status_code == 301
    assert r.headers["location"] == "/manuais/doc/MAN_B_0002/CHAPTER%2006/DOC%20COM%20ESPACO.PDF"
    assert cliente.get(r.headers["location"]).status_code == 200


def test_f33_documento_nao_encontrado_com_busca_sugerida(cliente):
    r = cliente.get("/manuais/doc/MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF")
    assert r.status_code == 404
    assert "Documento não encontrado" in r.text
    assert '<strong id="sugestao">75-30-00</strong>' in r.text


def test_nada_fora_de_data_e_servido(cliente, acervo):
    (acervo.parent / "segredo.pdf").write_bytes(b"%PDF-1.4 fora de data")
    for caminho in (
        "/manuais/arquivo/%2e%2e/segredo.pdf",
        "/manuais/arquivo/MAN_A_0001/%2e%2e/%2e%2e/segredo.pdf",
        "/manuais/doc/%2e%2e/segredo.pdf",
    ):
        assert cliente.get(caminho).status_code == 404, caminho
    # só PDF é documento (RN-01): o arquivo auxiliar não é servido
    assert cliente.get("/manuais/arquivo/MAN_A_0001/CHAPTER_01/DOC_A1.xml").status_code == 404


def test_data_entrega_o_arquivo_inteiro(cliente, acervo):
    r = cliente.get("/manuais/arquivo/" + f.DOC_A)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers.get("accept-ranges") == "bytes"
    assert r.content == (acervo / f.DOC_A).read_bytes()


def test_t04_data_atende_requisicao_parcial(cliente, acervo):
    original = (acervo / f.DOC_B).read_bytes()
    r = cliente.get("/manuais/arquivo/" + f.DOC_B, headers={"Range": "bytes=100-299"})
    assert r.status_code == 206
    assert r.headers["content-range"] == f"bytes 100-299/{len(original)}"
    assert r.content == original[100:300]
    fim = cliente.get("/manuais/arquivo/" + f.DOC_B, headers={"Range": "bytes=-64"})
    assert fim.status_code == 206 and fim.content == original[-64:]


def test_api_destino_resolve_na_hora(cliente):
    r = cliente.get("/manuais/api/destino", params={"doc": f.DOC_B, "nome": "REF-0002"})
    assert r.status_code == 200
    assert r.json() == {
        "doc": f.DOC_B,
        "pagina": 4,
        "resolucao": "prefixo",
        "nome_real": "REF-0002-B",
        "x": None,
        "y": 700.0,
    }
    r = cliente.get("/manuais/api/destino", params={"doc": f.DOC_B, "nome": "SECˇALFA"})
    assert (r.json()["pagina"], r.json()["resolucao"]) == (3, "normalizado")
    r = cliente.get("/manuais/api/destino", params={"doc": f.DOC_B, "pagina": 2})
    assert (r.json()["pagina"], r.json()["resolucao"]) == (3, "pagina")
    r = cliente.get("/manuais/api/destino", params={"doc": f.DOC_B, "nome": "NAO-HA"})
    assert (r.json()["pagina"], r.json()["resolucao"]) == (1, "primeira_pagina")


def test_api_destino_erros_nunca_sao_500(cliente):
    assert (
        cliente.get("/manuais/api/destino", params={"doc": "NAO/EXISTE.PDF", "nome": "X"}).status_code
        == 404
    )
    assert (
        cliente.get("/manuais/api/destino", params={"doc": f.DOC_CORROMPIDO, "nome": "X"}).status_code
        == 422
    )
    assert cliente.get("/manuais/api/destino").status_code == 422


def test_rn16_nenhuma_pagina_carrega_recurso_de_fora(cliente):
    for caminho in (
        "/manuais",
        "/manuais/manual/MAN_A_0001",
        "/manuais/manual/MAN_A_0001/CHAPTER_01",
        "/manuais/doc/" + f.DOC_A,
        "/static/js/manuais/integracao.js",
        "/static/css/manuais.css",
    ):
        texto = cliente.get(caminho).text
        assert not re.search(r'(?:src|href|url\()=?["\']?(?:https?:)?//', texto), caminho


def test_o_servidor_nao_escreve_em_data(cliente, acervo):
    def fotografia():
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(acervo.rglob("*"))}

    antes = fotografia()
    cliente.get("/manuais")
    cliente.get("/manuais/doc/" + f.DOC_A)
    cliente.get("/manuais/arquivo/" + f.DOC_B)
    cliente.get("/manuais/api/destino", params={"doc": f.DOC_B, "nome": "REF-0001"})
    assert fotografia() == antes


def test_s35_nao_encontrado_mostra_de_onde_veio_o_link(cliente):
    r = cliente.get(
        "/manuais/doc/MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF",
        headers={"referer": "http://testserver/manuais/doc/MAN_A_0001/CHAPTER_01/DOC_A1.PDF#page=1"},
    )
    assert r.status_code == 404
    assert (
        '<p id="origem">O link está em <a href="/manuais/doc/MAN_A_0001/CHAPTER_01/DOC_A1.PDF#page=1">'
        "Documento sintético A1</a>.</p>"
    ) in r.text
    assert "Nenhum documento do acervo tem esse código" in r.text
    # referer de outro endereço não é mostrado
    r = cliente.get(
        "/manuais/doc/MAN_B_0002/CHAPTER_05/NAO_EXISTE.PDF", headers={"referer": "http://outro/manuais/doc/X.PDF"}
    )
    assert 'id="origem"' not in r.text


def test_f33_busca_sugerida_pelo_codigo_no_mesmo_manual(cliente):
    r = cliente.get(f"/manuais/doc/{f.SEM_TIPO}/PASTA/WM1647_76-12-51-01.PDF")
    assert r.status_code == 404
    assert '<strong id="sugestao">76-12-51</strong>' in r.text
    assert "Documentos com o código 76-12-51 em SEM TIPO" in r.text
    assert f'href="/manuais/doc/{f.SEM_TIPO}/PASTA/SEM_AUXILIAR_76-12-51.PDF"' in r.text
    # o manual do link não tem o código: vale o de outro manual, sem dizer "em"
    r = cliente.get("/manuais/doc/MAN_A_0001/X/OUTRO_76-12-51.PDF")
    assert "Documentos com o código 76-12-51</h2>" in r.text
