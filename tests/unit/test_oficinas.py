"""Cadastro de oficinas, acesso na conta e escopo de cada pessoa (ADR-007)."""

import pytest
from sqlalchemy import select, update

from app.bootstrap.dependencies import carregar_escopo
from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import UsuarioConsulta, UsuarioOficina
from app.modules.inspecoes.models import Inspecao, InspecaoOficina
from app.shared.core.enums import Janela, StatusAeronave
from app.shared.core.escopo import Escopo
from app.shared.core.exceptions import ConflitoNegocioError, EntidadeNaoEncontradaError, PermissaoNegadaError
from app.shared.core.tempo import agora_utc
from scripts.seed.seed_sistemas_ata import SISTEMAS_ATA

AS_DUAS = ("ELT", "ELE")
CONTA = {"nome": "Sgt Ana Souza", "posto": "Sgt", "especialidade": "BEI", "funcao": "MANTENEDOR", "password": "senha-1"}


async def _vinculos(db, usuario_id):
    oficinas = await db.scalars(select(UsuarioOficina.oficina).where(UsuarioOficina.usuario_id == usuario_id))
    consultas = await db.execute(
        select(UsuarioConsulta.oficina, UsuarioConsulta.janela).where(UsuarioConsulta.usuario_id == usuario_id)
    )
    return set(oficinas), {tuple(c) for c in consultas}


# ------------------------------------------------------------------ #
#  Escopo
# ------------------------------------------------------------------ #

def test_escopo_separa_atuar_de_so_consultar():
    e = Escopo.montar(AS_DUAS, atua=["ELT"], consultas=[("ELE", "PANES")])
    assert e.permitidas(Janela.PANES) == AS_DUAS
    assert e.permitidas(Janela.VENCIMENTOS) == ("ELT",)
    e.exigir_atuacao(Janela.PANES, ["ELT"], "Pane não encontrada.")
    e.exigir_visao(Janela.PANES, ["ELE"], "Pane não encontrada.")
    with pytest.raises(PermissaoNegadaError):
        e.exigir_atuacao(Janela.PANES, ["ELE"], "Pane não encontrada.")
    with pytest.raises(EntidadeNaoEncontradaError, match="Item não encontrado"):
        e.exigir_atuacao(Janela.INVENTARIO, ["ELE"], "Item não encontrado.")


def test_registro_das_duas_basta_uma_oficina():
    e = Escopo.montar(AS_DUAS, atua=["ELE"])
    assert e.pode_ver(Janela.PANES, "ELT", "ELE") and e.pode_atuar("ELT", "ELE")
    assert not e.pode_ver(Janela.PANES, "ELT") and not e.pode_ver(Janela.PANES, None)


def test_seletor_so_estreita():
    e = Escopo.montar(AS_DUAS, atua=["ELT"], selecionadas=["ELE"])
    assert e.visiveis(Janela.PANES) == ()
    e = Escopo.montar(AS_DUAS, atua=AS_DUAS, selecionadas=["ELE"])
    assert e.visiveis(Janela.PANES) == ("ELE",) and e.atuacao_visivel == ("ELE",)
    # Um registro da outra oficina continua abrindo pelo endereço.
    e.exigir_visao(Janela.PANES, ["ELT"], "Pane não encontrada.")
    for tudo in ([], [""], ["ELE", "ELT"]):
        assert Escopo.montar(AS_DUAS, atua=AS_DUAS, selecionadas=tudo).visiveis(Janela.PANES) == AS_DUAS
    tres = Escopo.montar(["ELT", "ELE", "BMT"], atua=["ELT", "ELE", "BMT"], selecionadas=["BMT", "ELT"])
    assert tres.visiveis(Janela.PANES) == tres.atuacao_visivel == ("ELT", "BMT")
    # Marcar uma oficina que a pessoa não vê não a mostra.
    assert Escopo.montar(AS_DUAS, atua=["ELT"], selecionadas=AS_DUAS).visiveis(Janela.PANES) == ("ELT",)


def test_oficina_inativa_nao_aparece_nem_para_o_administrador():
    e = Escopo.montar(("ELT",), administrador=True, consultas=[("ELE", "PANES")])
    assert e.atua == ("ELT",) and e.permitidas(Janela.PANES) == ("ELT",)
    assert Escopo.montar(("ELT",), atua=["ELE"]).permitidas(Janela.PANES) == ()


def test_oficina_do_registro_nunca_e_assumida():
    uma = Escopo.montar(AS_DUAS, atua=["ELE"])
    assert uma.oficina_do_registro(None) == "ELE"
    with pytest.raises(PermissaoNegadaError):
        uma.oficina_do_registro("ELT")
    with pytest.raises(ConflitoNegocioError, match="Informe a oficina"):
        Escopo.montar(AS_DUAS, atua=AS_DUAS).oficina_do_registro(None)
    with pytest.raises(PermissaoNegadaError):
        Escopo.montar(AS_DUAS).oficina_do_registro(None)


async def test_escopo_lido_do_cadastro_do_momento(db, criar_conta, bei_ativa):
    conta = (await criar_conta("INSPETOR", ("ELT",), (("ELE", "PEDIDOS"),)))["usuario"]
    escopo = await carregar_escopo(db, conta, ["ELE"])
    assert escopo == Escopo(AS_DUAS, ("ELT",), frozenset({("ELE", Janela.PEDIDOS)}), frozenset({"ELE"}))
    admin = (await criar_conta("ADMINISTRADOR"))["usuario"]
    assert (await carregar_escopo(db, admin)).atua == AS_DUAS


# ------------------------------------------------------------------ #
#  Cadastro de oficinas
# ------------------------------------------------------------------ #

async def test_so_o_administrador_ativa(client, criar_conta):
    admin, mant = await criar_conta("ADMINISTRADOR"), await criar_conta()
    bet = {"sigla": "ELT", "nome": "Eletrônica", "ativa": True}
    assert (await client.get("/oficinas/", headers=mant["headers"])).json() == [bet]
    assert (await client.get("/oficinas/?todas=true", headers=mant["headers"])).status_code == 403
    assert (await client.put("/oficinas/ELE", json={"ativa": True}, headers=mant["headers"])).status_code == 403

    # Desativar a única ativa deixaria o sistema sem nada para mostrar.
    assert (await client.put("/oficinas/ELT", json={"ativa": False}, headers=admin["headers"])).status_code == 409
    assert (await client.put("/oficinas/XYZ", json={"ativa": True}, headers=admin["headers"])).status_code == 404
    r = await client.put("/oficinas/ELE", json={"ativa": True}, headers=admin["headers"])
    assert r.status_code == 200 and r.json() == {"sigla": "ELE", "nome": "Elétrica", "ativa": True}
    assert [o["sigla"] for o in (await client.get("/oficinas/", headers=mant["headers"])).json()] == ["ELT", "ELE"]
    assert (await client.put("/oficinas/ELT", json={"ativa": False}, headers=admin["headers"])).status_code == 200


async def test_nao_desativa_oficina_com_inspecao_por_finalizar(client, db, criar_conta, bei_ativa):
    """Desativada, ela sairia da conta: a outra encerraria a inspeção sozinha e liberaria a aeronave."""
    admin = await criar_conta("ADMINISTRADOR")
    anv = Aeronave(serial_number="SN-DES", matricula="5999", modelo="A-29", status=StatusAeronave.INSPECAO)
    db.add(anv)
    await db.flush()
    db.add(Inspecao(aeronave_id=anv.id, aberto_por_id=admin["usuario"].id, vinculos_oficina=[
        InspecaoOficina(oficina="ELT", finalizada_em=agora_utc()), InspecaoOficina(oficina="ELE")]))
    await db.commit()
    r = await client.put("/oficinas/ELE", json={"ativa": False}, headers=admin["headers"])
    assert r.status_code == 409 and "5999" in r.json()["detail"]
    await db.execute(update(InspecaoOficina).values(finalizada_em=agora_utc()))
    await db.commit()
    assert (await client.put("/oficinas/ELE", json={"ativa": False}, headers=admin["headers"])).status_code == 200


# ------------------------------------------------------------------ #
#  Contas
# ------------------------------------------------------------------ #

async def test_conta_nova_com_uma_so_oficina_ativa(client, db, criar_conta):
    admin = await criar_conta("ADMINISTRADOR")
    r = await client.post("/auth/usuarios", json={**CONTA, "username": "ana.1"}, headers=admin["headers"])
    assert r.status_code == 201 and r.json()["oficinas"] == ["ELT"] and r.json()["consultas"] == []


async def test_conta_nova_com_as_duas_precisa_dizer_a_oficina(client, db, criar_conta, bei_ativa):
    admin = await criar_conta("ADMINISTRADOR")
    r = await client.post("/auth/usuarios", json={**CONTA, "username": "ana.2"}, headers=admin["headers"])
    assert r.status_code == 409 and "oficina" in r.json()["detail"]
    for oficinas, codigo in ((["XYZ"], 404), ([], 422)):
        corpo = {**CONTA, "username": "ana.2", "oficinas": oficinas}
        assert (await client.post("/auth/usuarios", json=corpo, headers=admin["headers"])).status_code == codigo

    corpo = {**CONTA, "username": "ana.2", "oficinas": ["ELE"], "consultas": [
        {"oficina": "ELT", "janela": "PANES"}, {"oficina": "ELT", "janela": "PANES"},
        {"oficina": "ELE", "janela": "PANES"},  # atua nela: não há o que liberar
    ]}
    r = await client.post("/auth/usuarios", json=corpo, headers=admin["headers"])
    assert r.status_code == 201, r.text
    assert r.json()["oficinas"] == ["ELE"] and r.json()["consultas"] == [{"oficina": "ELT", "janela": "PANES"}]


async def test_editar_acesso_vale_na_hora(client, db, criar_conta, bei_ativa):
    admin, conta = await criar_conta("ADMINISTRADOR"), await criar_conta("MANTENEDOR", ("ELT",), (("ELE", "PANES"),))
    url = f"/auth/usuarios/{conta['usuario'].id}"
    assert (await client.put(url, json={"oficinas": ["ELE"]}, headers=conta["headers"])).status_code == 403

    # Campo ausente não muda nada; passar a atuar na oficina dispensa a consulta dela.
    assert (await client.put(url, json={"ramal": "10"}, headers=admin["headers"])).json()["consultas"]
    r = await client.put(url, json={"oficinas": ["ELT", "ELE"]}, headers=admin["headers"])
    assert r.json()["oficinas"] == ["ELT", "ELE"] and r.json()["consultas"] == []
    assert (await client.get("/auth/me", headers=conta["headers"])).json()["oficinas"] == ["ELT", "ELE"]

    corpo = {"oficinas": ["ELE"], "consultas": [{"oficina": "ELT", "janela": "VENCIMENTOS"}]}
    await client.put(url, json=corpo, headers=admin["headers"])
    assert await _vinculos(db, conta["usuario"].id) == ({"ELE"}, {("ELT", "VENCIMENTOS")})
    for nulo in ({"oficinas": None}, {"consultas": None}, {"oficinas": []}):
        assert (await client.put(url, json=nulo, headers=admin["headers"])).status_code == 422


async def test_vinculo_com_oficina_inativa_e_mantido(client, db, criar_conta):
    """A tela não mostra a oficina inativa. Salvar a conta não pode apagar o vínculo com ela."""
    admin, conta = await criar_conta("ADMINISTRADOR"), await criar_conta("ENCARREGADO", AS_DUAS)
    url = f"/auth/usuarios/{conta['usuario'].id}"
    r = await client.put(url, json={"oficinas": ["ELT"], "consultas": []}, headers=admin["headers"])
    assert r.json()["oficinas"] == ["ELT"]
    assert (await _vinculos(db, conta["usuario"].id))[0] == set(AS_DUAS)


async def test_ultimo_administrador_recusado_nao_muda_o_acesso(client, db, criar_conta, bei_ativa):
    admin = await criar_conta("ADMINISTRADOR")
    url = f"/auth/usuarios/{admin['usuario'].id}"
    id_ = admin["usuario"].id
    r = await client.put(url, json={"funcao": "MANTENEDOR", "oficinas": ["ELE"]}, headers=admin["headers"])
    assert r.status_code == 409
    assert (await _vinculos(db, id_))[0] == {"ELT"}


async def test_sessao_traz_o_que_a_tela_precisa(client, criar_conta, bei_ativa):
    ativas = [{"sigla": "ELT", "nome": "Eletrônica", "ativa": True}, {"sigla": "ELE", "nome": "Elétrica", "ativa": True}]
    mant = await criar_conta("MANTENEDOR", ("ELE",), (("ELT", "PANES"),))
    eu = (await client.get("/auth/me", headers=mant["headers"])).json()
    assert (eu["oficinas"], eu["consultas"]) == (["ELE"], [{"oficina": "ELT", "janela": "PANES"}])
    assert eu["oficinas_ativas"] == ativas
    admin = await criar_conta("ADMINISTRADOR")
    assert (await client.get("/auth/me", headers=admin["headers"])).json()["oficinas"] == ["ELT", "ELE"]
    # O Efetivo é aberto a todos, com a oficina de cada um.
    lista = (await client.get("/auth/usuarios", headers=mant["headers"])).json()
    assert {u["id"]: u["oficinas"] for u in lista}[str(mant["usuario"].id)] == ["ELE"]


def test_capitulos_ata_do_amm():
    codigos = [c for c, _ in SISTEMAS_ATA]
    assert len(codigos) == 42 and codigos == sorted(set(codigos)) and codigos[0] == "21" and codigos[-1] == "97"
    assert dict(SISTEMAS_ATA)["94"] == "ARMAMENTO"
