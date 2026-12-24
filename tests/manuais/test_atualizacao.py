"""Atualização do acervo pelo navegador (etapa 10.4): comparar, enviar, trocar e desfazer.

O "pendrive" é uma pasta temporária com PDFs sintéticos, enviada como o navegador envia.
"""

import contextlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import fabrica_pdf as f
import pytest

from app.modules.manuais import atualizacao, indice, origem, varredura
from app.modules.manuais.atualizacao import Lugar

API = "/manuais/api/"
NOVO = "NOVO_0005"
RAIZ = Path(__file__).resolve().parents[2]
EU = {"id": "1", "nome": "ENC"}


@pytest.fixture()
def lugar(acervo, indice_pronto, tmp_path) -> Lugar:
    """Cópia gravável do acervo sintético, com o índice já montado."""
    data = tmp_path / "manuais" / "acervo"
    shutil.copytree(acervo, data, copy_function=shutil.copy2)
    lugar = Lugar.de(data, tmp_path / "manuais" / "indice")
    varredura.varrer(lugar.data, lugar.index)
    return lugar


def na_hora(lugar, reg):
    """Roda a operação no próprio teste, sem outro processo."""
    atualizacao.executar(lugar, reg["id"])


@pytest.fixture()
def cli(abrir_telas, lugar):
    from app.bootstrap.main import app
    from app.modules.manuais.router_atualizacao import obter_disparo

    cliente = abrir_telas(lugar.data, lugar.index)
    cliente.entrar("ENC")
    app.dependency_overrides[obter_disparo] = lambda: na_hora
    yield cliente
    app.dependency_overrides.pop(obter_disparo, None)


@pytest.fixture()
def pendrive(lugar, tmp_path) -> Path:
    """Um manual mais recente, um novo, um igual, um mais antigo e um sem data."""
    d = tmp_path / "PENDRIVE" / "data"
    for pasta in ("MAN_A_0001", "MAN_B_0002", f.CMM, f.SEM_TIPO):
        shutil.copytree(lugar.data / pasta, d / pasta, copy_function=shutil.copy2)
    for nome in ("manual_details.xml", "manual_type.xml"):
        shutil.copy2(lugar.data / nome, d / nome)
    f.pub_xml(d / "MAN_B_0002", 8, "20210101")
    pdf = f.criar_pdf(d / "MAN_B_0002" / "CHAPTER_05" / "DOC_B9.PDF", 1, "Revisao nova B9")
    f.auxiliar_xml(pdf, "Documento da revisão nova")
    # o acervo tem esse defeito conhecido; a revisão nova vem sem ele
    f.auxiliar_xml(d / f.DOC_B2, "Documento sintético B2")
    pdf = f.criar_pdf(d / NOVO / "CHAPTER_01" / "NOVO_01-00-00.PDF", 2, "Recem chegado")
    f.auxiliar_xml(pdf, "Documento recém-chegado")
    f.pub_xml(d / NOVO, 1, "20210202")
    f.pub_xml(d / f.CMM, 11, "20190101")
    f.criar_pdf(d / f.SEM_TIPO / "PASTA" / "OUTRO.PDF", 1, "Outro")
    return d.parent


# ----------------------------------------------------------------------------- navegador simulado


def listar(pasta: Path) -> list[tuple[str, Path]]:
    """Como `webkitRelativePath`: o caminho começa pelo nome da pasta escolhida."""
    return [
        (p.relative_to(pasta.parent).as_posix(), p) for p in sorted(pasta.rglob("*")) if p.is_file()
    ]


def formulario(arquivos):
    lista = [[c, p.stat().st_size, p.stat().st_mtime] for c, p in arquivos]
    partes = [("lista", ("lista.json", json.dumps(lista)))]
    partes += [
        ("textos", (str(i), p.read_bytes()))
        for i, (c, p) in enumerate(arquivos)
        if origem.precisa_do_conteudo(c)
    ]
    return partes


def comparar(cli, pasta):
    r = cli.post(API + "atualizacao/comparar", files=formulario(listar(pasta)))
    assert r.status_code == 200, r.text
    return {m["pasta"]: m for m in r.json()["manuais"]}


def iniciar(cli, pasta, manuais):
    return cli.post(
        API + "atualizacao",
        files=formulario(listar(pasta)),
        data={"manuais": json.dumps(manuais), "de": pasta.name},
    )


def mandar(cli, id_, indice_, inicio, dados):
    return cli.post(
        f"{API}atualizacao/{id_}/partes",
        files={"dados": ("lote", dados)},
        data={"pedacos": json.dumps([[indice_, inicio, len(dados)]])},
    )


def enviar(cli, pasta, envio, trocar=lambda caminho, dados: dados):
    arquivos = listar(pasta)
    for i in envio["arquivos"]:
        caminho, p = arquivos[i]
        r = mandar(cli, envio["id"], i, 0, trocar(caminho, p.read_bytes()))
        assert r.status_code == 200, r.text


def atualizar(cli, lugar, pasta, manuais, **kw) -> dict:
    r = iniciar(cli, pasta, manuais)
    assert r.status_code == 201, r.text
    enviar(cli, pasta, r.json(), **kw)
    assert cli.post(f"{API}atualizacao/{r.json()['id']}/concluir").status_code == 202
    return atualizacao.ler(lugar, r.json()["id"])


def foto(pasta: Path) -> dict[str, bytes]:
    return {p.relative_to(pasta).as_posix(): p.read_bytes() for p in pasta.rglob("*") if p.is_file()}


# ----------------------------------------------------------------------------- quem pode


ROTAS = [
    ("get", "/manuais/atualizar"), ("get", "/manuais/atualizar/relatorio"),
    ("get", API + "atualizacao"), ("post", API + "atualizacao"),
    ("post", API + "atualizacao/comparar"), ("post", API + "atualizacao/x/partes"),
    ("post", API + "atualizacao/x/concluir"), ("post", API + "atualizacao/x/cancelar"),
    ("post", API + "acervo/verificar"), ("post", API + "acervo/copiar"),
    ("post", API + "acervo/retirar"), ("post", API + "acervo/voltar"),
    ("delete", API + "guardados"),
]  # fmt: skip


@pytest.mark.parametrize(("metodo", "rota"), ROTAS)
def test_mantenedor_nao_atualiza(cli, lugar, metodo, rota):
    cli.entrar("ANA")
    r = getattr(cli, metodo)(rota)
    # na página, a recusa leva ao login; na API, responde 403
    assert r.status_code == 403 or (r.status_code in (302, 303) and "/login" in r.headers["location"])
    assert atualizacao.historico(lugar) == []


def test_toda_rota_de_atualizacao_esta_na_lista_acima():
    from app.modules.manuais.router_atualizacao import router

    def forma(caminho):
        return caminho.replace("{id_}", "x")

    existentes = {(m.lower(), "/manuais" + forma(r.path)) for r in router.routes for m in r.methods}
    assert existentes == set(ROTAS)


@pytest.mark.parametrize("quem", ["ENC", "INS", "ADM"])
def test_os_tres_perfis_veem_o_atalho_e_a_tela(cli, quem):
    cli.entrar(quem)
    assert 'href="/manuais/atualizar"' in cli.get("/manuais").text
    r = cli.get("/manuais/atualizar")
    assert r.status_code == 200 and "Escolher pasta" in r.text


def test_mantenedor_nao_ve_o_atalho(cli):
    cli.entrar("ANA")
    assert 'href="/manuais/atualizar"' not in cli.get("/manuais").text


# ----------------------------------------------------------------------------- comparação


def test_comparar_diz_o_que_muda_sem_gravar(cli, lugar, pendrive):
    antes = foto(lugar.data.parent / "acervo")
    plano = comparar(cli, pendrive)
    assert {p: (m["situacao"], m["marcado"]) for p, m in plano.items()} == {
        NOVO: ("novo", True),
        "MAN_B_0002": ("mais_recente", True),
        "MAN_A_0001": ("igual", False),
        f.CMM: ("mais_antigo", False),
        f.SEM_TIPO: ("diferente", False),
    }
    assert plano["MAN_B_0002"]["para"].endswith("01/01/2021")
    assert foto(lugar.data) == antes and not lugar.preparo.exists()


def test_a_pasta_de_um_manual_so_tambem_serve(cli, pendrive):
    assert list(comparar(cli, pendrive / "data" / "MAN_B_0002")) == ["MAN_B_0002"]


def test_pasta_sem_manuais_e_recusada_com_explicacao(cli, tmp_path):
    f.criar_pdf(tmp_path / "fotos" / "viagem" / "RECIBO.PDF", 1, "Recibo")
    r = cli.post(API + "atualizacao/comparar", files=formulario(listar(tmp_path / "fotos")))
    assert r.status_code == 422 and "Não há manuais nesta pasta" in r.json()["detail"]


@pytest.mark.parametrize("lista", ["{", "[]", '[["a"]]', '[["a/b.PDF", -1, 0]]'])
def test_lista_invalida(cli, lista):
    r = cli.post(API + "atualizacao/comparar", files={"lista": ("lista.json", lista)})
    assert r.status_code == 422


# ----------------------------------------------------------------------------- troca e volta


def test_atualizar_e_desfazer(cli, lugar, pendrive):
    antes = foto(lugar.data / "MAN_B_0002")
    reg = atualizar(cli, lugar, pendrive, ["MAN_B_0002", NOVO])
    assert (reg["estado"], reg["novos"], reg["substituidos"], reg["falhas"]) == (
        "concluida", [NOVO], ["MAN_B_0002"], [],
    )  # fmt: skip
    assert reg["usuario"]["nome"] == "ENC" and reg["de"] == "PENDRIVE"
    assert foto(lugar.data / "MAN_B_0002") == foto(pendrive / "data" / "MAN_B_0002")
    assert foto(lugar.substituidos / reg["id"] / "MAN_B_0002") == antes
    assert not (lugar.preparo / reg["id"]).exists()
    # a busca e a leitura já veem a revisão nova
    assert "Documento da revisão nova" in cli.get("/manuais/manual/MAN_B_0002/CHAPTER_05").text
    assert cli.get(f"/manuais/arquivo/{NOVO}/CHAPTER_01/NOVO_01-00-00.PDF").status_code == 200

    tela = cli.get("/manuais/atualizar").text
    assert "Voltar a esta revisão" in tela and f"Retirar {NOVO} do acervo" in tela
    volta = {"pasta": "MAN_B_0002", "guardado": reg["id"]}
    r = cli.post(API + "acervo/voltar", json=volta)
    assert r.status_code == 202
    desfeito = atualizacao.ler(lugar, r.json()["id"])
    assert desfeito["estado"] == "concluida"
    assert foto(lugar.data / "MAN_B_0002") == antes
    assert "Documento da revisão nova" not in cli.get("/manuais/manual/MAN_B_0002/CHAPTER_05").text
    # a revisão nova ficou guardada: dá para refazer
    assert [(g["id"], g["pasta"]) for g in atualizacao.guardados(lugar)] == [
        (desfeito["id"], "MAN_B_0002")
    ]
    assert cli.post(API + "acervo/voltar", json=volta).status_code == 404

    assert cli.post(API + "acervo/retirar", json={"pasta": NOVO}).status_code == 202
    assert not (lugar.data / NOVO).exists()
    assert NOVO not in cli.get("/manuais").text


def test_data_dos_arquivos_e_preservada(cli, lugar, pendrive):
    pdf = pendrive / "data" / f.SEM_TIPO / "PASTA" / "OUTRO.PDF"
    os.utime(pdf, (1500000000, 1500000000))
    atualizar(cli, lugar, pendrive, [f.SEM_TIPO])
    assert (lugar.data / f.SEM_TIPO / "PASTA" / "OUTRO.PDF").stat().st_mtime == 1500000000


def test_o_que_nao_veio_ou_nao_foi_marcado_fica(cli, lugar, pendrive):
    outros = {p: foto(lugar.data / p) for p in ("MAN_A_0001", f.CMM, f.BOLETINS)}
    atualizar(cli, lugar, pendrive, ["MAN_B_0002"])
    assert {p: foto(lugar.data / p) for p in outros} == outros
    assert (lugar.data / f.AVULSO).exists()


def test_revisao_declarada_fora_da_pasta_acompanha_o_manual(cli, lugar, tmp_path):
    d = tmp_path / "CD" / "data"
    shutil.copytree(lugar.data / f.BOLETINS, d / f.BOLETINS)
    f.criar_pdf(d / f.BOLETINS / "BS" / "BS_002.PDF", 1, "Boletim 2")
    f._version(d / "version", f.BOLETINS, "N/A", "04/30/2021")
    assert comparar(cli, d.parent)[f.BOLETINS]["situacao"] == "mais_recente"
    txt = lugar.data / "version" / f"{f.BOLETINS}.txt"
    antes = txt.read_bytes()
    reg = atualizar(cli, lugar, d.parent, [f.BOLETINS])
    assert b"04/30/2021" in txt.read_bytes()
    cli.post(API + "acervo/voltar", json={"pasta": f.BOLETINS, "guardado": reg["id"]})
    assert txt.read_bytes() == antes


def test_xml_da_raiz_incompleto_nao_apaga_nomes(cli, lugar, pendrive):
    tipos = {"NOVO": ("1", "0005", "Manual novo"), "MAN_B": ("7", "0002", "Outro nome")}
    f.xml_da_raiz(pendrive / "data", tipos)
    antes = (lugar.data / "manual_details.xml").read_bytes()
    reg = atualizar(cli, lugar, pendrive, [NOVO])
    assert (lugar.data / "manual_details.xml").read_bytes() == antes
    assert "Os nomes e as categorias dos manuais foram mantidos." in reg["avisos"]


def test_xml_da_raiz_completo_substitui_e_guarda_o_antigo(cli, lugar, pendrive):
    antes = (lugar.data / "manual_details.xml").read_bytes()
    f.xml_da_raiz(pendrive / "data", {
        "MAN_A": ("1", "0001", "Manual sintético A"), "MAN_B": ("7", "0002", "Manual sintético B"),
        "CMM_Y": ("3", "0003", "Componente"), "BS_Z": ("4", "0000", "Boletins"),
        "NOVO": ("1", "0005", "Manual recém-chegado"),
    })  # fmt: skip
    reg = atualizar(cli, lugar, pendrive, [NOVO])
    assert "Manual recém-chegado" in cli.get("/manuais").text
    guardado = lugar.substituidos / reg["id"] / "_raiz" / "manual_details.xml"
    assert guardado.read_bytes() == antes


# ----------------------------------------------------------------------------- conferência


def test_md5_errado_nao_entra_e_os_outros_entram(cli, lugar, pendrive):
    antes = foto(lugar.data / "MAN_B_0002")

    def estragar(caminho, dados):
        return dados[:-1] + b"X" if caminho.endswith("DOC_B9.PDF") else dados

    reg = atualizar(cli, lugar, pendrive, ["MAN_B_0002", NOVO], trocar=estragar)
    assert reg["novos"] == [NOVO] and reg["substituidos"] == []
    assert reg["falhas"][0][0] == "MAN_B_0002" and "MD5" in reg["falhas"][0][1]
    assert foto(lugar.data / "MAN_B_0002") == antes
    assert "Com falhas" in cli.get("/manuais/atualizar").text


def test_md5_errado_igual_ao_do_acervo_passa_com_aviso(cli, lugar, pendrive):
    shutil.copy2((lugar.data / f.DOC_B2).with_suffix(".xml"), (pendrive / "data" / f.DOC_B2).with_suffix(".xml"))
    reg = atualizar(cli, lugar, pendrive, ["MAN_B_0002"])
    assert reg["substituidos"] == ["MAN_B_0002"]
    assert any("defeito conhecido" in a for a in reg["avisos"])


def test_arquivo_que_nao_e_pdf_nao_entra(cli, lugar, pendrive):
    (pendrive / "data" / NOVO / "CHAPTER_01" / "FALSO.PDF").write_bytes(b"MZ programa")
    reg = atualizar(cli, lugar, pendrive, [NOVO])
    assert reg["estado"] == "erro" and "não é um PDF" in reg["falhas"][0][1]
    assert not (lugar.data / NOVO).exists()


# ----------------------------------------------------------------------------- envio


def test_arquivo_em_pedacos_repetidos_chega_inteiro(cli, lugar, pendrive):
    envio = iniciar(cli, pendrive, [NOVO]).json()
    arquivos = listar(pendrive)
    for i in envio["arquivos"]:
        dados = arquivos[i][1].read_bytes()
        meio = len(dados) // 2
        for inicio, parte in ((0, dados[:meio]), (0, dados[:meio]), (meio, dados[meio:])):
            r = mandar(cli, envio["id"], i, inicio, parte)
    assert r.json()["feitos"] == r.json()["total"]
    cli.post(f"{API}atualizacao/{envio['id']}/concluir")
    assert foto(lugar.data / NOVO) == foto(pendrive / "data" / NOVO)


def test_pedacos_fora_do_lugar_sao_recusados(cli, pendrive):
    envio = iniciar(cli, pendrive, [NOVO]).json()
    i = envio["arquivos"][0]
    tamanho = listar(pendrive)[i][1].stat().st_size
    assert mandar(cli, envio["id"], i, 5, b"x").status_code == 422  # deixaria um buraco
    assert mandar(cli, envio["id"], i, 0, b"x" * (tamanho + 1)).status_code == 422
    assert mandar(cli, envio["id"], 99999, 0, b"x").status_code == 422
    assert mandar(cli, "../../acervo", i, 0, b"x").status_code == 404
    assert mandar(cli, "20260101-000000-000000", i, 0, b"x").status_code == 404
    errado = cli.post(
        f"{API}atualizacao/{envio['id']}/partes",
        files={"dados": ("lote", b"xyz")}, data={"pedacos": f"[[{i}, 0, 2]]"},
    )  # fmt: skip
    assert errado.status_code == 422


def test_concluir_antes_de_chegar_tudo_e_recusado(cli, lugar, pendrive):
    envio = iniciar(cli, pendrive, [NOVO]).json()
    r = cli.post(f"{API}atualizacao/{envio['id']}/concluir")
    assert r.status_code == 422 and "Faltam arquivos" in r.json()["detail"]
    assert cli.post(f"{API}atualizacao/{envio['id']}/cancelar").json()["estado"] == "cancelada"
    assert not lugar.preparo.exists() or not list(lugar.preparo.iterdir())
    assert mandar(cli, envio["id"], envio["arquivos"][0], 0, b"x").status_code == 409


def test_uma_operacao_por_vez(cli, lugar, pendrive):
    envio = iniciar(cli, pendrive, [NOVO]).json()
    assert cli.get(API + "atualizacao").json()["em_curso"]["id"] == envio["id"]
    assert iniciar(cli, pendrive, [NOVO]).status_code == 409
    assert cli.post(API + "acervo/verificar").status_code == 409
    assert cli.post(API + "acervo/retirar", json={"pasta": "MAN_A_0001"}).status_code == 409
    # quem abre a tela vê a operação e pode cancelar o envio
    assert f'{envio["id"]}' in cli.get("/manuais/atualizar").text


def test_envio_abandonado_nao_trava_o_acervo(cli, lugar, pendrive):
    velho = iniciar(cli, pendrive, [NOVO]).json()["id"]
    arquivo = lugar.registros / f"{velho}.json"
    reg = json.loads(arquivo.read_text("utf-8"))
    reg["atualizado_em"] = "2026-01-01T00:00:00+00:00"
    arquivo.write_text(json.dumps(reg), "utf-8")
    assert iniciar(cli, pendrive, [NOVO]).status_code == 201
    assert atualizacao.ler(lugar, velho)["estado"] == "cancelada"
    assert not (lugar.preparo / velho).exists()


def test_sem_espaco_nada_comeca(cli, lugar, pendrive, monkeypatch):
    monkeypatch.setattr(atualizacao, "_livre", lambda _lugar: 1024)
    r = iniciar(cli, pendrive, [NOVO])
    assert r.status_code == 422 and "Espaço livre insuficiente" in r.json()["detail"]
    assert atualizacao.historico(lugar) == []


def test_escolha_vazia_ou_desconhecida(cli, pendrive):
    assert iniciar(cli, pendrive, []).status_code == 422
    assert iniciar(cli, pendrive, ["NAO_TEM"]).status_code == 422


# ----------------------------------------------------------------------------- interrupções


def _parar_no_meio(lugar, pasta, *, apos_tirar: bool) -> str:
    """Estado deixado por uma queda durante a troca de `pasta`."""
    reg = atualizacao._abrir(lugar, "atualizar", EU, manuais=[{"pasta": pasta}])
    reg.update(estado="conferindo", manual=pasta, troca=pasta)
    reg["atualizado_em"] = "x"
    atualizacao.gravar(lugar, reg)
    if apos_tirar:
        atualizacao._mover(lugar.data / pasta, lugar.substituidos / reg["id"] / pasta)
    return reg["id"]


def test_queda_entre_tirar_e_por_devolve_o_manual_antigo(lugar):
    antes = foto(lugar.data / "MAN_B_0002")
    id_ = _parar_no_meio(lugar, "MAN_B_0002", apos_tirar=True)
    assert not (lugar.data / "MAN_B_0002").exists()
    atualizacao.recuperar_na_partida(lugar, na_hora)
    assert foto(lugar.data / "MAN_B_0002") == antes
    reg = atualizacao.ler(lugar, id_)
    assert reg["estado"] == "erro" and "interrompida" in reg["falhas"][0][1]
    ultima = atualizacao.historico(lugar, 1)[0]
    assert (ultima["tipo"], ultima["estado"]) == ("verificar", "concluida")
    # uma segunda partida não acha nada a fazer
    atualizacao.recuperar_na_partida(lugar, na_hora)
    assert atualizacao.historico(lugar, 1)[0]["id"] == ultima["id"]


def test_a_tela_tambem_recupera_sem_reiniciar_o_servidor(cli, lugar):
    _parar_no_meio(lugar, "MAN_B_0002", apos_tirar=True)
    assert cli.get(API + "atualizacao").json()["em_curso"] is None
    assert (lugar.data / "MAN_B_0002").is_dir()


def test_operacao_viva_nao_e_tomada_por_abandonada(lugar):
    id_ = _parar_no_meio(lugar, "MAN_B_0002", apos_tirar=False)
    with lugar.trava:  # o processo dela ainda roda
        assert atualizacao.em_curso(lugar)["id"] == id_
        atualizacao.recuperar_na_partida(lugar, na_hora)
        assert atualizacao.ler(lugar, id_)["estado"] == "conferindo"


def test_falha_ao_por_o_novo_devolve_o_antigo(cli, lugar, pendrive, monkeypatch):
    antes = foto(lugar.data / "MAN_B_0002")
    mover = atualizacao._mover

    def falhar(de, para):
        if "preparo" in de.parts and para.name == "MAN_B_0002":
            raise OSError(5, "erro de disco")
        mover(de, para)

    monkeypatch.setattr(atualizacao, "_mover", falhar)
    reg = atualizar(cli, lugar, pendrive, ["MAN_B_0002"])
    assert reg["estado"] == "erro" and reg["falhas"] == [["MAN_B_0002", "erro de disco"]]
    assert foto(lugar.data / "MAN_B_0002") == antes


@pytest.mark.skipif(os.name != "nt", reason="só o Windows impede mover uma pasta em uso")
def test_manual_aberto_em_outro_programa(cli, lugar, pendrive, monkeypatch):
    monkeypatch.setattr(atualizacao, "INSISTIR", 0.5)
    antes = foto(lugar.data / "MAN_B_0002")
    with open(lugar.data / f.DOC_B, "rb"):
        reg = atualizar(cli, lugar, pendrive, ["MAN_B_0002"])
    assert "aberto em outro programa" in reg["falhas"][0][1]
    assert foto(lugar.data / "MAN_B_0002") == antes


# ----------------------------------------------------------------------------- guardados


def test_apagar_uma_revisao_guardada(cli, lugar, pendrive):
    reg = atualizar(cli, lugar, pendrive, ["MAN_B_0002"])
    fora = {"guardado": reg["id"], "pasta": "../../acervo/MAN_A_0001"}
    assert cli.delete(API + "guardados", params=fora).status_code == 404
    assert cli.delete(API + "guardados", params={"guardado": "..", "pasta": "acervo"}).status_code == 404
    certo = {"guardado": reg["id"], "pasta": "MAN_B_0002"}
    assert cli.delete(API + "guardados", params=certo).status_code == 204
    assert atualizacao.guardados(lugar) == [] and (lugar.data / "MAN_A_0001").is_dir()


@pytest.mark.parametrize("pasta", ["../indice", "NAO_TEM", ".", "version"])
def test_retirar_so_manuais_do_acervo(cli, lugar, pasta):
    assert cli.post(API + "acervo/retirar", json={"pasta": pasta}).status_code == 404
    assert (lugar.index / indice.ARQUIVO).exists()


# ----------------------------------------------------------------------------- acervo


def test_verificar_ve_o_que_mudou_na_pasta(cli, lugar):
    f.criar_pdf(lugar.data / "MAN_A_0001" / "CHAPTER_01" / "NA_MAO.PDF", 1, "Posto a mao")
    assert cli.post(API + "acervo/verificar").status_code == 202
    assert atualizacao.historico(lugar, 1)[0]["leitura"]["novos"] == 1
    assert "NA_MAO" in cli.get("/manuais/manual/MAN_A_0001/CHAPTER_01").text
    assert "elat" in cli.get("/manuais/atualizar/relatorio").text


@pytest.mark.parametrize("inteiro", [True, False], ids=["arquivo todo", "só o meio"])
def test_indice_danificado_avisa_e_se_refaz(cli, lugar, inteiro):
    """LC-86: nada de erro 500; "Verificar acervo" conserta."""
    arquivo = lugar.index / "catalog.db"
    with contextlib.closing(sqlite3.connect(arquivo)) as con:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    bruto = arquivo.read_bytes()
    lixo = b"lixo" * (len(bruto) // 4)
    arquivo.write_bytes(lixo if inteiro else bruto[:4096] + lixo[4096:])

    r = cli.get("/manuais")
    assert r.status_code == 503 and "Verificar acervo" in r.text
    r = cli.get("/manuais/api/busca", params={"q": "sangria"})
    assert r.status_code == 503 and "danificado" in r.json()["detail"]
    r = cli.get("/manuais/atualizar")
    assert r.status_code == 200 and "está danificado" in r.text

    assert cli.post(API + "acervo/verificar").status_code == 202
    assert "MAN_A_0001" in cli.get("/manuais").text
    assert "está danificado" not in cli.get("/manuais/atualizar").text


def test_primeiro_envio_com_o_acervo_vazio(abrir_telas, pendrive, tmp_path):
    from app.bootstrap.main import app
    from app.modules.manuais.router_atualizacao import obter_disparo

    vazio = Lugar.de(tmp_path / "novo" / "acervo", tmp_path / "novo" / "indice")
    cli = abrir_telas(vazio.data, vazio.index)
    cli.entrar("ADM")
    app.dependency_overrides[obter_disparo] = lambda: na_hora
    try:
        assert cli.get("/manuais/atualizar").status_code == 200
        assert {m["situacao"] for m in comparar(cli, pendrive).values()} == {"novo"}
        assert atualizar(cli, vazio, pendrive, [NOVO])["estado"] == "concluida"
        assert "Manual sintético" in cli.get("/manuais").text or NOVO in cli.get("/manuais").text
    finally:
        app.dependency_overrides.pop(obter_disparo, None)


def test_andamento_para_todos(cli, lugar):
    cli.entrar("ANA")
    assert cli.get(API + "andamento").json() is None
    con = indice.conectar(lugar.index)
    with con:
        con.execute("UPDATE documentos SET indexado = 0 WHERE id = (SELECT MIN(id) FROM documentos)")
    con.close()
    r = cli.get(API + "andamento").json()
    assert r["total"] - r["indexados"] == 1
    assert "data-andamento" in cli.get("/manuais").text


def test_copiar_sem_r2_configurado(cli):
    assert cli.post(API + "acervo/copiar").status_code == 409
    assert "Copiar para o R2" not in cli.get("/manuais/atualizar").text


# ----------------------------------------------------------------------------- outro processo


def test_a_operacao_roda_num_processo_a_parte(lugar):
    reg = atualizacao.pedir(lugar, "retirar", EU, atualizacao.disparar_processo, pasta=f.CMM)
    fim = time.time() + 60
    while atualizacao.ler(lugar, reg["id"])["estado"] not in atualizacao.FIM:
        saida = lugar.registros / f"{reg['id']}.log"
        assert time.time() < fim, saida.read_text("utf-8")
        time.sleep(0.2)
    pronto = atualizacao.ler(lugar, reg["id"])
    assert pronto["estado"] == "concluida" and pronto["retirados"] == [f.CMM]


def test_a_trava_vale_entre_processos(lugar):
    codigo = (
        "import sys; from pathlib import Path;"
        "from app.modules.manuais import varredura;"
        "t = varredura._trava(Path(sys.argv[1])); print(t.acquire(blocking=False), flush=True);"
        "sys.stdin.read()"
    )
    outro = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", codigo, str(lugar.index)],
        cwd=RAIZ, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
    )  # fmt: skip
    try:
        assert outro.stdout.readline().strip() == "True"
        with pytest.raises(varredura.VarreduraEmCurso):
            varredura.varrer(lugar.data, lugar.index)
        outro.kill()  # morreu com a trava na mão: o sistema a solta
        outro.wait(10)
        assert varredura._trava(lugar.index).acquire(timeout=5)
        varredura._trava(lugar.index).release()
    finally:
        outro.kill()
        outro.communicate()
