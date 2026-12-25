"""P/N, inventário e vencimentos de duas oficinas (ADR-007, etapa 3)."""

import csv
import io
import uuid
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from openpyxl import Workbook
from sqlalchemy import select

from app.modules.aeronaves.models import Aeronave
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.vencimentos import service as vencimentos
from app.modules.vencimentos.models import ControleVencimento, EquipamentoControle, TipoControle
from app.shared.core.enums import Janela
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import hoje_local

pytestmark = pytest.mark.usefixtures("bei_ativa")
INV, VENC = "/equipamentos/inventario", "/vencimentos"
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
HOJE = hoje_local()
CONSULTA = tuple(("BEI", j.value) for j in Janela)


@pytest.fixture
async def frota(db):
    """Uma aeronave com uma posição de cada oficina, ocupada e com um controle vencendo em 40 dias."""
    marca = uuid.uuid4().hex[:5].upper()
    anv = Aeronave(id=uuid.uuid4(), serial_number=marca, matricula=marca, modelo="A-29")
    tipo = TipoControle(id=uuid.uuid4(), nome=f"C{marca}")
    db.add_all([anv, tipo])
    await db.flush()
    r = SimpleNamespace(anv=str(anv.id), matricula=marca, tipo=str(tipo.id))
    for oficina in ("BET", "BEI"):
        modelo = ModeloEquipamento(
            id=uuid.uuid4(), part_number=f"PN-{oficina}-{marca}", nome_generico=f"EQUIP {oficina}", oficina=oficina)
        db.add(modelo)
        await db.flush()
        slot = SlotInventario(
            id=uuid.uuid4(), nome_posicao=f"POS-{oficina}", sistema="CEI", modelo_id=modelo.id, posicao_xlsx="P1")
        item = ItemEquipamento(id=uuid.uuid4(), modelo_id=modelo.id, numero_serie=f"SN-{oficina}", status="ATIVO")
        db.add_all([slot, item, EquipamentoControle(modelo_id=modelo.id, tipo_controle_id=tipo.id, periodicidade_meses=12)])
        await db.flush()
        inst = Instalacao(
            id=uuid.uuid4(), item_id=item.id, aeronave_id=anv.id, slot_id=slot.id, data_instalacao=date(2026, 1, 1))
        venc = ControleVencimento(
            id=uuid.uuid4(), item_id=item.id, tipo_controle_id=tipo.id, status="OK",
            data_ultima_exec=date(2026, 1, 1), data_vencimento=HOJE + timedelta(days=40))
        db.add_all([inst, venc])
        await db.flush()
        setattr(r, oficina, SimpleNamespace(
            modelo=str(modelo.id), pn=modelo.part_number, slot=str(slot.id), item=str(item.id),
            inst=str(inst.id), venc=str(venc.id)))
    await db.commit()
    return r


def _planilha(*linhas: tuple) -> bytes:
    wb = Workbook()
    wb.active.append(["-", "PN", "-", "-", "POS", "SN"])
    for pn, posicao, sn in linhas:
        wb.active.append([None, pn, None, None, posicao, sn])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def _get(client, conta, url, codigo=200, **params):
    r = await client.get(url, params=params, headers=conta["headers"])
    assert r.status_code == codigo, r.text
    return r


# ------------------------------------------------------------------ leitura


@pytest.mark.parametrize(("conta", "ve"), [
    ({"atua": ("BET",)}, {"BET"}),
    ({"atua": ("BEI",)}, {"BEI"}),
    ({"atua": ("BET",), "consultas": CONSULTA}, {"BET", "BEI"}),
    ({"funcao": "ENCARREGADO", "atua": ("BET", "BEI")}, {"BET", "BEI"}),
    ({"funcao": "ADMINISTRADOR"}, {"BET", "BEI"}),
])
async def test_cada_um_le_o_que_e_da_sua_oficina(client, criar_conta, frota, conta, ve):
    conta = await criar_conta(**conta)

    async def oficinas(url, extrair=lambda x: x, **params) -> set[str]:
        return {x["oficina"] for x in extrair((await _get(client, conta, url, **params)).json())}

    assert await oficinas("/equipamentos/") == ve
    assert await oficinas(f"{INV}/{frota.anv}") == ve
    assert await oficinas(f"{INV}/historico") == ve
    assert await oficinas(f"{VENC}/regras") == ve
    assert await oficinas(f"{VENC}/matriz", lambda m: m["aeronaves"][0]["slots"]) == ve
    slots = {s["id"] for s in (await _get(client, conta, "/equipamentos/slots/")).json()}
    assert slots == {getattr(frota, o).slot for o in ve}
    itens = (await _get(client, conta, "/equipamentos/itens/")).json()
    assert {i["numero_serie"] for i in itens} == {f"SN-{o}" for o in ve}
    exportado = await _get(client, conta, f"{INV}/export", aeronave_id=frota.anv)
    linhas = list(csv.reader(io.StringIO(exportado.text), delimiter=";"))
    assert linhas[0][-1] == "Oficina" and {x[-1] for x in linhas[1:]} == ve

    # O que não é da pessoa responde como o que não existe.
    for oficina in ("BET", "BEI"):
        alvo, existe = getattr(frota, oficina), oficina in ve
        await _get(client, conta, f"/equipamentos/{alvo.modelo}", 200 if existe else 404)
        assert bool((await _get(client, conta, f"{VENC}/itens/{alvo.item}")).json()) is existe


async def test_seletor_estreita_as_listas_mas_nao_o_registro(client, criar_conta, frota):
    conta = await criar_conta("ENCARREGADO", atua=("BET", "BEI"))
    for url in ("/equipamentos/", f"{INV}/{frota.anv}", f"{INV}/historico", f"{VENC}/regras"):
        assert {x["oficina"] for x in (await _get(client, conta, url, oficina="BEI")).json()} == {"BEI"}
    await _get(client, conta, f"/equipamentos/{frota.BET.modelo}", oficina="BEI")
    assert (await _get(client, conta, f"{VENC}/itens/{frota.BET.item}", oficina="BEI")).json()


async def test_historico_do_controle_segue_a_oficina(client, criar_conta, frota):
    bei, bet = await criar_conta(atua=("BEI",)), await criar_conta()
    r = await client.patch(f"{VENC}/{frota.BEI.venc}/executar", json={"data_ultima_exec": str(HOJE)}, headers=bei["headers"])
    assert r.status_code == 200, r.text
    url = f"{VENC}/{frota.BEI.venc}/historico"
    assert (await _get(client, bei, url)).json() and (await _get(client, bet, url)).json() == []


# ------------------------------------------------------------------ gravação


def _pedidos(frota, alvo):
    """Todas as gravações do inventário e dos vencimentos sobre um registro."""
    return (
        ("POST", f"{INV}/ajuste", {"aeronave_id": frota.anv, "slot_id": alvo.slot, "numero_serie_real": "NOVO"}),
        ("POST", f"{INV}/ajuste", {"aeronave_id": frota.anv, "slot_id": alvo.slot, "numero_serie_real": ""}),
        ("POST", f"/equipamentos/itens/{alvo.item}/instalar",
         {"item_id": alvo.item, "aeronave_id": frota.anv, "slot_id": alvo.slot, "data_instalacao": str(HOJE)}),
        ("PATCH", f"/equipamentos/instalacoes/{alvo.inst}/remover", {}),
        ("PATCH", f"{VENC}/{alvo.venc}/executar", {"data_ultima_exec": str(HOJE)}),
        ("POST", f"{VENC}/{alvo.venc}/prorrogar",
         {"numero_documento": "D1", "data_concessao": str(HOJE), "dias_adicionais": 5}),
        ("DELETE", f"{VENC}/{alvo.venc}/prorrogar", None),
    )


async def _estado(db):
    db.expire_all()
    instalacoes = (await db.execute(select(Instalacao.item_id, Instalacao.data_remocao))).all()
    controles = (await db.execute(select(ControleVencimento.id, ControleVencimento.data_vencimento))).all()
    return sorted(map(str, instalacoes)), sorted(map(str, controles))


@pytest.mark.parametrize(("consultas", "codigo"), [((), 404), (CONSULTA, 403)])
async def test_nao_altera_registro_da_outra_oficina(client, db, criar_conta, frota, consultas, codigo):
    # O Encarregado tem o perfil para todas as gravações, inclusive prorrogar.
    conta = await criar_conta("ENCARREGADO", consultas=consultas)
    antes = await _estado(db)
    inexistente = SimpleNamespace(slot=str(uuid.uuid4()), item=str(uuid.uuid4()), inst=str(uuid.uuid4()), venc=str(uuid.uuid4()))
    for pedido, fantasma in zip(_pedidos(frota, frota.BEI), _pedidos(frota, inexistente), strict=True):
        r = await client.request(pedido[0], pedido[1], json=pedido[2], headers=conta["headers"])
        assert r.status_code == codigo, (pedido, r.text)
        if codigo == 404:
            f = await client.request(fantasma[0], fantasma[1], json=fantasma[2], headers=conta["headers"])
            assert (f.status_code, f.json()) == (404, r.json()), pedido
    assert await _estado(db) == antes


async def test_cada_oficina_altera_o_que_e_seu(client, criar_conta, frota):
    conta = await criar_conta("ENCARREGADO", atua=("BEI",))
    ajuste, _, _, _, executar, prorrogar, cancelar = _pedidos(frota, frota.BEI)
    for metodo, url, corpo in (executar, prorrogar, cancelar, ajuste):
        r = await client.request(metodo, url, json=corpo, headers=conta["headers"])
        assert r.status_code < 300, r.text
    linhas = (await _get(client, conta, f"{INV}/{frota.anv}")).json()
    assert [x["numero_serie"] for x in linhas] == ["NOVO"]


async def test_item_nao_entra_em_posicao_de_outra_oficina(client, db, criar_conta, frota):
    """P/N que só difere na versão é compatível, desde que seja da mesma oficina."""
    base = frota.BET.pn
    outra_versao = ModeloEquipamento(id=uuid.uuid4(), part_number=f"{base}-02", nome_generico="X", oficina="BEI")
    atual = await db.get(ModeloEquipamento, uuid.UUID(frota.BET.modelo))
    atual.part_number = f"{base}-01"
    db.add(outra_versao)
    await db.flush()
    item = ItemEquipamento(id=uuid.uuid4(), modelo_id=outra_versao.id, numero_serie="9", status="ATIVO")
    db.add(item)
    await db.commit()
    item_id = str(item.id)
    conta = await criar_conta("ENCARREGADO", atua=("BET", "BEI"))
    r = await client.post(f"/equipamentos/itens/{item_id}/instalar", headers=conta["headers"], json={
        "item_id": item_id, "aeronave_id": frota.anv, "slot_id": frota.BET.slot, "data_instalacao": str(HOJE)})
    assert r.status_code == 409 and "Oficinas diferentes" in r.json()["detail"]


# ------------------------------------------------------------------ cadastro do P/N


async def test_cadastro_do_pn_pede_a_oficina(client, criar_conta):
    admin = await criar_conta("ADMINISTRADOR")
    novo = {"part_number": "PN-NOVO", "nome_generico": "FAROL"}
    r = await client.post("/equipamentos/", json=novo, headers=admin["headers"])
    assert r.status_code == 409 and "Informe a oficina" in r.json()["detail"]
    r = await client.post("/equipamentos/", json={**novo, "oficina": "BEI"}, headers=admin["headers"])
    assert r.status_code == 201 and r.json()["oficina"] == "BEI"


async def test_trocar_a_oficina_do_pn_leva_tudo_e_fica_na_auditoria(client, criar_conta, frota):
    admin, bet, bei = await criar_conta("ADMINISTRADOR"), await criar_conta(), await criar_conta(atua=("BEI",))
    url = f"/equipamentos/{frota.BET.modelo}"
    assert (await client.patch(url, json={"oficina": "XYZ"}, headers=admin["headers"])).status_code == 409
    r = await client.patch(url, json={"oficina": "BEI"}, headers=admin["headers"])
    assert r.status_code == 200 and r.json()["oficina"] == "BEI"

    assert (await _get(client, bet, f"{INV}/{frota.anv}")).json() == []
    assert (await _get(client, bet, f"{VENC}/itens/{frota.BET.item}")).json() == []
    assert len((await _get(client, bei, f"{INV}/{frota.anv}")).json()) == 2
    assert len((await _get(client, bei, f"{VENC}/matriz")).json()["aeronaves"][0]["slots"]) == 2
    registro = (await _get(client, admin, "/equipamentos/auditoria")).json()[0]
    assert "BEI" in str(registro) and "BET" in str(registro)


async def test_equivalentes_mudam_de_oficina_juntos(client, db, criar_conta, frota):
    """O -02 instalado na posição do -01 não fica com o vencimento preso na oficina antiga."""
    admin, bei = await criar_conta("ADMINISTRADOR"), await criar_conta("ENCARREGADO", atua=("BEI",))
    base = frota.BET.pn
    outro = ModeloEquipamento(id=uuid.uuid4(), part_number=f"{base}-02", nome_generico="X", oficina="BET")
    db.add(outro)
    (await db.get(ModeloEquipamento, uuid.UUID(frota.BET.modelo))).part_number = f"{base}-01"
    await db.flush()
    (await db.get(ItemEquipamento, uuid.UUID(frota.BET.item))).modelo_id = outro.id
    db.add(EquipamentoControle(modelo_id=outro.id, tipo_controle_id=uuid.UUID(frota.tipo), periodicidade_meses=12))
    await db.commit()

    url = f"/equipamentos/{frota.BET.modelo}"
    r = await client.patch(url, json={"oficina": "BET"}, headers=admin["headers"])
    assert r.json()["equivalentes_movidos"] == []
    r = await client.patch(url, json={"oficina": "BEI"}, headers=admin["headers"])
    assert r.status_code == 200 and r.json()["equivalentes_movidos"] == [f"{base}-02"]
    auditoria = (await _get(client, admin, "/equipamentos/auditoria")).json()
    assert len([a for a in auditoria if "BEI" in str(a)]) == 2
    r = await client.patch(f"{VENC}/{frota.BET.venc}/executar", json={"data_ultima_exec": str(HOJE)}, headers=bei["headers"])
    assert r.status_code == 200, r.text


# ------------------------------------------------------------------ planilhas do SILOMS


async def test_conferencia_conhece_as_posicoes_das_duas(client, db, criar_conta, frota):
    """A linha da BET não vira pista ("outro P/N, mesma posição") para a posição da BEI."""
    base = frota.BET.pn
    for oficina, versao in (("BET", "01"), ("BEI", "02")):
        (await db.get(ModeloEquipamento, uuid.UUID(getattr(frota, oficina).modelo))).part_number = f"{base}-{versao}"
    await db.commit()
    arquivo = _planilha((f"{base}-01", "P1", "SN-BET"))

    async def conferir(conta, **params):
        r = await client.post(f"{INV}/conferencia-siloms", params=params, data={"aeronave_id": frota.anv},
                              files={"file": ("x.xlsx", arquivo, MIME)}, headers=conta["headers"])
        assert r.status_code == 200, r.text
        return {i["nome_posicao"]: i["resultado"] for i in r.json()["itens"]}

    so_bei = await conferir(await criar_conta(atua=("BEI",)))
    assert set(so_bei) == {"POS-BEI"}
    enc = await criar_conta("ENCARREGADO", atua=("BET", "BEI"))
    juntas = await conferir(enc)
    assert set(juntas) == {"POS-BET", "POS-BEI"} and juntas["POS-BEI"] == so_bei["POS-BEI"]
    assert await conferir(enc, oficina="BET") == {"POS-BET": juntas["POS-BET"]}


async def test_carga_so_mexe_na_oficina_de_quem_carrega(client, criar_conta, frota):
    enc = await criar_conta("ENCARREGADO", atua=("BEI",))
    arquivo = _planilha((frota.BET.pn, "P1", "TROCA-BET"), (frota.BEI.pn, "P1", "TROCA-BEI"))
    r = await client.post(f"{INV}/upload-xlsx/preview", headers=enc["headers"],
                          files={"file": (f"{frota.matricula}.xlsx", arquivo, MIME)})
    assert r.status_code == 200, r.text
    previa = r.json()
    assert {i["slot_id"] for i in previa["itens"]} == {frota.BEI.slot}

    # Acrescentar a posição da BET ao pedido não a altera.
    itens = [{"slot_id": s, "sn_final": sn} for s, sn in ((frota.BET.slot, "TROCA-BET"), (frota.BEI.slot, "TROCA-BEI"))]
    await client.post(f"{INV}/upload-xlsx/process", headers=enc["headers"], json={
        "aeronave_id": frota.anv, "itens": itens, "preview_token": previa["preview_token"]})
    bet = await criar_conta()
    assert (await _get(client, bet, f"{INV}/{frota.anv}")).json()[0]["numero_serie"] == "SN-BET"


# ------------------------------------------------------------------ antecedência do aviso


async def test_aviso_do_tipo_de_controle_muda_a_situacao(client, db, criar_conta, frota):
    admin, bet = await criar_conta("ADMINISTRADOR"), await criar_conta()
    url = f"{VENC}/tipos-controle/{frota.tipo}"
    tipos = {t["id"]: t for t in (await _get(client, bet, f"{VENC}/tipos-controle")).json()}
    assert tipos[frota.tipo]["dias_aviso"] == 30

    async def situacoes() -> set[str]:
        matriz = (await _get(client, bet, f"{VENC}/matriz")).json()["aeronaves"][0]
        item = (await _get(client, bet, f"{VENC}/itens/{frota.BET.item}")).json()[0]
        linhas = await vencimentos.listar_situacoes(db, ["BET"])
        return {matriz["slots"][0]["controles"][0]["status"], item["status"], *(x.status for x in linhas)}

    assert await situacoes() == {"OK"}
    assert (await client.put(url, json={"dias_aviso": -1}, headers=admin["headers"])).status_code == 422
    assert (await client.put(url, json={"dias_aviso": 60}, headers=admin["headers"])).status_code == 200
    db.expire_all()
    assert await situacoes() == {"VENCENDO"}
    assert (await client.put(url, json={"dias_aviso": 30}, headers=admin["headers"])).json()["nome"] == tipos[frota.tipo]["nome"]
    db.expire_all()
    assert await situacoes() == {"OK"}


async def test_situacoes_por_oficina(db, frota):
    todas = await vencimentos.listar_situacoes(db, ("BET", "BEI"))
    assert {x.oficina for x in todas} == {"BET", "BEI"}
    assert {x.oficina for x in await vencimentos.listar_situacoes(db, ("BEI",))} == {"BEI"}
    assert await vencimentos.listar_situacoes(db, ()) == []


async def test_oficina_inativa_nao_aparece_na_matriz(db, frota):
    escopo = Escopo.montar(["BET"], administrador=True)
    matriz = await vencimentos.montar_matriz_vencimentos(db, escopo)
    assert {s["oficina"] for a in matriz["aeronaves"] for s in a["slots"]} == {"BET"}
