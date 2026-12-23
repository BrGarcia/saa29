"""RN-12 (arquivo de um link) e RN-13 (destino nomeado) — direto dos arquivos, sem índice."""

import os
import shutil

import fabrica_pdf as f
import pytest

from app.modules.manuais import links

SEP = "\x19"


# ------------------------------------------------------------------ RN-12


def test_rn12_caminho_exato(acervo):
    r, frag = links.resolver_link(
        acervo, f.DOC_A, "../../MAN_B_0002/CHAPTER_05/DOC_B1.PDF#nameddest=REF-0001"
    )
    assert (r.caminho, r.resolucao, frag) == (f.DOC_B, "exato", "nameddest=REF-0001")


def test_rn12_ignora_maiusculas_e_devolve_a_caixa_real(acervo):  # E-10, CA-06
    r, _ = links.resolver_link(acervo, f.DOC_A, "../../man_b_0002/chapter_05/doc_b1.pdf")
    assert (r.caminho, r.resolucao) == (f.DOC_B, "caixa")


def test_rn12_decodifica_percentual_e_barra_invertida(acervo):
    r, _ = links.resolver_link(
        acervo, f.DOC_A, "..\\..\\MAN_B_0002\\CHAPTER%2006\\DOC%20COM%20ESPACO.PDF"
    )
    assert (r.caminho, r.resolucao) == (f.DOC_ESPACO, "exato")


def test_rn12_arquivo_ausente(acervo):  # E-08
    r, _ = links.resolver_link(acervo, f.DOC_A, "../../MAN_B_0002/CHAPTER_05/NAO_EXISTE.PDF")
    assert (r.caminho, r.resolucao) == (None, "ausente")


@pytest.mark.parametrize(
    "alvo", ["../../../fora.pdf", "../../../../etc/passwd", "/etc/passwd", "#so-fragmento"]
)
def test_rn12_nao_sai_de_data(acervo, alvo):
    r, _ = links.resolver_link(acervo, f.DOC_A, alvo)
    assert (r.caminho, r.resolucao) == (None, "invalido")


@pytest.mark.parametrize("caminho", ["", ".", "..", "../x.pdf", "MAN_A_0001/../../x.pdf", "a\x00b"])
def test_localizar_recusa_caminho_que_escapa(acervo, caminho):
    assert links.localizar(acervo, caminho).caminho is None


def test_localizar_pasta_nao_e_documento(acervo):
    assert links.localizar(acervo, "MAN_A_0001/CHAPTER_01").resolucao == "ausente"
    assert links.localizar_pasta(acervo, "man_a_0001/chapter_01") == "MAN_A_0001/CHAPTER_01"


def test_manual_copiado_depois_aparece_sem_reiniciar(tmp_path):  # CA-02, D-11
    f.criar_acervo(tmp_path)
    assert links.localizar(tmp_path, "MAN_NOVO_0003/CHAPTER_05/DOC_B1.PDF").resolucao == "ausente"
    shutil.copytree(tmp_path / "MAN_B_0002", tmp_path / "MAN_NOVO_0003")
    assert links.localizar(tmp_path, "MAN_NOVO_0003/CHAPTER_05/DOC_B1.PDF").resolucao == "exato"


def test_pasta_que_muda_no_mesmo_instante_e_relida(tmp_path):
    (tmp_path / "A").mkdir()
    instante = os.stat(tmp_path).st_mtime_ns
    assert links.localizar_pasta(tmp_path, "B") is None
    (tmp_path / "B").mkdir()
    os.utime(tmp_path, ns=(instante, instante))  # o relógio do disco não andou
    assert links.localizar_pasta(tmp_path, "B") == "B"


# ------------------------------------------------------------------ RN-13


def test_rn13_exato(acervo):
    d = links.resolver_destino(acervo / f.DOC_B, "REF-0001")
    assert (d.pagina, d.resolucao, d.nome_real, d.y) == (2, "exato", "REF-0001", 400)
    assert d.x is None  # x = 0 no destino vale "manter a posição horizontal"


@pytest.mark.parametrize("pedido", [f"SEC{SEP}ALFA", "SECˇALFA"])
def test_rn13_normalizado_separador_no_link(acervo, pedido):
    d = links.resolver_destino(acervo / f.DOC_B, pedido)
    assert (d.pagina, d.resolucao, d.nome_real) == (3, "normalizado", "SEC-ALFA")


def test_rn13_normalizado_separador_no_destino(acervo):
    d = links.resolver_destino(acervo / f.DOC_B, "SEC-BETA")
    assert (d.pagina, d.resolucao) == (5, "normalizado")
    assert links.normalizar(d.nome_real) == "SEC-BETA"


def test_rn13_prefixo_menor_pagina_e_o_mais_alto(acervo):  # CA-05
    d = links.resolver_destino(acervo / f.DOC_B, "REF-0002")
    # -A e -B estão na mesma página; vale o mais alto (-B), não o primeiro em ordem alfabética
    assert (d.pagina, d.resolucao, d.nome_real, d.y) == (4, "prefixo", "REF-0002-B", 700)


@pytest.mark.parametrize(
    "nome", ["REF-0001", "REF-0002-A", "SEC-ALFA", f"SEC{SEP}BETA", "SEC\u02c7BETA"]
)
def test_rn13_lote_e_consulta_avulsa_dao_a_mesma_resposta(acervo, nome):
    avulsa = links.resolver_destino(acervo / f.DOC_B, nome)
    assert avulsa.resolucao in ("exato", "normalizado")
    links._nomes.clear()
    assert links.resolver_em_lote(acervo / f.DOC_B, [nome]) == {nome: avulsa}


def test_rn13_destino_sem_coordenada_abre_no_topo_da_pagina(tmp_path):
    pdf = f.criar_pdf(tmp_path / "N.PDF", 3, "N", destinos={"TOPO": (0, None), "MEIO": (2, None)})
    for nome, pagina in (("TOPO", 1), ("MEIO", 3)):
        d = links.resolver_destino(pdf, nome)
        assert (d.pagina, d.resolucao, d.x, d.y) == (pagina, "exato", None, None)


def test_rn13_nome_com_percentual_nao_e_decodificado(tmp_path):
    pdf = f.criar_pdf(tmp_path / "P.PDF", 2, "P", destinos={"A%41": (1, 300)})
    assert links.resolver_destino(pdf, "A%41").pagina == 2
    assert links.resolver_destino(pdf, "AA").resolucao == "primeira_pagina"


def test_rn13_inexistente_abre_na_primeira_pagina(acervo):  # E-09
    d = links.resolver_destino(acervo / f.DOC_B, "REF-INEXISTENTE")
    assert (d.pagina, d.resolucao, d.nome_real) == (1, "primeira_pagina", None)


def test_rn13_sem_destino_pagina_1_sem_aviso(acervo):
    assert links.resolver_destino(acervo / f.DOC_B, "").resolucao == "pagina"


def test_rn13_gotor_com_numero_de_pagina(acervo):
    assert links.resolver_pagina(acervo / f.DOC_B, 2).pagina == 3  # o PDF conta de 0, a tela de 1
    assert links.resolver_pagina(acervo / f.DOC_B, 99).pagina == 5  # além do fim: última
    assert links.resolver_pagina(acervo / f.DOC_B, -4).pagina == 1


def test_e02_pdf_corrompido_levanta_erro_sem_derrubar_o_cache(acervo):
    with pytest.raises(Exception):  # noqa: B017
        links.resolver_destino(acervo / f.DOC_CORROMPIDO, "X")
    assert links.resolver_destino(acervo / f.DOC_B, "REF-0001").pagina == 2


def test_destinos_sao_relidos_quando_o_arquivo_muda(tmp_path):  # chave (caminho, mtime, bytes)
    pdf = f.criar_pdf(tmp_path / "X.PDF", 3, "X", destinos={"R": (0, 100)})
    assert links.resolver_destino(pdf, "R").pagina == 1
    f.criar_pdf(pdf, 4, "X revisado", destinos={"R": (2, 100), "R2": (3, 50)})
    assert links.resolver_destino(pdf, "R").pagina == 3
