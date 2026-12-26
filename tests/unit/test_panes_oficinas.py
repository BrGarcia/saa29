"""Panes de duas oficinas: código, acesso, conjunto e mudança de oficina (ADR-007, etapa 2)."""

import asyncio

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.bootstrap.database import Base, _register_sqlite_pragmas
from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.oficinas.models import Oficina
from app.modules.panes import service
from app.modules.panes.models import Pane, SistemaAta
from app.modules.panes.schemas import PaneCreate
from app.shared.core.enums import StatusAeronave
from tests.apoio import ELT, nova_pane

URL = "/panes/"
pytestmark = pytest.mark.usefixtures("bei_ativa")


@pytest.fixture
async def aeronave(db) -> Aeronave:
    a = Aeronave(serial_number="SN-OFI", matricula="OF-01", modelo="A-29", status=StatusAeronave.DISPONIVEL)
    db.add(a)
    await db.commit()
    return a


@pytest.fixture
async def abrir(client, aeronave):
    aeronave_id = str(aeronave.id)

    async def _abrir(conta, codigo=201, **campos) -> dict:
        r = await client.post(URL, json={"aeronave_id": aeronave_id, "descricao": "Falha", **campos},
                              headers=conta["headers"])
        assert r.status_code == codigo, r.text
        return r.json()
    return _abrir


async def _lista(client, conta, **filtros) -> set[str]:
    r = await client.get(URL, params=filtros, headers=conta["headers"])
    assert r.status_code == 200 and r.headers["x-total-count"] == str(len(r.json()))
    return {p["codigo"] for p in r.json()}


async def _passar(client, conta, pane, *oficinas, motivo="Fiação testada, sem defeito", codigo=200):
    r = await client.post(f"{URL}{pane['id']}/oficinas", json={"oficinas": oficinas, "motivo": motivo},
                          headers=conta["headers"])
    assert r.status_code == codigo, r.text
    return r.json()


# ------------------------------------------------------------------ código


async def test_cada_oficina_tem_a_sua_sequencia_por_ano(client, db, criar_conta, abrir, monkeypatch):
    bet, bei = await criar_conta(), await criar_conta(atua=("ELE",))
    enc = await criar_conta("ENCARREGADO")
    ano = service.para_local(service.agora_utc()).strftime("%y")
    primeira = await abrir(bet)
    assert [primeira["codigo"], (await abrir(bei))["codigo"], (await abrir(bet))["codigo"]] == [
        f"001/ELT/{ano}", f"001/ELE/{ano}", f"002/ELT/{ano}"]
    # A excluída não devolve o número.
    assert (await client.delete(f"{URL}{primeira['id']}", headers=enc["headers"])).status_code == 204
    assert (await abrir(bet))["codigo"] == f"003/ELT/{ano}"

    # Depois da 999 o número cresce, e outro ano recomeça.
    db.add(nova_pane(aeronave_id=(await db.scalar(select(Aeronave.id))), criado_por_id=bet["usuario"].id))
    (await db.scalar(select(Pane).where(Pane.codigo == f"003/ELT/{ano}"))).codigo = f"1000/ELT/{ano}"
    await db.commit()
    assert (await abrir(bet))["codigo"] == f"1001/ELT/{ano}"
    from datetime import datetime, timezone
    monkeypatch.setattr(service, "agora_utc", lambda: datetime(2041, 5, 1, tzinfo=timezone.utc))
    assert (await abrir(bet))["codigo"] == "001/ELT/41"


async def test_aberturas_simultaneas_nao_repetem_numero(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'corrida.db').as_posix()}")
    _register_sqlite_pragmas(engine)
    sessoes = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    async with engine.begin() as con:
        await con.run_sync(Base.metadata.create_all)
    async with sessoes() as s:
        a = Aeronave(serial_number="X", matricula="X", modelo="A-29", status=StatusAeronave.DISPONIVEL)
        u = Usuario(nome="X", posto="Sgt", funcao="MANTENEDOR", username="x", senha_hash="x")
        s.add_all([Oficina(sigla="ELT", nome="Eletrônica", ativa=True, ordem=1), a, u])
        await s.commit()

    async def abrir_uma():
        async with sessoes() as s:
            pane = await service.criar_pane(s, PaneCreate(aeronave_id=a.id), u.id, ELT)
            await s.commit()
            return pane.codigo

    codigos = await asyncio.gather(*(abrir_uma() for _ in range(12)))
    await engine.dispose()
    assert sorted(int(c.split("/")[0]) for c in codigos) == list(range(1, 13))


# ------------------------------------------------------------------ abertura


async def test_origem_vem_do_cadastro_ou_e_perguntada(criar_conta, abrir):
    assert (await abrir(await criar_conta(atua=("ELE",))))["oficina_origem"] == "ELE"

    das_duas = await criar_conta("INSPETOR", atua=("ELT", "ELE"))
    assert "Informe a oficina" in (await abrir(das_duas, codigo=409))["detail"]
    pane = await abrir(das_duas, oficina="ELE", em_conjunto_com=["ELT", "ELE"])
    assert (pane["oficina_origem"], pane["oficinas"], pane["pode_atuar"]) == ("ELE", ["ELE", "ELT"], True)

    bet = await criar_conta()
    await abrir(bet, codigo=403, oficina="ELE")
    await abrir(bet, codigo=409, em_conjunto_com=["XYZ"])
    # Quem atua só na ELT pode abrir em conjunto com a outra.
    assert (await abrir(bet, em_conjunto_com=["ELE"]))["oficinas"] == ["ELT", "ELE"]


# ------------------------------------------------------------------ acesso


def _rotas_de(pane, anexo):
    """Toda rota de uma pane: (método, caminho, corpo, se altera)."""
    p = f"{URL}{pane['id']}"
    return [
        ("GET", p, None, False), ("GET", f"{p}/anexos", None, False),
        ("GET", f"{p}/anexos/{anexo['id']}/download", None, False),
        ("PUT", p, {"comentarios": "x"}, True), ("POST", f"{p}/concluir", {}, True),
        ("POST", f"{p}/oficinas", {"oficinas": ["ELE"], "motivo": "Testado"}, True),
        ("POST", f"{p}/responsaveis", {"usuario_id": pane["criado_por_id"]}, True),
        ("DELETE", f"{p}/anexos/{anexo['id']}", None, True), ("DELETE", p, None, True),
        ("POST", f"{p}/restaurar", None, True),
    ]


async def _anexar(client, conta, pane, codigo=201):
    r = await client.post(f"{URL}{pane['id']}/anexos", headers=conta["headers"],
                          files={"arquivo": ("laudo.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")})
    assert r.status_code == codigo, r.text
    return r.json()


@pytest.mark.parametrize("consulta", [False, True])
async def test_outra_oficina_recebe_404_e_quem_so_consulta_403(client, criar_conta, abrir, consulta):
    bet = await criar_conta()
    pane = await abrir(bet, descricao="SEGREDO-ELT")
    anexo = await _anexar(client, bet, pane)
    outro = await criar_conta("ENCARREGADO", atua=("ELE",), consultas=(("ELT", "PANES"),) if consulta else ())

    for metodo, caminho, corpo, altera in _rotas_de(pane, anexo):
        r = await client.request(metodo, caminho, json=corpo, headers=outro["headers"])
        esperado = (403 if altera else 200) if consulta else 404
        assert r.status_code == esperado, f"{metodo} {caminho}: {r.status_code} {r.text}"
        if not consulta:
            assert "SEGREDO" not in r.text and "oficina" not in r.text.lower()
    await _anexar(client, outro, pane, codigo=403 if consulta else 404)

    assert await _lista(client, outro) == ({pane["codigo"]} if consulta else set())
    csv = (await client.get(f"{URL}export", headers=outro["headers"])).content.decode("utf-8-sig")
    assert ("SEGREDO-ELT" in csv) is consulta


async def test_seletor_so_estreita_a_lista(client, criar_conta, abrir):
    das_duas = await criar_conta("ENCARREGADO", atua=("ELT", "ELE"))
    a = await abrir(das_duas, oficina="ELT")
    b = await abrir(das_duas, oficina="ELE")
    ambas = await abrir(das_duas, oficina="ELT", em_conjunto_com=["ELE"])
    assert await _lista(client, das_duas) == {a["codigo"], b["codigo"], ambas["codigo"]}
    assert await _lista(client, das_duas, oficina="ELE") == {b["codigo"], ambas["codigo"]}
    # O registro continua acessível com o seletor em outra oficina.
    r = await client.get(f"{URL}{a['id']}", params={"oficina": "ELE"}, headers=das_duas["headers"])
    assert r.status_code == 200

    so_bet = await criar_conta()
    assert await _lista(client, so_bet, oficina="ELE") == set()


# ------------------------------------------------------------------ mudar oficina


async def test_passar_a_pane_adiante(client, criar_conta, abrir):
    mantenedor, encarregado = await criar_conta(), await criar_conta("ENCARREGADO")
    da_bei = await criar_conta(atua=("ELE",))
    pane = await abrir(mantenedor, mantenedor_responsavel_id=mantenedor["id"])
    detalhe = f"{URL}{pane['id']}"

    await _passar(client, mantenedor, pane, "ELE", codigo=403)  # perfil
    await _passar(client, encarregado, pane, "ELT", codigo=409)  # nada muda
    await _passar(client, encarregado, pane, "XYZ", codigo=409)
    await _passar(client, encarregado, pane, "ELE", motivo="   ", codigo=422)
    mudanca = await _passar(client, encarregado, pane, "ELE")
    assert (mudanca["de"], mudanca["para"]) == (["ELT"], ["ELE"])

    # A outra assume, com o mesmo código, o histórico e sem o responsável antigo.
    vista = (await client.get(detalhe, headers=da_bei["headers"])).json()
    assert (vista["codigo"], vista["oficinas"], vista["responsaveis"]) == (pane["codigo"], ["ELE"], [])
    assert vista["mudancas"][0]["motivo"] == "Fiação testada, sem defeito"

    # A de origem só consulta, no filtro "Passadas".
    vista = (await client.get(detalhe, headers=mantenedor["headers"])).json()
    assert vista["pode_atuar"] is False
    assert (await client.post(f"{detalhe}/concluir", json={}, headers=mantenedor["headers"])).status_code == 403
    assert await _lista(client, mantenedor) == set()
    assert await _lista(client, mantenedor, passadas=True) == {pane["codigo"]}
    assert await _lista(client, da_bei) == {pane["codigo"]}
    assert await _lista(client, da_bei, passadas=True) == set()

    # Quem resolve fecha, e a resolvida não muda mais de oficina.
    fechada = (await client.post(f"{detalhe}/concluir", json={}, headers=da_bei["headers"])).json()
    assert fechada["oficina_resolveu"] == "ELE"
    enc_bei = await criar_conta("ENCARREGADO", atua=("ELE",))
    await _passar(client, enc_bei, pane, "ELT", codigo=409)


async def test_quem_recebeu_e_devolve_deixa_de_ver(client, criar_conta, abrir):
    """A resposta da mudança não depende de ainda ver a pane."""
    bet, bei = await criar_conta("ENCARREGADO"), await criar_conta("ENCARREGADO", atua=("ELE",))
    pane = await abrir(bei)
    await _passar(client, bei, pane, "ELT")
    await _passar(client, bet, pane, "ELE")
    assert (await client.get(f"{URL}{pane['id']}", headers=bet["headers"])).status_code == 404


async def test_responsavel_precisa_atuar_na_oficina_da_pane(client, criar_conta, abrir):
    bet, bei = await criar_conta(), await criar_conta(atua=("ELE",))
    admin = await criar_conta("ADMINISTRADOR")
    r = await abrir(bet, codigo=409, mantenedor_responsavel_id=bei["id"])
    assert "não atua em ELT" in r["detail"]
    pane = await abrir(bet)
    url = f"{URL}{pane['id']}/responsaveis"
    assert (await client.post(url, json={"usuario_id": bei["id"]}, headers=bet["headers"])).status_code == 409
    assert (await client.post(url, json={"usuario_id": admin["id"]}, headers=bet["headers"])).status_code == 201

    conjunta = await abrir(bet, em_conjunto_com=["ELE"], mantenedor_responsavel_id=bei["id"])
    assert [r["usuario_id"] for r in conjunta["responsaveis"]] == [bei["id"]]
    # De volta a uma só oficina, fica quem atua nela.
    enc = await criar_conta("ENCARREGADO")
    await _passar(client, enc, conjunta, "ELT")
    assert (await client.get(f"{URL}{conjunta['id']}", headers=enc["headers"])).json()["responsaveis"] == []


async def test_concluir_em_conjunto_grava_quem_resolveu(client, criar_conta, abrir):
    bet, das_duas = await criar_conta(), await criar_conta("INSPETOR", atua=("ELT", "ELE"))
    url = f"{URL}{(await abrir(bet, em_conjunto_com=['ELE']))['id']}/concluir"
    r = await client.post(url, json={}, headers=das_duas["headers"])
    assert r.status_code == 409 and "ELT ou ELE" in r.json()["detail"]
    assert (await client.post(url, json={"oficina": "XYZ"}, headers=das_duas["headers"])).status_code == 409
    r = await client.post(url, json={"oficina": "ELE"}, headers=das_duas["headers"])
    assert (r.status_code, r.json()["oficina_resolveu"]) == (200, "ELE")

    # Quem atua em uma só não precisa responder.
    url = f"{URL}{(await abrir(bet, em_conjunto_com=['ELE']))['id']}/concluir"
    assert (await client.post(url, json={}, headers=bet["headers"])).json()["oficina_resolveu"] == "ELT"


# ------------------------------------------------------------------ ATA e frota


async def test_ata_abre_com_os_cinco_mais_usados_da_oficina(client, db, criar_conta, aeronave):
    bet, bei = await criar_conta(), await criar_conta(atua=("ELE",))
    db.add_all(SistemaAta(codigo=f"T{n}", descricao=f"Teste {n}") for n in range(9))
    await db.flush()
    ids = dict((await db.execute(select(SistemaAta.codigo, SistemaAta.id).where(SistemaAta.codigo.like("T_")))).all())
    usos = {"T8": 3, "T5": 2, "T7": 2, "T1": 1, "T2": 1, "T3": 1}
    for codigo, vezes in usos.items():
        db.add_all(nova_pane(aeronave_id=aeronave.id, criado_por_id=bet["usuario"].id, sistema_ata_id=ids[codigo])
                   for _ in range(vezes))
    db.add(nova_pane("ELE", aeronave_id=aeronave.id, criado_por_id=bei["usuario"].id, sistema_ata_id=ids["T4"]))
    await db.commit()

    lista = (await client.get(f"{URL}sistemas", headers=bet["headers"])).json()
    assert [s["codigo"] for s in lista if s["mais_usado"]] == ["T8", "T5", "T7", "T1", "T2"]
    resto = [s["codigo"] for s in lista if not s["mais_usado"]]
    assert lista[:5] == [s for s in lista if s["mais_usado"]] and resto == sorted(resto) and "T3" in resto
    lista = (await client.get(f"{URL}sistemas", headers=bei["headers"])).json()
    assert [s["codigo"] for s in lista if s["mais_usado"]] == ["T4"]


async def test_situacao_da_aeronave_olha_todas_as_oficinas(client, db, criar_conta, abrir, aeronave):
    bet, bei = await criar_conta(), await criar_conta(atua=("ELE",))
    das_duas = await criar_conta("ENCARREGADO", atua=("ELT", "ELE"))
    da_bet, _ = await abrir(bet), await abrir(bei)

    async def frota(conta, **filtros):
        lista = (await client.get("/aeronaves/", params=filtros, headers=conta["headers"])).json()
        a = next(a for a in lista if a["id"] == str(aeronave.id))
        return a["status"], a["oficinas_com_pane"], a["pendencia_em_outra_oficina"]

    assert await frota(bet) == ("INDISPONIVEL", ["ELT"], True)
    assert await frota(das_duas) == ("INDISPONIVEL", ["ELT", "ELE"], False)
    # O seletor da tela não esconde pendência da aeronave.
    assert await frota(das_duas, oficina="ELT") == ("INDISPONIVEL", ["ELT", "ELE"], False)

    # Fechar a última pane da ELT não libera a aeronave com pane da ELE.
    await client.post(f"{URL}{da_bet['id']}/concluir", json={}, headers=bet["headers"])
    assert await frota(bet) == ("INDISPONIVEL", [], True)
    da_bei = (await client.get(URL, headers=bei["headers"])).json()[0]
    await client.post(f"{URL}{da_bei['id']}/concluir", json={}, headers=bei["headers"])
    assert await frota(bet) == ("DISPONIVEL", [], False)
