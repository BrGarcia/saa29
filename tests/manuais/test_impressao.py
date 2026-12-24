"""Rodapé de cópia não controlada nas páginas impressas."""

import fabrica_pdf as f

from app.modules.manuais.config import AVISO_IMPRESSAO, Impressao


def test_configuracao(tmp_path):
    assert Impressao.carregar(tmp_path / "nao-existe.toml") == Impressao(True, AVISO_IMPRESSAO)
    arq = tmp_path / "impressao.toml"
    arq.write_text('rodape = false\naviso = "USO INTERNO"\n', "utf-8")
    assert Impressao.carregar(arq) == Impressao(False, "USO INTERNO")
    arq.write_text('aviso = "   "\n', "utf-8")  # aviso vazio: volta o padrão
    assert Impressao.carregar(arq).aviso == AVISO_IMPRESSAO
    assert Impressao.carregar().rodape is True  # o arquivo do projeto: ligado


def test_pagina_do_documento_leva_os_dados_do_rodape(cliente):
    r = cliente.get("/manuais/doc/" + f.DOC_B).text
    assert f'data-rodape="{AVISO_IMPRESSAO}"' in r
    assert 'data-revisao="TSN 7 · 15/03/2019"' in r and 'data-nome="DOC_B1.PDF"' in r
    assert "/static/js/manuais/impressao.js" in r


def test_rodape_desligado(abrir_telas, acervo, tmp_path):
    c = abrir_telas(acervo, tmp_path, Impressao(rodape=False))
    assert 'data-rodape=""' in c.get("/manuais/doc/" + f.DOC_B).text
