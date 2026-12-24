"""Documento que o sumário cita e a mídia não trouxe: entra o da revisão anterior, com aviso."""

import re
import shutil
from pathlib import Path

import fabrica_pdf as f
import pytest
from test_atualizacao import atualizar, cli, comparar, lugar  # noqa: F401 (fixtures)

from app.modules.manuais import catalogo, completar, copia_r2, varredura

SSM = "SSM_1748"
REV10 = "Rev. 10, 25/04/2016"
SUMARIO = [
    "21-00-80 U Nov 21/18 AR CONDICIONADO",
    "Page 101, Sheet 1 U Nov 21/18 EFETIVIDADE: MONOPOSTO",
    "Page 102, Sheet 1 U Nov 21/18 EFETIVIDADE: BIPOSTO",
    "21-26-80 U Nov 21/18 VENTILACAO",
    "Page 1, Sheet 1 U Nov 21/18 EFETIVIDADE: TODOS",
    "Page 1, Sheet 2 U Nov 21/18 EFETIVIDADE: TODOS",
    "21-31-80 D Nov 21/18 PRESSURIZACAO",
    "Page 101, Sheet 1 D Nov 21/18 EFETIVIDADE: TODOS",
    "21-61-80 U Nov 21/18 TEMPERATURA",
    "Page 103, Sheet 1 U Nov 21/18 EFETIVIDADE: TODOS",
]
CAP = "CHAPTER_21"


def desenho(pasta: Path, final: str, texto: str, *, titulo=f.auxiliar_title, **kw) -> Path:
    pdf = f.criar_pdf(pasta / CAP / f"SSM1748_{final}.PDF", 1, texto)
    titulo(pdf, f"Desenho {final}", **kw)
    return pdf


def nova(pasta: Path, finais=("21-00-80-101",), tsn=13, data="20200617") -> Path:
    f.criar_pdf(pasta / CAP / "025-SSM1748_21-TOC.PDF", 1, "Sumario", linhas=SUMARIO)
    for final in finais:
        desenho(pasta, final, f"novo {final}", titulo=f.auxiliar_xml)
    f.pub_xml(pasta, tsn, data)
    return pasta


def antiga(pasta: Path) -> Path:
    for final in ("21-00-80-101", "21-00-80-102", "21-26-80-001", "21-31-80-101", "21-99-80-101"):
        desenho(pasta, final, f"antigo {final}", revisado=True)
    return pasta


@pytest.fixture()
def dvd(tmp_path) -> Path:
    """O DVD Program: a geração de 2020 do SSM veio incompleta; a de 2016, ao lado, não."""
    raiz = tmp_path / "19MAIO26"
    prog = raiz / "Program" / "Data"
    nova(prog / "Data-ALX" / "Data" / SSM)
    antiga(prog / SSM)
    f._version(raiz / "Program" / "version", SSM, "10", "04/25/2016")
    return raiz


def pdfs(pasta: Path) -> set[str]:
    return {re.sub(r".*SSM1748_(.*)\.PDF", r"\1", p.name) for p in pasta.rglob("SSM1748_*.PDF")}


COMPLETO = {"21-00-80-101", "21-00-80-102", "21-26-80-001"}


# ----------------------------------------------------------------------------- a regra


def test_so_completa_o_que_o_sumario_cita_e_nao_foi_eliminado(tmp_path):
    n, a = nova(tmp_path / "n" / SSM), antiga(tmp_path / "a" / SSM)
    feitos, faltando = completar.completar(n, [(a, REV10)])
    # 21-31-80 foi eliminado, 21-99-80 saiu do sumário; 21-61-80 não existe em revisão nenhuma
    assert feitos == [f"{CAP}/SSM1748_21-00-80-102.PDF", f"{CAP}/SSM1748_21-26-80-001.PDF"]
    assert faltando == 1 and pdfs(n) == COMPLETO
    completado, proprio = (n / CAP / f"SSM1748_21-00-80-{p}.PDF" for p in (102, 101))
    assert catalogo.revisao_anterior(completado) == REV10 and not catalogo.revisao_anterior(proprio)
    # o selo "Revisado" da revisão antiga não vale para a que está em uso
    assert catalogo.ler_auxiliar(completado) == catalogo.Auxiliar(titulo="Desenho 21-00-80-102")
    assert proprio.read_bytes() != (a / CAP / proprio.name).read_bytes()
    assert completar.completar(n, [(a, REV10)])[0] == []  # de novo, nada muda


def test_a_revisao_mais_nova_tem_preferencia(tmp_path):
    n = nova(tmp_path / "n" / SSM)
    meio, velha = tmp_path / "m" / SSM, antiga(tmp_path / "v" / SSM)
    desenho(meio, "21-00-80-102", "do meio")
    marcado = desenho(meio, "21-26-80-001", "completado antes")
    marcado.with_suffix(".anterior").write_text("Rev. 08, 21/10/2013", encoding="utf-8")
    completar.completar(n, [(meio, "Rev. 12, 01/02/2018"), (velha, REV10)])
    marcas = {p.stem[-13:-4] + p.stem[-4:]: catalogo.revisao_anterior(p) for p in n.rglob("SSM*.PDF")}
    # o que na revisão do meio já era emprestado perde para o da revisão 10
    assert sorted(m for m in marcas.values() if m) == [REV10, "Rev. 12, 01/02/2018"]


def test_arquivo_estragado_nao_completa(tmp_path):
    n, a = nova(tmp_path / "n" / SSM), antiga(tmp_path / "a" / SSM)
    (a / CAP / "SSM1748_21-00-80-102.PDF").write_bytes(b"nao e pdf")
    desenho(a, "21-26-80-001", "x", titulo=f.auxiliar_xml, hash_="0" * 32)
    assert completar.completar(n, [(a, REV10)])[0] == []


def test_os_completados_nao_contam_na_comparacao():
    itens = {"c/a.pdf": 1, "c/a.xml": 1, "c/b.pdf": 2, "c/b.title": 1, "c/b.anterior": 9}
    assert completar.sem_os_completados(itens) == {"c/a.pdf": 1, "c/a.xml": 1}


# ----------------------------------------------------------------------------- pela tela


def test_o_dvd_completa_o_manual_com_a_geracao_anterior(cli, lugar, dvd):  # noqa: F811
    reg = atualizar(cli, lugar, dvd, [SSM])
    assert reg["novos"] == [SSM] and not reg["falhas"]
    assert "aviso em cada um: 2. Citados que continuam faltando: 1." in reg["avisos"][0]
    pasta = lugar.data / SSM
    assert pdfs(pasta) == COMPLETO
    # com os completados, o manual continua igual ao do DVD, e a cópia no R2 os leva
    assert comparar(cli, dvd)[SSM]["situacao"] == "igual"
    assert any(a.suffix == ".anterior" for a in copia_r2.partes(lugar.data)[SSM])

    aviso = f"Revisão anterior: {REV10}"
    completado = f"{SSM}/{CAP}/SSM1748_21-00-80-102.PDF"
    lista = cli.get(f"/manuais/manual/{SSM}/{CAP}").text
    assert lista.count(aviso) == 2 and "Desenho 21-00-80-102" in lista
    doc = cli.get(f"/manuais/doc/{completado}").text
    assert f'data-revisao="{aviso}"' in doc  # é o que sai no rodapé da impressão
    assert f">{aviso}</span>" in doc
    assert "Revisão anterior" not in cli.get(f"/manuais/doc/{completado.replace('102', '101')}").text
    busca = cli.get("/manuais/busca?q=antigo").text
    assert "Desenho 21-00-80-102" in busca and aviso in busca
    itens = cli.post("/manuais/api/itens", json={"documentos": [completado]}).json()["documentos"]
    assert itens[completado]["revisao"] == aviso
    # não entram em "o que mudou nesta revisão"
    assert "Desenho" not in cli.get(f"/manuais/revisoes/{SSM}").text


def test_revisao_seguinte_aproveita_o_que_estava_em_uso_e_troca_o_que_chegou(cli, lugar, dvd, tmp_path):  # noqa: F811
    atualizar(cli, lugar, dvd, [SSM])
    # a revisão 14 traz o 102, que estava emprestado, e deixa de fora o 101, que era da 13
    outro = tmp_path / "CD" / "data"
    nova(outro / SSM, finais=("21-00-80-102",), tsn=14, data="20260519")
    reg = atualizar(cli, lugar, outro.parent, [SSM])
    assert reg["substituidos"] == [SSM]
    pasta = lugar.data / SSM / CAP
    marcas = {p.name[8:20]: catalogo.revisao_anterior(p) for p in pasta.glob("SSM1748_*.PDF")}
    assert marcas == {
        "21-00-80-101": "TSN 13, 17/06/2020", "21-00-80-102": "", "21-26-80-001": REV10,
    }  # fmt: skip


def test_voltar_a_uma_revisao_antiga_nao_a_completa_com_a_nova(cli, lugar, dvd, tmp_path):  # noqa: F811
    atualizar(cli, lugar, dvd, [SSM])
    velho = tmp_path / "CD" / "data"
    nova(velho / SSM, finais=("21-00-80-102",), tsn=9, data="20150101")
    atualizar(cli, lugar, velho.parent, [SSM])
    assert pdfs(lugar.data / SSM) == {"21-00-80-102"}


def test_verificar_o_acervo_mantem_o_aviso(cli, lugar, dvd):  # noqa: F811
    atualizar(cli, lugar, dvd, [SSM])
    shutil.rmtree(lugar.index)
    varredura.varrer(lugar.data, lugar.index)
    assert "Revisão anterior" in cli.get(f"/manuais/manual/{SSM}/{CAP}").text
