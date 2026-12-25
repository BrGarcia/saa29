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

AS_DUAS = ("BET", "BEI")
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
    e = Escopo.montar(AS_DUAS, atua=["BET"], consultas=[("BEI", "PANES")])
    assert e.permitidas(Janela.PANES) == AS_DUAS
    assert e.permitidas(Janela.VENCIMENTOS) == ("BET",)
    e.exigir_atuacao(Janela.PANES, ["BET"], "Pane não encontrada.")
    e.exigir_visao(Janela.PANES, ["BEI"], "Pane não encontrada.")
    with pytest.raises(PermissaoNegadaError):
        e.exigir_atuacao(Janela.PANES, ["BEI"], "Pane não encontrada.")
    with pytest.raises(EntidadeNaoEncontradaError, match="Item não encontrado"):
        e.exigir_atuacao(Janela.INVENTARIO, ["BEI"], "Item não encontrado.")


def test_registro_das_duas_basta_uma_oficina():
    e = Escopo.montar(AS_DUAS, atua=["BEI"])
    assert e.pode_ver(Janela.PANES, "BET", "BEI") and e.pode_atuar("BET", "BEI")
    assert not e.pode_ver(Janela.PANES, "BET") and not e.pode_ver(Janela.PANES, None)


def test_seletor_so_estreita():
    e = Escopo.montar(AS_DUAS, atua=["BET"], selecionadas=["BEI"])
    assert e.visiveis(Janela.PANES) == ()
    e = Escopo.montar(AS_DUAS, atua=AS_DUAS, selecionadas=["BEI"])
    assert e.visiveis(Janela.PANES) == ("BEI",) and e.atuacao_visivel == ("BEI",)
    # Um registro da outra oficina continua abrindo pelo endereço.
    e.exigir_visao(Janela.PANES, ["BET"], "Pane não encontrada.")
    for tudo in ([], [""], ["BEI", "BET"]):
        assert Escopo.montar(AS_DUAS, atua=AS_DUAS, selecionadas=tudo).visiveis(Janela.PANES) == AS_DUAS
    tres = Escopo.montar(["BET", "BEI", "BMT"], atua=["BET", "BEI", "BMT"], selecionadas=["BMT", "BET"])
    assert tres.visiveis(Janela.PANES) == tres.atuacao_visivel == ("BET", "BMT")
    # Marcar uma oficina que a pessoa não vê não a mostra.
    assert Escopo.montar(AS_DUAS, atua=["BET"], selecionadas=AS_DUAS).visiveis(Janela.PANES) == ("BET",)


def test_oficina_inativa_nao_aparece_nem_para_o_administrador():
    e = Escopo.montar(("BET",), administrador=True, consultas=[("BEI", "PANES")])
    assert e.atua == ("BET",) and e.permitidas(Janela.PANES) == ("BET",)
    assert Escopo.montar(("BET",), atua=["BEI"]).permitidas(Janela.PANES) == ()


def test_oficina_do_registro_nunca_e_assumida():
    uma = Escopo.montar(AS_DUAS, atua=["BEI"])
    assert uma.oficina_do_registro(None) == "BEI"
    with pytest.raises(PermissaoNegadaError):
        uma.oficina_do_registro("BET")
    with pytest.raises(ConflitoNegocioError, match="Informe a oficina"):
        Escopo.montar(AS_DUAS, atua=AS_DUAS).oficina_do_registro(None)
    with pytest.raises(PermissaoNegadaError):
        Escopo.montar(AS_DUAS).oficina_do_registro(None)


async def test_escopo_lido_do_cadastro_do_momento(db, criar_conta, bei_ativa):
    conta = (await criar_conta("INSPETOR", ("BET",), (("BEI", "PEDIDOS"),)))["usuario"]
    escopo = await carregar_escopo(db, conta, ["BEI"])
    assert escopo == Escopo(AS_DUAS, ("BET",), frozenset({("BEI", Janela.PEDIDOS)}), frozenset({"BEI"}))
    admin = (await criar_conta("ADMINISTRADOR"))["usuario"]
    assert (await carregar_escopo(db, admin)).atua == AS_DUAS


# ------------------------------------------------------------------ #
#  Cadastro de oficinas
# ------------------------------------------------------------------ #

async def test_so_o_administrador_ativa(client, criar_conta):
    admin, mant = await criar_conta("ADMINISTRADOR"), await criar_conta()
    bet = {"sigla": "BET", "nome": "Eletrônica", "ativa": True}
    assert (await client.get("/oficinas/", headers=mant["headers"])).json() == [bet]
    assert (await client.get("/oficinas/?todas=true", headers=mant["headers"])).status_code == 403
    assert (await client.put("/oficinas/BEI", json={"ativa": True}, headers=mant["headers"])).status_code == 403

    # Desativar a única ativa deixaria o sistema sem nada para mostrar.
    assert (await client.put("/oficinas/BET", json={"ativa": False}, headers=admin["headers"])).status_code == 409
    assert (await client.put("/oficinas/XYZ", json={"ativa": True}, headers=admin["headers"])).status_code == 404
    r = await client.put("/oficinas/BEI", json={"ativa": True}, headers=admin["headers"])
    assert r.status_code == 200 and r.json() == {"sigla": "BEI", "nome": "Elétrica", "ativa": True}
    assert [o["sigla"] for o in (await client.get("/oficinas/", headers=mant["headers"])).json()] == ["BET", "BEI"]
    assert (await client.put("/oficinas/BET", json={"ativa": False}, headers=admin["headers"])).status_code == 200


async def test_nao_desativa_oficina_com_inspecao_por_finalizar(client, db, criar_conta, bei_ativa):
    """Desativada, ela sairia da conta: a outra encerraria a inspeção sozinha e liberaria a aeronave."""
    admin = await criar_conta("ADMINISTRADOR")
    anv = Aeronave(serial_number="SN-DES", matricula="5999", modelo="A-29", status=StatusAeronave.INSPECAO)
    db.add(anv)
    await db.flush()
    db.add(Inspecao(aeronave_id=anv.id, aberto_por_id=admin["usuario"].id, vinculos_oficina=[
        InspecaoOficina(oficina="BET", finalizada_em=agora_utc()), InspecaoOficina(oficina="BEI")]))
    await db.commit()
    r = await client.put("/oficinas/BEI", json={"ativa": False}, headers=admin["headers"])
    assert r.status_code == 409 and "5999" in r.json()["detail"]
    await db.execute(update(InspecaoOficina).values(finalizada_em=agora_utc()))
    await db.commit()
    assert (await client.put("/oficinas/BEI", json={"ativa": False}, headers=admin["headers"])).status_code == 200


# ------------------------------------------------------------------ #
#  Contas
# ------------------------------------------------------------------ #

async def test_conta_nova_com_uma_so_oficina_ativa(client, db, criar_conta):
    admin = await criar_conta("ADMINISTRADOR")
    r = await client.post("/auth/usuarios", json={**CONTA, "username": "ana.1"}, headers=admin["headers"])
    assert r.status_code == 201 and r.json()["oficinas"] == ["BET"] and r.json()["consultas"] == []


async def test_conta_nova_com_as_duas_precisa_dizer_a_oficina(client, db, criar_conta, bei_ativa):
    admin = await criar_conta("ADMINISTRADOR")
    r = await client.post("/auth/usuarios", json={**CONTA, "username": "ana.2"}, headers=admin["headers"])
    assert r.status_code == 409 and "oficina" in r.json()["detail"]
    for oficinas, codigo in ((["XYZ"], 404), ([], 422)):
        corpo = {**CONTA, "username": "ana.2", "oficinas": oficinas}
        assert (await client.post("/auth/usuarios", json=corpo, headers=admin["headers"])).status_code == codigo

    corpo = {**CONTA, "username": "ana.2", "oficinas": ["BEI"], "consultas": [
        {"oficina": "BET", "janela": "PANES"}, {"oficina": "BET", "janela": "PANES"},
        {"oficina": "BEI", "janela": "PANES"},  # atua nela: não há o que liberar
    ]}
    r = await client.post("/auth/usuarios", json=corpo, headers=admin["headers"])
    assert r.status_code == 201, r.text
    assert r.json()["oficinas"] == ["BEI"] and r.json()["consultas"] == [{"oficina": "BET", "janela": "PANES"}]


async def test_editar_acesso_vale_na_hora(client, db, criar_conta, bei_ativa):
    admin, conta = await criar_conta("ADMINISTRADOR"), await criar_conta("MANTENEDOR", ("BET",), (("BEI", "PANES"),))
    url = f"/auth/usuarios/{conta['usuario'].id}"
    assert (await client.put(url, json={"oficinas": ["BEI"]}, headers=conta["headers"])).status_code == 403

    # Campo ausente não muda nada; passar a atuar na oficina dispensa a consulta dela.
    assert (await client.put(url, json={"ramal": "10"}, headers=admin["headers"])).json()["consultas"]
    r = await client.put(url, json={"oficinas": ["BET", "BEI"]}, headers=admin["headers"])
    assert r.json()["oficinas"] == ["BET", "BEI"] and r.json()["consultas"] == []
    assert (await client.get("/auth/me", headers=conta["headers"])).json()["oficinas"] == ["BET", "BEI"]

    corpo = {"oficinas": ["BEI"], "consultas": [{"oficina": "BET", "janela": "VENCIMENTOS"}]}
    await client.put(url, json=corpo, headers=admin["headers"])
    assert await _vinculos(db, conta["usuario"].id) == ({"BEI"}, {("BET", "VENCIMENTOS")})
    for nulo in ({"oficinas": None}, {"consultas": None}, {"oficinas": []}):
        assert (await client.put(url, json=nulo, headers=admin["headers"])).status_code == 422


async def test_vinculo_com_oficina_inativa_e_mantido(client, db, criar_conta):
    """A tela não mostra a oficina inativa. Salvar a conta não pode apagar o vínculo com ela."""
    admin, conta = await criar_conta("ADMINISTRADOR"), await criar_conta("ENCARREGADO", AS_DUAS)
    url = f"/auth/usuarios/{conta['usuario'].id}"
    r = await client.put(url, json={"oficinas": ["BET"], "consultas": []}, headers=admin["headers"])
    assert r.json()["oficinas"] == ["BET"]
    assert (await _vinculos(db, conta["usuario"].id))[0] == set(AS_DUAS)


async def test_ultimo_administrador_recusado_nao_muda_o_acesso(client, db, criar_conta, bei_ativa):
    admin = await criar_conta("ADMINISTRADOR")
    url = f"/auth/usuarios/{admin['usuario'].id}"
    id_ = admin["usuario"].id
    r = await client.put(url, json={"funcao": "MANTENEDOR", "oficinas": ["BEI"]}, headers=admin["headers"])
    assert r.status_code == 409
    assert (await _vinculos(db, id_))[0] == {"BET"}


async def test_sessao_traz_o_que_a_tela_precisa(client, criar_conta, bei_ativa):
    ativas = [{"sigla": "BET", "nome": "Eletrônica", "ativa": True}, {"sigla": "BEI", "nome": "Elétrica", "ativa": True}]
    mant = await criar_conta("MANTENEDOR", ("BEI",), (("BET", "PANES"),))
    eu = (await client.get("/auth/me", headers=mant["headers"])).json()
    assert (eu["oficinas"], eu["consultas"]) == (["BEI"], [{"oficina": "BET", "janela": "PANES"}])
    assert eu["oficinas_ativas"] == ativas
    admin = await criar_conta("ADMINISTRADOR")
    assert (await client.get("/auth/me", headers=admin["headers"])).json()["oficinas"] == ["BET", "BEI"]
    # O Efetivo é aberto a todos, com a oficina de cada um.
    lista = (await client.get("/auth/usuarios", headers=mant["headers"])).json()
    assert {u["id"]: u["oficinas"] for u in lista}[str(mant["usuario"].id)] == ["BEI"]


def test_capitulos_ata_do_amm():
    codigos = [c for c, _ in SISTEMAS_ATA]
    assert len(codigos) == 42 and codigos == sorted(set(codigos)) and codigos[0] == "21" and codigos[-1] == "97"
    assert dict(SISTEMAS_ATA)["94"] == "ARMAMENTO"
