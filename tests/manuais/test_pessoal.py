"""Favoritos, recentes, histórico e anotações: cada militar só vê e altera o que é seu."""

import json
import re
import sqlite3
from datetime import timedelta

import fabrica_pdf as f
import pytest

from app.modules.manuais import pessoal
from app.shared.core.tempo import agora_utc

API = "/manuais/api/"
FP = "a" * 32
UID = [f"{n:032x}" for n in range(10)]


def traco(pagina=0, cor=0):
    return {"annotationType": 15, "pageIndex": pagina, "color": [cor, 0, 0], "paths": {"lines": []}}


def favoritar(c, tipo, caminho):
    r = c.put(API + "favoritos", json={"tipo": tipo, "caminho": caminho})
    assert r.status_code == 200, r.text


def abrir_doc(c, doc, posicao=None):
    assert c.put(API + "leituras", json={"doc": doc}).status_code == 204
    if posicao is not None:
        assert c.put(API + "leituras", json={"doc": doc, "posicao": posicao}).status_code == 204


def anotar(c, doc=f.DOC_B, novas=None, mudadas=None, apagadas=(), fingerprint=FP):
    return c.put(
        API + "anotacoes",
        json={
            "doc": doc, "fingerprint": fingerprint, "novas": novas or {},
            "mudadas": mudadas or {}, "apagadas": list(apagadas),
        },
    )


def anotacoes(c, doc=f.DOC_B):
    r = c.get(API + "anotacoes", params={"doc": doc}).json()
    return {a["uid"]: a["dados"] for a in r["anotacoes"]}


def enviar(c, o_que, conteudo: bytes):
    return c.post(API + o_que + "/importar", files={"arquivo": ("arquivo", conteudo)})


def itens(html):
    """Texto de cada linha das listas pessoais, sem o botão ×."""
    linhas = re.findall(r'<li class="com-acao".*?>(.*?)<button', html, re.S)
    return [" ".join(re.sub(r"<[^>]+>", " ", x).split()) for x in linhas]


def aceso(html):
    return re.search(r'class="estrela".*?aria-pressed="(\w+)"', html, re.S).group(1) == "true"


# ----------------------------------------------------------------------------- favoritos


@pytest.mark.parametrize(
    "tipo, caminho, tela",
    [
        ("manual", "MAN_B_0002", "/manuais/manual/MAN_B_0002"),
        ("capitulo", "MAN_B_0002/CHAPTER_05", "/manuais/manual/MAN_B_0002/CHAPTER_05"),
        ("doc", f.DOC_B, "/manuais/doc/" + f.DOC_B),
    ],
)
def test_estrela_acende_e_apaga_so_para_o_dono(cliente, tipo, caminho, tela):
    assert not aceso(cliente.get(tela).text)
    favoritar(cliente, tipo, caminho)
    favoritar(cliente, tipo, caminho)  # de novo não duplica
    assert aceso(cliente.get(tela).text)
    assert len(itens(cliente.get("/manuais/favoritos").text)) == 1

    cliente.entrar("BIA")
    assert not aceso(cliente.get(tela).text)
    assert itens(cliente.get("/manuais/favoritos").text) == []
    # tirar dos favoritos de BIA não mexe nos de ANA
    cliente.delete(API + "favoritos", params={"tipo": tipo, "caminho": caminho})
    cliente.entrar("ANA")
    assert aceso(cliente.get(tela).text)

    cliente.delete(API + "favoritos", params={"tipo": tipo, "caminho": caminho})
    assert not aceso(cliente.get(tela).text)


def test_lista_de_favoritos_agrupada_com_revisao(cliente):
    for tipo, caminho in (
        ("doc", f.DOC_B), ("doc", f.DOC_A), ("capitulo", "MAN_B_0002/CHAPTER_05"),
        ("manual", "MAN_A_0001"),
    ):
        favoritar(cliente, tipo, caminho)
    html = cliente.get("/manuais/favoritos").text
    linhas = itens(html)
    assert linhas[0].startswith("MAN A · Manual sintético A TSN 3")
    assert linhas[1].startswith("MAN B · 05 - Outro capítulo TSN 7 · 15/03/2019")
    # documentos em grupos por manual, sem repetir a sigla na linha
    assert re.findall(r"<h3>(.*?)</h3>", html) == ["MAN A (1)", "MAN B (1)"]
    assert linhas[3].startswith("Documento sintético B1")
    assert 'aria-current="page"><span aria-hidden="true">★</span> Favoritos <span class="n">4' in html


def test_favorito_grava_a_caixa_real_e_recusa_o_que_nao_existe(cliente):
    favoritar(cliente, "doc", f.DOC_B.lower())
    assert aceso(cliente.get("/manuais/doc/" + f.DOC_B).text)
    for tipo, caminho in (("doc", "MAN_B_0002/NAO.PDF"), ("doc", "../../etc/passwd"),
                          ("manual", "SUMIU"), ("capitulo", "MAN_B_0002")):
        r = cliente.put(API + "favoritos", json={"tipo": tipo, "caminho": caminho})
        assert r.status_code == 404, caminho
    assert cliente.put(API + "favoritos", json={"tipo": "x", "caminho": "y"}).status_code == 422


def test_favorito_que_saiu_do_acervo_fica_marcado(cliente):
    favoritar(cliente, "doc", f.DOC_B)
    con = sqlite3.connect(cliente.banco)
    con.execute("UPDATE manuais_favoritos SET caminho = 'SUMIU_0001/X.PDF', titulo = 'Antigo <b>'")
    con.commit()
    con.close()
    html = cliente.get("/manuais/favoritos").text
    assert itens(html) == ["MAN B · Antigo &lt;b&gt; não está mais no acervo"]
    assert 'class="orfao"' in html
    cliente.delete(API + "favoritos", params={"tipo": "doc", "caminho": "SUMIU_0001/X.PDF"})
    assert itens(cliente.get("/manuais/favoritos").text) == []


# ----------------------------------------------------------------------------- importar favoritos


def test_exportar_e_importar_favoritos_para_outro_militar(cliente):
    favoritar(cliente, "manual", "MAN_A_0001")
    favoritar(cliente, "doc", f.DOC_B)
    r = cliente.get(API + "favoritos/exportar")
    assert 'filename="favoritos-manuais-a29.json"' in r.headers["content-disposition"]
    assert r.json()["formato"] == "manuais-a29/favoritos"

    cliente.entrar("BIA")
    favoritar(cliente, "doc", f.DOC_B)
    j = enviar(cliente, "favoritos", r.content).json()
    assert j == {
        "importados": 1, "mensagem": "1 favorito importado; 1 já estava na lista.", "fora": [],
    }
    assert len(itens(cliente.get("/manuais/favoritos").text)) == 2


def test_importa_os_favoritos_do_programa_antigo(cliente):
    raiz = "C:\\EMBRAER\\Local\\Program\\DATA\\DATA-ALX\\DATA\\"
    linhas = [
        ("MAN_A_0001\\CHAPTER_01\\DOC_A1.XML", "PEÇA ÚNICA"),
        ("man_b_0002\\chapter_05\\doc_b1.xml", "caixa trocada"),
        ("MAN_B_0002\\CHAPTER_05", "Capítulo 05"),
        ("MAN_B_0002\\CHAPTER_05\\NAO_EXISTE.XML", "Documento que saiu é antigo"),
    ]
    texto = "\r\n".join("#;#".join([raiz + c, t, "3", "MAN", t, "1", ""]) for c, t in linhas)
    conteudo = (texto + "\r\nlinha sem caminho\r\n").encode("latin-1")
    j = enviar(cliente, "favoritos", conteudo).json()
    assert j["importados"] == 3
    assert j["mensagem"] == (
        "3 favoritos importados; 1 não está no acervo; 1 linha não reconhecida."
    )
    assert j["fora"] == ["Documento que saiu é antigo (MAN_B_0002/CHAPTER_05/NAO_EXISTE.PDF)"]
    # guardados com a caixa real e o título do catálogo
    assert aceso(cliente.get("/manuais/doc/" + f.DOC_B).text)
    assert "Documento sintético A1" in cliente.get("/manuais/favoritos").text

    j = enviar(cliente, "favoritos", conteudo).json()
    assert j["importados"] == 0
    assert j["mensagem"].startswith("Nenhum favorito novo; 3 já estavam na lista")


@pytest.mark.parametrize(
    "conteudo",
    [b"", b"qualquer coisa", b"[]", b"{}", b'{"favoritos": 3}', b"[" * 5000, b"\xff\xfe\x00",
     b'{"favoritos": [{"tipo": "outro", "id": "x"}]}'],
)
@pytest.mark.parametrize("o_que", ["favoritos", "anotacoes"])
def test_arquivo_estranho_e_recusado(cliente, o_que, conteudo):
    r = enviar(cliente, o_que, conteudo)
    assert r.status_code == 422 and "não reconhecido" in r.json()["detail"]


# ----------------------------------------------------------------------------- leituras


def test_documento_reabre_onde_cada_um_parou(cliente):
    endereco = "/manuais/doc/" + f.DOC_B
    abrir_doc(cliente, f.DOC_B, "#page=3&zoom=auto,-87,842")
    assert 'data-posicao="page=3&amp;zoom=auto,-87,842"' in cliente.get(endereco).text
    abrir_doc(cliente, f.DOC_B)  # abrir de novo não perde o ponto
    assert "page=3" in cliente.get(endereco).text
    cliente.entrar("BIA")
    assert 'data-posicao=""' in cliente.get(endereco).text


@pytest.mark.parametrize(
    "texto, guardado",
    [
        ("#page=3&zoom=page-width,0,500", "page=3&zoom=page-width,0,500"),
        ("#page=12&zoom=auto,1,2&pagemode=thumbs", "page=12&zoom=auto,1,2"),
        ("page=2", "page=2"),
        ("#REF-001", ""), ("", ""), ("page=x", ""), ('page=1"><script>', "page=1"),
    ],
)
def test_so_a_posicao_do_pdf_js_e_guardada(texto, guardado):
    assert pessoal.normalizar_posicao(texto) == guardado


def test_recentes_do_mais_novo_ao_mais_antigo_sem_repetir(cliente):
    for doc in (f.DOC_A, f.DOC_B, f.DOC_A):
        abrir_doc(cliente, doc)
    html = cliente.get("/manuais/recentes").text
    assert [x.split(" TSN")[0] for x in itens(html)] == [
        "MAN A · Documento sintético A1", "MAN B · Documento sintético B1",
    ]
    assert "agora" in itens(html)[0]
    cliente.entrar("BIA")
    assert itens(cliente.get("/manuais/recentes").text) == []


def _semear_leituras(cliente, quantas):
    """Leituras antigas de ANA, uma por dia, gravadas direto no banco."""
    ana = cliente.militares["ANA"].id.hex
    con = sqlite3.connect(cliente.banco)
    con.executemany(
        "INSERT INTO manuais_leituras (id, usuario_id, caminho, titulo, manual, posicao, aberto_em)"
        " VALUES (?, ?, ?, ?, 'SUMIU', '', ?)",
        [
            (
                f"{i:032x}", ana, f"SUMIU/{i}.PDF", f"Velho {i}",
                (agora_utc() - timedelta(days=i + 2)).strftime("%Y-%m-%d %H:%M:%S.%f"),
            )
            for i in range(quantas)
        ],
    )
    con.commit()
    con.close()


def test_historico_por_dia_com_limite(cliente):
    _semear_leituras(cliente, pessoal.MAX_LEITURAS)
    abrir_doc(cliente, f.DOC_B)
    html = cliente.get("/manuais/historico").text
    linhas = itens(html)
    assert len(linhas) == pessoal.MAX_LEITURAS  # a mais antiga saiu
    assert linhas[0].startswith("MAN B · Documento sintético B1")
    assert re.search(r"\d\d:\d\d$", linhas[0])
    assert "Velho 0" in linhas[1] and "não está mais no acervo" in linhas[1]
    assert "Velho 498" in linhas[-1]
    assert re.findall(r"<section data-grupo><h2>(.*?)</h2>", html)[0] == "Hoje"
    assert len(itens(cliente.get("/manuais/recentes").text)) == 10


def test_tirar_um_e_limpar_o_historico(cliente):
    abrir_doc(cliente, f.DOC_A)
    abrir_doc(cliente, f.DOC_B, "#page=3")
    cliente.entrar("BIA")
    abrir_doc(cliente, f.DOC_A)
    cliente.entrar("ANA")
    assert cliente.delete(API + "leituras", params={"doc": f.DOC_A}).status_code == 204
    assert len(itens(cliente.get("/manuais/historico").text)) == 1
    assert cliente.delete(API + "leituras").status_code == 204
    assert itens(cliente.get("/manuais/historico").text) == []
    # com o documento ainda aberto em outra aba, a posição não o traz de volta
    cliente.put(API + "leituras", json={"doc": f.DOC_B, "posicao": "#page=4"})
    assert itens(cliente.get("/manuais/historico").text) == []
    cliente.entrar("BIA")
    assert len(itens(cliente.get("/manuais/historico").text)) == 1


# ----------------------------------------------------------------------------- anotações


def test_anotacoes_novas_mudadas_e_apagadas(cliente):
    assert anotar(cliente, novas={UID[0]: traco(), UID[1]: traco(2)}).json() == {"total": 2}
    assert anotar(cliente, mudadas={UID[0]: traco(cor=9)}, apagadas=[UID[1]]).json()["total"] == 1
    assert anotacoes(cliente) == {UID[0]: traco(cor=9)}
    assert anotacoes(cliente, f.DOC_A) == {}


def test_duas_abas_no_mesmo_documento_nao_se_apagam(cliente):
    anotar(cliente, novas={UID[0]: traco()})
    anotar(cliente, novas={UID[1]: traco()})  # a outra aba não conhece a primeira
    assert set(anotacoes(cliente)) == {UID[0], UID[1]}
    anotar(cliente, apagadas=[UID[0]])
    anotar(cliente, mudadas={UID[0]: traco(cor=5)})  # apagada numa, mudada na outra: continua fora
    assert set(anotacoes(cliente)) == {UID[1]}
    anotar(cliente, novas={UID[1]: traco(cor=7)})  # envio repetido não duplica
    assert anotacoes(cliente) == {UID[1]: traco(cor=7)}


def test_um_militar_nao_ve_nem_altera_as_anotacoes_do_outro(cliente):
    anotar(cliente, novas={UID[0]: traco()})
    cliente.entrar("BIA")
    assert anotacoes(cliente) == {}
    anotar(cliente, mudadas={UID[0]: traco(cor=1)}, apagadas=[UID[0]])
    cliente.delete(API + "anotacoes", params={"doc": f.DOC_B})
    anotar(cliente, novas={UID[0]: traco(cor=2)})  # o mesmo código, na conta dela
    assert itens(cliente.get("/manuais/anotacoes").text)[0].startswith("MAN B · Documento")
    cliente.entrar("ANA")
    assert anotacoes(cliente) == {UID[0]: traco()}


def test_pagina_aberta_por_um_militar_nao_grava_no_nome_do_outro(cliente):
    da_ana = {"X-Manuais-Usuario": str(cliente.militares["ANA"].id)}
    cliente.entrar("BIA")  # entrou em outra aba do mesmo navegador
    pedidos = [
        ("PUT", "anotacoes", {"doc": f.DOC_B, "novas": {UID[0]: traco()}}),
        ("PUT", "leituras", {"doc": f.DOC_B}),
        ("PUT", "favoritos", {"tipo": "doc", "caminho": f.DOC_B}),
    ]
    for metodo, rota, corpo in pedidos:
        r = cliente.request(metodo, API + rota, json=corpo, headers=da_ana)
        assert r.status_code == 409 and "Outro militar entrou" in r.json()["detail"]
    r = cliente.delete(API + "leituras", headers=da_ana)
    assert r.status_code == 409
    assert anotacoes(cliente) == {}


def test_revisao_nova_do_pdf_e_percebida(cliente):
    anotar(cliente, novas={UID[0]: traco()}, fingerprint="antigo")
    ler = lambda: cliente.get(API + "anotacoes", params={"doc": f.DOC_B}).json()["fingerprints"]  # noqa: E731
    assert ler() == ["antigo"]
    anotar(cliente, novas={UID[1]: traco()}, fingerprint="novo")  # viu o aviso e continuou
    assert ler() == ["novo"]


@pytest.mark.parametrize(
    "dados",
    [
        {}, {"annotationType": 13, "pageIndex": 0}, {"annotationType": 3},
        {"annotationType": 3, "pageIndex": -1}, {"annotationType": 3, "pageIndex": True},
        {"annotationType": 3, "pageIndex": 0, "value": "x" * pessoal.MAX_ANOTACAO},
    ],
)
def test_anotacao_invalida_nao_grava_nada(cliente, dados):
    assert anotar(cliente, novas={UID[0]: traco(), UID[1]: dados}).status_code == 422
    assert anotacoes(cliente) == {}


def test_anotar_exige_codigo_e_documento_validos(cliente):
    assert anotar(cliente, novas={"x' OR 1": traco()}).status_code == 422
    assert anotar(cliente, "NAO/HA.PDF", novas={UID[0]: traco()}).status_code == 404


def test_tela_de_anotacoes_e_apagar_as_de_um_documento(cliente):
    anotar(cliente, novas={UID[0]: traco(), UID[1]: traco()})
    anotar(cliente, f.DOC_A, novas={UID[2]: traco()})
    linhas = itens(cliente.get("/manuais/anotacoes").text)
    assert "1 anotação ·" in linhas[0] and "2 anotações ·" in linhas[1]
    cliente.delete(API + "anotacoes", params={"doc": f.DOC_B})
    assert len(itens(cliente.get("/manuais/anotacoes").text)) == 1


def test_exportar_e_importar_anotacoes(cliente):
    anotar(cliente, novas={UID[0]: traco(), UID[1]: traco(4)})
    arquivo = cliente.get(API + "anotacoes/exportar").content
    dados = json.loads(arquivo)
    assert dados["formato"] == "manuais-a29/anotacoes"
    assert len(dados["anotacoes"][f.DOC_B]["editores"]) == 2

    cliente.entrar("BIA")
    assert enviar(cliente, "anotacoes", arquivo).json()["mensagem"] == (
        "1 documento anotado importado."
    )
    assert sorted(a["pageIndex"] for a in anotacoes(cliente).values()) == [0, 4]
    j = enviar(cliente, "anotacoes", arquivo).json()  # a mesma data: fica como está
    assert j["mensagem"] == "Nenhum documento novo; 1 mantido como estava."

    # versão mais recente troca a guardada, sem misturar; a de fora do acervo não entra
    dados["anotacoes"][f.DOC_B].update(em="2099-01-01T00:00:00.000Z", editores=[traco(1)])
    dados["anotacoes"]["SUMIU/X.PDF"] = dados["anotacoes"][f.DOC_B]
    j = enviar(cliente, "anotacoes", json.dumps(dados).encode()).json()
    assert j["mensagem"] == (
        "Nenhum documento novo; 1 trocado pela versão mais recente; 1 não está no acervo."
    )
    assert [a["pageIndex"] for a in anotacoes(cliente).values()] == [1]


# ----------------------------------------------------------------------------- proteção


def test_gravar_exige_csrf(cliente):
    for metodo, rota in (("PUT", "favoritos"), ("PUT", "leituras"), ("PUT", "anotacoes"),
                         ("DELETE", "leituras"), ("POST", "favoritos/importar")):
        r = cliente.request(metodo, API + rota, headers={"X-Skip-CSRF": "nao"})
        assert r.status_code == 403, rota


def test_apagar_o_usuario_apaga_o_que_era_dele(cliente):
    favoritar(cliente, "doc", f.DOC_B)
    abrir_doc(cliente, f.DOC_B)
    anotar(cliente, novas={UID[0]: traco()})
    con = sqlite3.connect(cliente.banco)
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("DELETE FROM usuarios WHERE trigrama = 'ANA'")
    for tabela in ("manuais_favoritos", "manuais_leituras", "manuais_anotacoes"):
        assert con.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone() == (0,)  # noqa: S608
    con.close()
