"""Painel de revisões."""

import re

import fabrica_pdf as f
import pytest

from app.modules.manuais import indice
from app.modules.manuais.config import Categorias


@pytest.fixture(scope="module")
def esperado(indice_pronto):
    """As contagens tiradas direto do índice, para conferir a tela contra elas."""
    con = indice.conectar(indice_pronto)
    try:
        return {
            r[0]: r[1:]
            for r in con.execute(
                "SELECT m.pasta, COUNT(*), CAST(TOTAL(d.revisao = 'N') AS INT), "
                "CAST(TOTAL(d.revisao = 'R') AS INT), CAST(TOTAL(d.rev_temporaria = 1) AS INT) FROM documentos d JOIN manuais m ON m.id = d.manual_id "
                "GROUP BY m.pasta"
            )
        }
    finally:
        con.close()


def test_contagens_conferem_com_o_indice(indice_pronto, esperado):
    con = indice.conectar(indice_pronto)
    try:
        linhas = indice.revisoes(con, Categorias.carregar())
    finally:
        con.close()
    assert len(linhas) == len(esperado)
    for x in linhas:
        assert (x.documentos, x.novos, x.revisados, x.temporarias) == esperado[x.manual.pasta]
    assert sum(x.novos + x.revisados for x in linhas) > 0  # o sintético tem selos


def test_painel_uma_tabela_por_colecao(cliente, esperado):
    r = cliente.get("/manuais/revisoes")
    assert r.status_code == 200
    for colecao in ("manutencao", "operacional", "boletins"):
        assert f'id="rev-{colecao}"' in r.text
    linha = re.search(r'<tr data-pasta="MAN_B_0002">(.*?)</tr>', r.text, re.S).group(1)
    assert "TSN 7 · 15/03/2019" in linha  # R-2: revisão e data
    docs, novos, revisados, temp = esperado["MAN_B_0002"]
    assert f">{docs}<" in linha
    if novos:
        assert f'href="/manuais/revisoes/MAN_B_0002?selo=novo">{novos}<' in linha
    if revisados:
        assert f'href="/manuais/revisoes/MAN_B_0002?selo=revisado">{revisados}<' in linha


def test_api_revisoes(cliente, esperado):
    j = cliente.get("/manuais/api/revisoes").json()["manuais"]
    b = next(x for x in j if x["pasta"] == "MAN_B_0002")
    assert b["revisao"] == "TSN 7 · 15/03/2019" and b["data"] == "2019-03-15"
    assert (b["documentos"], b["novos"], b["revisados"], b["temporarias"]) == esperado["MAN_B_0002"]
    assert b["url"] == "/manuais/revisoes/MAN_B_0002"


def test_o_que_mudou_no_manual(cliente, indice_pronto):
    con = indice.conectar(indice_pronto)
    try:
        alterados = {
            r[0]: r[1:]
            for r in con.execute(
                "SELECT d.caminho, d.revisao, d.rev_temporaria FROM documentos d "
                "JOIN manuais m ON m.id = d.manual_id WHERE m.pasta = 'MAN_A_0001' "
                "AND (d.revisao IN ('N', 'R') OR d.rev_temporaria = 1)"
            )
        }
    finally:
        con.close()
    assert alterados, "o sintético precisa de documentos com selo no MAN A"
    r = cliente.get("/manuais/revisoes/MAN_A_0001").text
    links = set(re.findall(r'<li><a href="/manuais/doc/([^"]+)"', r))
    assert links == {c.replace(" ", "%20") for c in alterados}
    novos = {c for c, (rev, _) in alterados.items() if rev == "N"}
    selo, rotulo, letra = ("novo", "Novos", "N") if novos else ("revisado", "Revisados", "R")
    so_esses = {c.replace(" ", "%20") for c, (rev, _) in alterados.items() if rev == letra}
    r = cliente.get("/manuais/revisoes/MAN_A_0001", params={"selo": selo}).text
    assert set(re.findall(r'<li><a href="/manuais/doc/([^"]+)"', r)) == so_esses
    assert f'aria-current="page">{rotulo}' in r


def test_manual_sem_mudanca_caixa_e_inexistente(cliente):
    r = cliente.get(f"/manuais/revisoes/{f.BOLETINS}", params={"selo": "temporaria"})
    assert r.status_code == 200 and 'id="nada-mudou"' in r.text
    r = cliente.get("/manuais/revisoes/man_b_0002", params={"selo": "novo"})
    assert r.status_code == 301 and r.headers["location"] == "/manuais/revisoes/MAN_B_0002?selo=novo"
    assert cliente.get("/manuais/revisoes/NAO_EXISTE").status_code == 404
    assert cliente.get("/manuais/revisoes/MAN_B_0002", params={"selo": "xyz"}).status_code == 200


def test_links_para_o_painel(cliente):
    assert 'href="/manuais/revisoes"' in cliente.get("/manuais").text
    assert 'href="/manuais/revisoes/MAN_B_0002"' in cliente.get("/manuais/manual/MAN_B_0002").text
