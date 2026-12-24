"""Varredura, etapa 2 (M2): extração de links e MD5, resolução no índice, relatório.

RN-09, RN-12, RN-13, RN-14, F-34, F-52, E-02, E-18, E-20 — com o acervo sintético.
"""

import os
import shutil
import threading

import fabrica_pdf as f
import pytest

from app.modules.manuais import extracao, indice, relatorio, varredura
from scripts.manuais import varrer as comando


@pytest.fixture()
def data(acervo, tmp_path):
    destino = tmp_path / "data"
    shutil.copytree(acervo, destino, copy_function=shutil.copy2)
    return destino


@pytest.fixture()
def index(tmp_path):
    return tmp_path / "index"


def varrer(data, index, **kw):
    return varredura.varrer(data, index, **kw)


def links_de(index, origem):
    con = indice.conectar(index)
    try:
        return [
            dict(r)
            for r in con.execute(
                "SELECT l.*, d.caminho AS alvo_real FROM links l "
                "JOIN documentos o ON o.id = l.origem_id "
                "LEFT JOIN documentos d ON d.id = l.alvo_id "
                "WHERE o.caminho = ? ORDER BY l.origem_pagina, l.y1 DESC",
                (origem,),
            )
        ]
    finally:
        con.close()


def contagens(index):
    con = indice.conectar(index)
    try:
        return indice.contagens(con)
    finally:
        con.close()


# ------------------------------------------------------------------ extração


def test_extracao_le_so_links_para_outro_arquivo(acervo):
    ext = extracao.extrair(acervo / f.DOC_A)
    assert ext.erro is None and ext.paginas == 3 and ext.md5 == f.md5(acervo / f.DOC_A)
    assert len(ext.links) == 13  # 12 GoToR + 1 Launch; sem o GoTo interno e o URI
    primeiro = ext.links[0]
    assert primeiro.pagina == 1
    assert primeiro.area == (70.0, 674.0, 420.0, 692.0)  # coordenadas do PDF, origem embaixo
    assert (primeiro.arquivo, primeiro.destino) == (
        "../../MAN_B_0002/CHAPTER_05/DOC_B1.PDF",
        "REF-0001",
    )


def test_extracao_formas_de_destino(acervo):
    por_ordem = extracao.extrair(acervo / f.DOC_A).links
    assert por_ordem[2].destino in ("SEC\x19ALFA", "SECˇALFA")  # separador legado, decodificado
    assert (por_ordem[4].destino, por_ordem[4].pagina_alvo) == (None, 2)  # GoToR [2 /Fit]
    assert (por_ordem[7].destino, por_ordem[7].pagina_alvo) == (None, None)  # sem destino
    assert por_ordem[9].arquivo.endswith("DOC_B2.PDF")  # Launch
    assert por_ordem[11].arquivo == "../../MAN_B_0002/CHAPTER 06/DOC COM ESPACO.PDF"


def test_e02_extracao_de_pdf_corrompido_nao_levanta(acervo):
    ext = extracao.extrair(acervo / f.DOC_CORROMPIDO)
    assert ext.erro and ext.paginas is None and ext.links == [] and ext.md5


# ------------------------------------------------------------------ resolução (RN-12, RN-13)


def test_rn12_rn13_cada_link_do_acervo_sintetico(data, index):
    cat, res = varrer(data, index)
    assert res.links_resolvidos and not res.interrompida
    obtido = [
        (lk["resolucao"], lk["alvo_real"], lk["alvo_pagina"], lk["por_caixa"])
        for lk in links_de(index, f.DOC_A)
    ]
    assert obtido == [
        ("exato", f.DOC_B, 2, 0),
        ("prefixo", f.DOC_B, 4, 0),  # CA-05
        ("normalizado", f.DOC_B, 3, 0),  # separador legado no link
        ("normalizado", f.DOC_B, 5, 0),  # separador legado no destino
        ("pagina", f.DOC_B, 3, 0),  # GoToR [2 /Fit]
        ("exato", f.DOC_B, 2, 1),  # CA-06: arquivo achado só ignorando maiúsculas
        ("ausente", None, None, 0),  # CA-07
        ("pagina", f.DOC_B, 1, 0),  # sem destino: página 1, sem aviso
        ("primeira_pagina", f.DOC_B, 1, 0),  # E-09
        ("pagina", f.DOC_B2, 1, 0),  # Launch
        ("exato", f.DOC_B, 2, 0),  # /F em texto simples
        ("exato", f.DOC_ESPACO, 2, 0),  # E-13: caminho com espaço
        ("exato", f.DOC_B, 2, 0),  # GoToR que pede janela nova
    ]
    assert [lk["alvo_caminho"] for lk in links_de(index, f.DOC_A)][6] == (
        "MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF"
    )
    volta = links_de(index, f.DOC_B)
    assert [(lk["resolucao"], lk["alvo_real"], lk["alvo_pagina"]) for lk in volta] == [
        ("exato", f.DOC_A, 3)
    ]


def test_destinos_guardados_por_documento_e_nome(data, index):
    varrer(data, index)
    con = indice.conectar(index)
    linhas = {
        (r["nome"], r["nome_real"], r["pagina"], r["resolucao"])
        for r in con.execute(
            "SELECT t.* FROM destinos t JOIN documentos d ON d.id = t.documento_id "
            "WHERE d.caminho = ?",
            (f.DOC_B,),
        )
    }
    assert ("REF-0002", "REF-0002-B", 4, "prefixo") in linhas
    assert ("REF-INEXISTENTE", None, 1, "primeira_pagina") in linhas
    assert len(linhas) == 5  # REF-0001, REF-0002, SEC…ALFA, SEC-BETA, REF-INEXISTENTE


def test_ca12_contagens(data, index):
    varrer(data, index)
    c = contagens(index)
    assert c["links"] == 14 and c["links_arquivo_ausente"] == 1
    assert c["destinos_nao_encontrados"] == 1 and c["links_por_caixa"] == 1
    assert c["a_indexar"] == 0 and c["links_pendentes"] == 0
    assert c["paginas"] == sum(
        extracao.extrair(p).paginas or 0
        for p in data.rglob("*")
        if p.suffix.lower() == ".pdf" and not p.name.startswith(".")
    )


# ------------------------------------------------------------------ RN-09: só o que mudou


def test_rn09_segunda_varredura_nao_le_nada(data, index):
    varrer(data, index)
    _, res = varrer(data, index)
    assert res.indexados == 0 and not res.links_resolvidos


def test_rn09_arquivo_novo_conserta_link_de_outro(data, index):
    varrer(data, index)
    shutil.copy2(data / f.DOC_B2, data / "MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF")
    _, res = varrer(data, index)
    assert res.indexados == 1 and res.links_resolvidos
    ausente = links_de(index, f.DOC_A)[6]
    assert ausente["resolucao"] == "primeira_pagina"  # existe agora; o nome REF-9 não
    assert ausente["alvo_real"] == "MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF"


def test_rn09_arquivo_que_sumiu_deixa_os_links_ausentes(data, index):
    varrer(data, index)
    (data / f.DOC_B2).unlink()
    varrer(data, index)
    assert links_de(index, f.DOC_A)[9]["resolucao"] == "ausente"
    assert contagens(index)["links_arquivo_ausente"] == 2


def test_rn09_documento_alterado_tem_os_links_lidos_de_novo(data, index):
    varrer(data, index)
    f.criar_pdf(
        data / f.DOC_B,
        2,
        "Documento B1 novo",
        [f.Link(0, "para A", f.gotor("../../MAN_A_0001/CHAPTER_01/DOC_A1.PDF", "LOCAL-3"))],
        {"REF-0001": (1, 100)},
    )
    _, res = varrer(data, index)
    assert res.indexados == 1
    assert [(lk["origem_pagina"], lk["alvo_pagina"]) for lk in links_de(index, f.DOC_B)] == [(1, 3)]
    assert links_de(index, f.DOC_A)[1]["resolucao"] == "primeira_pagina"  # REF-0002 sumiu de B


def test_interrompida_continua_na_proxima(data, index):
    varredura.varrer_catalogo(data, index)
    parar = threading.Event()
    parar.set()
    res = varredura.varrer_indice(data, index, parar=parar)
    assert res.interrompida and contagens(index)["a_indexar"] > 0
    res = varredura.varrer_indice(data, index)
    assert not res.interrompida and contagens(index)["a_indexar"] == 0
    assert contagens(index)["links_pendentes"] == 0


def test_leitura_em_processos_paralelos(data, index, monkeypatch):
    monkeypatch.setattr(varredura, "_MINIMO_PARA_PROCESSOS", 2)
    _, res = varrer(data, index, processos=2)
    assert res.indexados == contagens(index)["documentos"]
    assert links_de(index, f.DOC_A)[0]["resolucao"] == "exato"


def test_e15_etapa_2_respeita_a_trava(data, index):
    varredura.varrer_catalogo(data, index)
    trava = varredura._trava(index)
    trava.acquire()
    try:
        with pytest.raises(varredura.VarreduraEmCurso):
            varredura.varrer_indice(data, index)
    finally:
        trava.release()


# ------------------------------------------------------------------ RN-14, E-02, E-20


def test_rn14_md5_divergente_e_pdf_com_erro(data, index):
    _, res = varrer(data, index)
    assert res.hash_divergente == [f.DOC_B2]
    assert [c for c, _ in res.erros] == [f.DOC_CORROMPIDO]
    c = contagens(index)
    assert (c["hash_divergente"], c["documentos_com_erro"]) == (1, 1)


def test_e20_copia_pela_metade_e_relida_quando_termina(data, index):
    alvo = data / "MAN_A_0001/CHAPTER_01/EM_COPIA.PDF"
    inteiro = (data / f.DOC_B).read_bytes()
    alvo.write_bytes(inteiro[: len(inteiro) // 3])
    _, res = varrer(data, index)
    assert "MAN_A_0001/CHAPTER_01/EM_COPIA.PDF" in [c for c, _ in res.erros]
    alvo.write_bytes(inteiro)
    os.utime(alvo, (2e9, 2e9))
    _, res = varrer(data, index)
    assert res.indexados == 1
    assert "MAN_A_0001/CHAPTER_01/EM_COPIA.PDF" not in [c for c, _ in res.erros]


# ------------------------------------------------------------------ relatório e CLI


def test_f34_relatorio_da_varredura(data, index):
    for pasta in ("MAN_C", "MAN_C_0000"):  # E-18: mesmo tipo e PN em duas pastas
        f.criar_pdf(data / pasta / "C" / "X.PDF", 1, "C")
    varrer(data, index)
    texto = (index / relatorio.ARQUIVO).read_text("utf-8")
    assert "| Links para outro PDF | 14 |" in texto
    assert (
        "`MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF` | 1 | 1 | `MAN_A_0001/CHAPTER_01/DOC_A1.PDF`"
        in texto
    )
    assert f"`{f.DOC_B}` | 1 | `REF-INEXISTENTE`" in texto
    assert f"`{f.DOC_B2}` — calculado" in texto
    assert f"`{f.DOC_CORROMPIDO}` — PDF ilegível" in texto
    assert "`MAN_C` · `MAN_C_0000`" in texto
    assert "manual novo: `MAN_A_0001`" in texto


def test_f52_comando_de_varredura(data, index, capsys):
    codigo = comando.main(["--acervo", str(data), "--indice", str(index)])
    saida = capsys.readouterr().out
    assert codigo == 1  # RN-14: há PDF corrompido e MD5 divergente
    assert "Links: 14 · arquivo ausente: 1 · destino não encontrado: 1" in saida
    assert f"MD5 divergente: {f.DOC_B2}" in saida and "Relatório:" in saida
    (data / f.DOC_CORROMPIDO).unlink()
    # recópia do documento com o auxiliar certo (a chave da varredura é o PDF — RN-09)
    f.auxiliar_xml(data / f.DOC_B2, "Documento sintético B2")
    os.utime(data / f.DOC_B2, (2e9, 2e9))
    assert comando.main(["--acervo", str(data), "--indice", str(index)]) == 0


def test_varredura_completa_nao_escreve_em_data(data, index):  # RN-01, CA-16
    def fotografia():
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(data.rglob("*"))}

    antes = fotografia()
    varrer(data, index)
    assert fotografia() == antes
    assert not any(p.suffix.lower() == ".pdf" for p in index.rglob("*"))  # nenhum PDF no índice
