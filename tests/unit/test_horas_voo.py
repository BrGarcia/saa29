"""Horas de voo: lançamento com histórico, por data e com autor (roadmap das oficinas, 3.10 e 3.11)."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.modules.aeronaves.models import Aeronave, AeronaveHoras
from app.shared.core.enums import StatusAeronave
from app.shared.core.tempo import hoje_local

URL = "/aeronaves/horas"
HOJE = hoje_local()


def dia(n: int) -> str:
    return str(HOJE + timedelta(days=n))


@pytest.fixture
async def frota(db) -> dict[str, str]:
    """Matrícula -> id de duas aeronaves em uso e uma inativa."""
    anvs = [
        Aeronave(id=uuid.uuid4(), serial_number=m, matricula=m, modelo="A-29", status=s)
        for m, s in (("H1", StatusAeronave.DISPONIVEL), ("H2", StatusAeronave.ESTOCADA), ("H3", StatusAeronave.INATIVA))
    ]
    db.add_all(anvs)
    await db.commit()
    return {a.matricula: str(a.id) for a in anvs}


@pytest.fixture
def lancar(client, frota):
    async def _lancar(conta, data: str, codigo=201, *, confirmar_menor=False, **horas):
        r = await client.post(URL, headers=conta["headers"], json={
            "data": data, "confirmar_menor": confirmar_menor,
            "lancamentos": [{"aeronave_id": frota[m], "horas": h} for m, h in horas.items()]})
        assert r.status_code == codigo, r.text
        return {x["matricula"]: x["horas"] for x in r.json()} if codigo == 201 else r.json()["detail"]
    return _lancar


async def test_lancamento_atualiza_a_aeronave_e_guarda_o_historico(client, db, criar_conta, frota, lancar):
    enc, mant = await criar_conta("ENCARREGADO"), await criar_conta()
    r = await client.get(URL, headers=mant["headers"])
    assert {x["matricula"]: (x["horas"], x["data"]) for x in r.json()} == {"H1": (None, None), "H2": (None, None)}

    assert await lancar(enc, dia(-3), H1=100.5, H2=80) == {"H1": 100.5, "H2": 80}
    assert await lancar(enc, dia(0), H1=110) == {"H1": 110, "H2": 80}
    historico = (await client.get(f"/aeronaves/{frota['H1']}/horas", headers=mant["headers"])).json()
    assert [(x["horas"], x["data"]) for x in historico] == [(110, dia(0)), (100.5, dia(-3))]
    db.expire_all()
    aeronave = await db.get(Aeronave, uuid.UUID(frota["H1"]))
    assert aeronave.horas_voo_total == 110 and aeronave.horas_atualizadas_em
    assert {x.usuario_id for x in await db.scalars(select(AeronaveHoras))} == {uuid.UUID(enc["id"])}


async def test_numero_menor_pede_confirmacao_e_nada_e_gravado_pela_metade(client, criar_conta, frota, lancar):
    enc = await criar_conta("ENCARREGADO")
    await lancar(enc, dia(-2), H1=100, H2=80)
    recusa = await lancar(enc, dia(-1), 409, H1=105, H2=79)
    assert "H2" in recusa and "H1" not in recusa
    assert {x["matricula"]: x["horas"] for x in (await client.get(URL, headers=enc["headers"])).json()} == {"H1": 100, "H2": 80}
    assert await lancar(enc, dia(-1), H1=105, H2=79, confirmar_menor=True) == {"H1": 105, "H2": 79}


async def test_data_e_aeronave_invalidas(client, criar_conta, frota, lancar):
    enc = await criar_conta("ENCARREGADO")
    await lancar(enc, dia(-1), H1=100)
    assert "já tem leitura" in await lancar(enc, dia(-2), 409, H1=101)
    # No mesmo dia vale a última: serve para corrigir.
    assert await lancar(enc, dia(-1), H1=102) == {"H1": 102, "H2": None}
    for corpo in (
        {"data": dia(1), "lancamentos": [{"aeronave_id": frota["H1"], "horas": 200}]},
        {"data": dia(0), "lancamentos": [{"aeronave_id": frota["H1"], "horas": -1}]},
        {"data": dia(0), "lancamentos": [{"aeronave_id": frota["H1"], "horas": h} for h in (103, 104)]},
        {"data": dia(0), "lancamentos": []},
    ):
        assert (await client.post(URL, json=corpo, headers=enc["headers"])).status_code == 422
    corpo = {"data": dia(0), "lancamentos": [{"aeronave_id": str(uuid.uuid4()), "horas": 1}]}
    assert (await client.post(URL, json=corpo, headers=enc["headers"])).status_code == 404
    assert (await client.get(f"/aeronaves/{uuid.uuid4()}/horas", headers=enc["headers"])).status_code == 404


@pytest.mark.parametrize(("funcao", "codigo"), [("MANTENEDOR", 403), ("INSPETOR", 403), ("ADMINISTRADOR", 201)])
async def test_quem_pode_lancar(criar_conta, lancar, funcao, codigo):
    await lancar(await criar_conta(funcao), dia(0), codigo, H1=1)


async def test_cadastro_da_aeronave_nao_aceita_horas(client, criar_conta, frota):
    """Sem isso existiria número sem histórico. O campo é ignorado, como todo campo desconhecido."""
    admin = await criar_conta("ADMINISTRADOR")
    r = await client.put(f"/aeronaves/{frota['H1']}", json={"horas_voo_total": 500}, headers=admin["headers"])
    assert r.status_code == 200 and r.json()["horas_voo_total"] == 0
