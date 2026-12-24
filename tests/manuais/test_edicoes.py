"""Consulta da edição antiga de um manual, guardada quando a nova chegou."""

import fabrica_pdf as f
import pytest
from test_atualizacao import atualizar, cli, lugar, pendrive  # noqa: F401 (fixtures)

from app.modules.manuais import atualizacao

MANUAL = "MAN_B_0002"


@pytest.fixture()
def antiga(cli, lugar, pendrive):  # noqa: F811
    atualizar(cli, lugar, pendrive, [MANUAL])
    cli.entrar("ANA")  # consultar é de todos
    return atualizacao.guardados(lugar)[0]["id"]


def test_o_manual_mostra_a_edicao_antiga(cli, antiga):  # noqa: F811
    texto = cli.get(f"/manuais/manual/{MANUAL}").text
    raiz = f"/manuais/edicoes/{antiga}/manual/{MANUAL}"
    assert f'<a href="{raiz}">TSN 7 · 15/03/2019</a>' in texto and "TSN 8" in texto
    assert "edicoes-antigas" not in cli.get("/manuais/manual/MAN_A_0001").text

    texto = cli.get(raiz).text
    assert "Edição antiga: TSN 7 · 15/03/2019." in texto and f"{raiz}/CHAPTER_05" in texto
    texto = cli.get(f"{raiz}/CHAPTER_05").text
    assert "Documento sintético B1" in texto and "revisão nova" not in texto
    assert f'href="/manuais/manual/{MANUAL}"' in texto  # leva à edição em uso


def test_documento_da_edicao_antiga(cli, antiga, lugar):  # noqa: F811
    base = f"/manuais/edicoes/{antiga}/doc/"
    texto = cli.get(base + f.DOC_B).text
    assert 'data-revisao="EDIÇÃO ANTIGA: TSN 7 · 15/03/2019"' in texto  # rodapé da impressão
    assert f'data-edicao="{antiga}"' in texto and "Edição antiga: TSN 7" in texto
    for ausente in ("anotacoes.js", "pessoal.js", "referencias.js"):
        assert ausente not in texto
    # o PDF é o da pasta guardada, mesmo com o do acervo mudado
    guardado = lugar.substituidos / antiga / f.DOC_B
    (lugar.data / f.DOC_B).write_bytes(b"%PDF outro")
    assert cli.get(f"/manuais/arquivo/{f.DOC_B}?edicao={antiga}").content == guardado.read_bytes()
    assert cli.get(f"/manuais/arquivo/{f.DOC_B}").content == b"%PDF outro"
    r = cli.get("/manuais/api/destino", params={"doc": f.DOC_B, "pagina": 0, "edicao": antiga})
    assert r.status_code == 200
    # link para outro manual: só existe o que está em uso
    r = cli.get(base + f.DOC_A)
    assert r.status_code == 307 and r.headers["location"] == "/manuais/doc/" + f.DOC_A


@pytest.mark.parametrize("edicao", ["%2e%2e", "x", "20200101-000000-000000", "..%2Facervo"])
def test_edicao_que_nao_existe(cli, antiga, edicao):  # noqa: F811
    assert cli.get(f"/manuais/edicoes/{edicao}/manual/{MANUAL}").status_code == 404
    assert cli.get(f"/manuais/edicoes/{edicao}/doc/NAO/HA.PDF").status_code == 404
    assert cli.get(f"/manuais/arquivo/{f.DOC_B}", params={"edicao": edicao}).status_code == 404


def test_nada_fora_da_pasta_guardada(cli, antiga):  # noqa: F811
    raiz = f"/manuais/edicoes/{antiga}/"
    for caminho in ("manual/version", "manual/%2e%2e", f"manual/{MANUAL}/NAO_HA", "manual/MAN_A_0001",
                    "doc/%2e%2e/%2e%2e/acervo/NAO.PDF"):
        assert cli.get(raiz + caminho).status_code == 404, caminho
    assert cli.get(f"/manuais/arquivo/{MANUAL}/ADM_{MANUAL}_PUB.xml?edicao={antiga}").status_code == 404
