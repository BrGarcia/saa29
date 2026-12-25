"""Inspeção com cartões de duas oficinas: abertura, acesso, Finalizar e documentos (ADR-007, etapa 4)."""

import asyncio

import pypdfium2 as pdfium
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.bootstrap.database import Base, _register_sqlite_pragmas
from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.inspecoes import service
from app.modules.inspecoes.models import (
    Inspecao, InspecaoOficina, InspecaoTarefa, TarefaCatalogo, TarefaTemplate, TipoInspecao,
)
from app.modules.inspecoes.schemas import InspecaoTarefaCreate
from app.modules.oficinas.models import Oficina
from app.shared.core.enums import StatusAeronave
from app.shared.core.escopo import Escopo
from app.shared.core.exceptions import ConflitoNegocioError
from scripts.oficinas.registros_teste import criar_equipamentos
from tests.apoio import nova_pane

URL = "/inspecoes/"
CATALOGO = "/inspecoes/tarefas-catalogo"
# (posição no tipo, oficina, título, obrigatória). As posições das duas se misturam.
CARTOES = (
    (1, "BET", "Rádio", True), (2, "BEI", "Bateria", True), (3, "BET", "Antenas", False),
    (4, "BEI", "Aterramento", True), (5, "BET", "Aterramento", True),
)
pytestmark = pytest.mark.usefixtures("bei_ativa")


@pytest.fixture
async def aeronave(db) -> Aeronave:
    a = Aeronave(serial_number="SN-INS", matricula="IN-01", modelo="A-29", status=StatusAeronave.DISPONIVEL)
    db.add(a)
    await db.commit()
    return a


@pytest.fixture
async def tipo(db) -> str:
    t = TipoInspecao(codigo="INS", nome="Inspeção de teste", tarefas_template=[
        TarefaTemplate(ordem=n, obrigatoria=obr, tarefa_catalogo=TarefaCatalogo(titulo=titulo, oficina=oficina))
        for n, oficina, titulo, obr in CARTOES
    ])
    db.add(t)
    await db.commit()
    return str(t.id)


@pytest.fixture
async def contas(criar_conta) -> dict:
    return {
        "bet": await criar_conta(), "bei": await criar_conta(atua=("BEI",)),
        "consulta": await criar_conta(consultas=(("BEI", "INSPECOES"),)),
        "insp_bet": await criar_conta("INSPETOR"), "insp_bei": await criar_conta("INSPETOR", atua=("BEI",)),
        "enc": await criar_conta("ENCARREGADO", atua=("BET", "BEI")), "adm": await criar_conta("ADMINISTRADOR"),
    }


@pytest.fixture
def pedir(client, contas):
    async def _pedir(metodo, caminho, conta, codigo=200, **campos):
        r = await client.request(metodo, caminho, headers=contas[conta]["headers"], **campos)
        assert r.status_code == codigo, f"{metodo} {caminho}: {r.status_code} {r.text}"
        return r if metodo == "GET" and "json" not in r.headers.get("content-type", "") else r.content and r.json()
    return _pedir


@pytest.fixture
def abrir(pedir, aeronave, tipo):
    corpo = {"aeronave_id": str(aeronave.id), "tipos_inspecao_ids": [tipo]}

    async def _abrir(conta="enc", codigo=201, oficinas=("BET", "BEI")) -> dict:
        return await pedir("POST", URL, conta, codigo, json={**corpo, "oficinas": list(oficinas)})
    return _abrir


def _cartoes(inspecao) -> list[tuple]:
    return [(t["oficina"], t["ordem"], t["titulo"]) for t in inspecao["tarefas"]]


async def _cumprir(pedir, inspecao, conta, oficina):
    for t in inspecao["tarefas"]:
        if t["oficina"] == oficina and t["obrigatoria"] and t["status"] == "PENDENTE":
            await pedir("PUT", f"{URL}tarefas/{t['id']}", conta, json={"status": "CONCLUIDA"})


async def _situacao(db, aeronave_id) -> str:
    return await db.scalar(select(Aeronave.status).where(Aeronave.id == aeronave_id))


# ------------------------------------------------------------------ catálogo


async def test_catalogo_e_de_cada_oficina(pedir, tipo):
    assert {t["oficina"] for t in await pedir("GET", CATALOGO, "bet")} == {"BET"}
    assert {t["oficina"] for t in await pedir("GET", CATALOGO, "consulta")} == {"BET", "BEI"}
    assert {t["oficina"] for t in await pedir("GET", f"{CATALOGO}?oficina=BEI", "enc")} == {"BEI"}
    assert await pedir("GET", f"{CATALOGO}?oficina=BEI", "bet") == []
    assert {t["oficina"] for t in await pedir("GET", f"{CATALOGO}?oficina=BEI&oficina=BET", "enc")} == {"BET", "BEI"}
    assert {t["oficina"] for t in await pedir("GET", f"{CATALOGO}?oficina=BEI&oficina=BET", "bet")} == {"BET"}
    assert [t["ordem"] for t in await pedir("GET", f"/inspecoes/tipos/{tipo}/tarefas", "bei")] == [2, 4]

    totais = {c: next(t for t in await pedir("GET", "/inspecoes/tipos", c) if t["id"] == tipo) for c in ("bet", "enc")}
    assert (totais["bet"]["total_tarefas"], totais["bet"]["tarefas_por_oficina"]) == (3, {"BET": 3})
    assert (totais["enc"]["total_tarefas"], totais["enc"]["tarefas_por_oficina"]) == (5, {"BET": 3, "BEI": 2})


async def test_cartao_novo_pergunta_a_oficina_a_quem_atua_nas_duas(pedir, criar_conta, contas):
    contas["enc_bei"] = await criar_conta("ENCARREGADO", atua=("BEI",), consultas=(("BET", "INSPECOES"),))
    assert "Informe a oficina" in (await pedir("POST", CATALOGO, "enc", 409, json={"titulo": "Novo"}))["detail"]
    novo = await pedir("POST", CATALOGO, "enc_bei", 201, json={"titulo": "Farol"})
    assert novo["oficina"] == "BEI"
    await pedir("POST", CATALOGO, "enc_bei", 403, json={"titulo": "Novo", "oficina": "BET"})
    da_bet = await pedir("POST", CATALOGO, "enc", 201, json={"titulo": "Rádio 2", "oficina": "BET"})

    # Só consulta a BET: vê, e não altera.
    await pedir("PUT", f"{CATALOGO}/{da_bet['id']}", "enc_bei", 403, json={"titulo": "x"})
    await pedir("DELETE", f"{CATALOGO}/{da_bet['id']}", "enc_bei", 403)
    assert (await pedir("PUT", f"{CATALOGO}/{da_bet['id']}", "enc", json={"oficina": "BEI"}))["oficina"] == "BEI"


async def test_reordenar_uma_oficina_nao_mexe_na_outra(pedir, criar_conta, contas, tipo):
    contas["enc_bei"] = await criar_conta("ENCARREGADO", atua=("BEI",))
    url = f"/inspecoes/tipos/{tipo}/tarefas"
    todas = {t["id"]: t for t in await pedir("GET", url, "enc")}
    bateria, aterramento = await pedir("GET", url, "enc_bei")
    da_bet = next(t for t in todas.values() if t["tarefa_catalogo"]["oficina"] == "BET")

    ordem = {"tarefas": [{"id": aterramento["id"], "ordem": 1}, {"id": bateria["id"], "ordem": 2}]}
    novas = await pedir("PATCH", f"{url}/reordenar", "enc_bei", json=ordem)
    assert [(t["tarefa_catalogo"]["titulo"], t["ordem"]) for t in novas] == [("Aterramento", 2), ("Bateria", 4)]
    depois = {t["id"]: t["ordem"] for t in await pedir("GET", url, "enc")}
    assert all(depois[i] == t["ordem"] for i, t in todas.items() if t["tarefa_catalogo"]["oficina"] == "BET")

    # Lista incompleta ou com cartão da outra oficina é recusada.
    for errada in ([{"id": bateria["id"], "ordem": 1}],
                   [*ordem["tarefas"], {"id": da_bet["id"], "ordem": 3}]):
        await pedir("PATCH", f"{url}/reordenar", "enc_bei", 409, json={"tarefas": errada})
    await pedir("PUT", f"/inspecoes/tarefas-template/{da_bet['id']}", "enc_bei", 404, json={"obrigatoria": False})
    await pedir("DELETE", f"/inspecoes/tarefas-template/{da_bet['id']}", "enc_bei", 404)


async def test_vincular_sem_ordem_entra_no_fim(pedir, criar_conta, contas, tipo):
    contas["enc_bei"] = await criar_conta("ENCARREGADO", atua=("BEI",))
    novo = await pedir("POST", CATALOGO, "enc_bei", 201, json={"titulo": "Farol"})
    url = f"/inspecoes/tipos/{tipo}/tarefas"
    assert (await pedir("POST", url, "enc_bei", 201, json={"tarefa_catalogo_id": novo["id"]}))["ordem"] == 6
    da_bet = (await pedir("GET", CATALOGO, "bet"))[0]
    await pedir("POST", url, "enc_bei", 404, json={"tarefa_catalogo_id": da_bet["id"]})


# ------------------------------------------------------------------ abertura


async def test_uma_inspecao_so_e_cada_um_ve_os_proprios_cartoes(pedir, abrir):
    aberta = await abrir()
    bet = [("BET", 1, "Rádio"), ("BET", 2, "Antenas"), ("BET", 3, "Aterramento")]
    bei = [("BEI", 1, "Bateria"), ("BEI", 2, "Aterramento")]
    assert _cartoes(aberta) == bet + bei  # mesmo título nas duas são dois cartões

    url = f"{URL}{aberta['id']}"
    assert _cartoes(await pedir("GET", url, "bet")) == bet
    da_bei = await pedir("GET", url, "bei")
    assert _cartoes(da_bei) == bei
    assert [(p["oficina"], p["total_tarefas"], p["tem_checklist"]) for p in da_bei["partes"]] == [
        ("BET", None, False), ("BEI", 2, False)]
    assert {t["oficina"] for t in await pedir("GET", f"{url}/tarefas", "bei")} == {"BEI"}
    assert _cartoes(await pedir("GET", url, "consulta")) == bet + bei
    # O seletor estreita listas, e não o registro aberto.
    assert _cartoes(await pedir("GET", f"{url}?oficina=BEI", "enc")) == bet + bei


async def test_todas_veem_a_inspecao_e_so_o_proprio_progresso(pedir, abrir):
    aberta = await abrir(oficinas=["BET"])
    await _cumprir(pedir, aberta, "bet", "BET")

    async def item(conta, **filtro):
        (linha,) = await pedir("GET", URL, conta, params=filtro)
        return linha["total_tarefas"], linha["tarefas_concluidas"], linha["progresso_percentual"]

    assert await item("bet") == (3, 2, 67)
    assert await item("bei") == (0, 0, 0)
    assert await item("enc", oficina="BEI") == (0, 0, 0)
    assert "66.7%" in (await pedir("GET", f"{URL}export", "bet")).text
    assert "66.7%" not in (await pedir("GET", f"{URL}export", "bei")).text
    vista = await pedir("GET", f"{URL}{aberta['id']}", "bei")
    assert vista["tarefas"] == [] and [p["oficina"] for p in vista["partes"]] == ["BET"]


async def test_quem_abre_precisa_atuar_em_uma_das_oficinas(pedir, abrir, db):
    await abrir("insp_bet", 403, oficinas=["BEI"])
    assert "Informe a oficina" in (await abrir("enc", 409, oficinas=[]))["detail"]
    assert "XYZ" in (await abrir("enc", 409, oficinas=["BET", "XYZ"]))["detail"]
    await abrir("bet", 403)  # Mantenedor não abre
    # Abre para as duas quem atua em uma, sem receber os cartões da outra.
    aberta = await abrir("insp_bet")
    assert {t["oficina"] for t in aberta["tarefas"]} == {"BET"}
    assert await db.scalar(select(func.count()).select_from(InspecaoTarefa)) == 5


async def test_incluir_a_outra_depois(pedir, abrir):
    aberta = await abrir("insp_bet", oficinas=[])
    assert [p["oficina"] for p in aberta["partes"]] == ["BET"]
    # A segunda do mesmo tipo é recusada, com a saída para a oficina que falta.
    assert "Incluir oficina" in (await abrir("insp_bei", 409, oficinas=["BEI"]))["detail"]
    assert "Incluir oficina" not in (await abrir("insp_bet", 409, oficinas=["BET"]))["detail"]

    url = f"{URL}{aberta['id']}/oficinas"
    await pedir("POST", url, "bei", 403, json={"oficina": "BEI"})  # Mantenedor não inclui
    com_as_duas = await pedir("POST", url, "insp_bei", json={"oficina": "BEI"})
    assert _cartoes(com_as_duas) == [("BEI", 1, "Bateria"), ("BEI", 2, "Aterramento")]
    assert [p["oficina"] for p in com_as_duas["partes"]] == ["BET", "BEI"]
    assert "já participa" in (await pedir("POST", url, "enc", 409, json={"oficina": "BEI"}))["detail"]
    assert len((await pedir("GET", f"{URL}{aberta['id']}", "enc"))["tarefas"]) == 5


# ------------------------------------------------------------------ cartões


async def test_executar_e_acrescentar_exigem_atuar_na_oficina(pedir, abrir, contas, db, aeronave):
    aeronave_id = aeronave.id
    aberta = await abrir()
    url = f"{URL}{aberta['id']}/tarefas"
    da_bei = next(t["id"] for t in aberta["tarefas"] if t["oficina"] == "BEI")
    feito = {"status": "CONCLUIDA"}
    await pedir("PUT", f"{URL}tarefas/{da_bei}", "bet", 404, json=feito)
    await pedir("PUT", f"{URL}tarefas/{da_bei}", "consulta", 403, json=feito)
    # Quem executou também precisa atuar na oficina do cartão.
    recusa = await pedir("PUT", f"{URL}tarefas/{da_bei}", "bei", 409, json={**feito, "executado_por_id": contas["bet"]["id"]})
    assert "não atua em BEI" in recusa["detail"]

    await pedir("POST", url, "bet", 403, json={"titulo": "Extra", "oficina": "BEI"})
    assert "Informe a oficina" in (await pedir("POST", url, "enc", 409, json={"titulo": "Extra"}))["detail"]
    extra = await pedir("POST", url, "bei", 201, json={"titulo": "Extra"})
    assert (extra["oficina"], extra["ordem"]) == ("BEI", 3)

    # Vínculo com pane: só a que a pessoa vê.
    panes = {o: nova_pane(o, aeronave_id=aeronave_id, criado_por_id=contas["enc"]["usuario"].id) for o in ("BET", "BEI")}
    db.add_all(panes.values())
    await db.commit()
    ids = {o: str(p.id) for o, p in panes.items()}
    await pedir("PUT", f"{URL}tarefas/{da_bei}", "bei", 404, json={**feito, "pane_id": ids["BET"]})
    assert (await pedir("PUT", f"{URL}tarefas/{da_bei}", "bei", json={**feito, "pane_id": ids["BEI"]}))["pane_id"] == ids["BEI"]


async def test_mudar_a_inspecao_por_uma_oficina_nao_apaga_os_cartoes_da_outra(pedir, abrir, db):
    aberta = await abrir()
    url = f"{URL}{aberta['id']}"
    await _cumprir(pedir, aberta, "bet", "BET")
    await pedir("POST", f"{url}/tarefas", "bet", 201, json={"titulo": "Extra", "obrigatoria": False})
    await pedir("PUT", url, "insp_bet", json={"observacoes": "Nota"})
    await pedir("POST", f"{url}/finalizar", "insp_bet")
    por_oficina = dict((await db.execute(
        select(InspecaoTarefa.oficina, func.count()).group_by(InspecaoTarefa.oficina))).all())
    assert por_oficina == {"BET": 4, "BEI": 2}


# ------------------------------------------------------------------ Finalizar e cancelar


async def test_a_ultima_oficina_libera_a_aeronave(pedir, abrir, db, aeronave):
    aeronave_id = aeronave.id
    aberta = await abrir()
    url = f"{URL}{aberta['id']}"
    recusa = await pedir("POST", f"{url}/finalizar", "insp_bet", 409)
    assert "obrigatórias pendentes" in recusa["detail"]
    await _cumprir(pedir, aberta, "bet", "BET")
    await pedir("POST", f"{url}/finalizar", "bet", 403)       # Mantenedor não finaliza
    await pedir("POST", f"{url}/finalizar", "insp_bei", 403, json={"oficina": "BET"})
    assert "Informe a oficina" in (await pedir("POST", f"{url}/finalizar", "enc", 409))["detail"]

    uma = await pedir("POST", f"{url}/finalizar", "insp_bet")  # o cartão opcional pode ficar em aberto
    assert uma["status"] == "EM_ANDAMENTO" and uma["data_conclusao"] is None
    assert [(p["oficina"], bool(p["finalizada_em"])) for p in uma["partes"]] == [("BET", True), ("BEI", False)]
    assert await _situacao(db, aeronave_id) == StatusAeronave.INSPECAO
    assert "já finalizou" in (await pedir("POST", f"{url}/finalizar", "insp_bet", 409))["detail"]

    await _cumprir(pedir, aberta, "bei", "BEI")
    fim = await pedir("POST", f"{url}/finalizar", "enc", json={"oficina": "BEI"})
    assert fim["status"] == "CONCLUIDA" and fim["concluido_por"]["id"] == fim["partes"][1]["finalizada_por"]["id"]
    assert await _situacao(db, aeronave_id) == StatusAeronave.DISPONIVEL
    for caminho, corpo in (("finalizar", {"oficina": "BET"}), ("tarefas", {"titulo": "Extra", "oficina": "BET"}),
                           ("oficinas", {"oficina": "BEI"}), ("cancelar", None)):
        await pedir("POST", f"{url}/{caminho}", "enc", 409, json=corpo)


async def test_com_pane_aberta_a_aeronave_sai_indisponivel(pedir, abrir, db, aeronave, contas):
    aeronave_id = aeronave.id
    db.add(nova_pane("BEI", aeronave_id=aeronave_id, criado_por_id=contas["bei"]["usuario"].id))
    await db.commit()
    aberta = await abrir(oficinas=["BET"])
    await _cumprir(pedir, aberta, "bet", "BET")
    await pedir("POST", f"{URL}{aberta['id']}/finalizar", "insp_bet")
    assert await _situacao(db, aeronave_id) == StatusAeronave.INDISPONIVEL


async def test_cartao_extra_reabre_a_parte_de_quem_ja_finalizou(pedir, abrir):
    aberta = await abrir()
    url = f"{URL}{aberta['id']}"
    await _cumprir(pedir, aberta, "bet", "BET")
    await pedir("POST", f"{url}/finalizar", "insp_bet")
    # Depois de finalizar, os cartões travam; os da outra oficina seguem abertos.
    da_bet, da_bei = (next(t["id"] for t in aberta["tarefas"] if t["oficina"] == o) for o in ("BET", "BEI"))
    recusa = await pedir("PUT", f"{URL}tarefas/{da_bet}", "bet", 409, json={"status": "PENDENTE"})
    assert "já finalizou" in recusa["detail"]
    await pedir("PUT", f"{URL}tarefas/{da_bei}", "bei", json={"status": "CONCLUIDA"})

    await pedir("POST", f"{url}/tarefas", "bet", 201, json={"titulo": "Extra"})
    parte = (await pedir("GET", url, "bet"))["partes"][0]
    assert parte["finalizada_em"] is None and parte["finalizada_por"] is None
    await pedir("PUT", f"{URL}tarefas/{da_bet}", "bet", json={"status": "PENDENTE"})
    await pedir("POST", f"{url}/finalizar", "insp_bet", 409)


@pytest.mark.parametrize(("oficinas", "conta", "codigo"), [
    (["BET", "BEI"], "insp_bet", 403), (["BET", "BEI"], "enc", 200), (["BET", "BEI"], "adm", 200),
    (["BET"], "insp_bet", 200), (["BET"], "insp_bei", 403),
])
async def test_cancela_quem_atua_em_todas_as_oficinas_dela(pedir, abrir, oficinas, conta, codigo):
    aberta = await abrir(oficinas=oficinas)
    await pedir("POST", f"{URL}{aberta['id']}/cancelar", conta, codigo)


async def test_observacoes_so_por_oficina_que_participa(pedir, abrir):
    aberta = await abrir(oficinas=["BET"])
    await pedir("PUT", f"{URL}{aberta['id']}", "insp_bei", 403, json={"observacoes": "x"})
    assert (await pedir("PUT", f"{URL}{aberta['id']}", "insp_bet", json={"observacoes": "Nota"}))["observacoes"] == "Nota"


async def test_duas_oficinas_finalizando_juntas_encerram_a_inspecao(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'corrida.db').as_posix()}")
    _register_sqlite_pragmas(engine)
    sessoes = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    async with engine.begin() as con:
        await con.run_sync(Base.metadata.create_all)
    async with sessoes() as s:
        a = Aeronave(serial_number="X", matricula="X", modelo="A-29", status=StatusAeronave.INSPECAO)
        u = Usuario(nome="X", posto="Sgt", funcao="INSPETOR", username="x", senha_hash="x")
        s.add_all([Oficina(sigla=o, nome=o, ativa=True, ordem=n) for n, o in enumerate(("BET", "BEI"))] + [a, u])
        await s.flush()
        inspecoes = [Inspecao(aeronave_id=a.id, aberto_por_id=u.id, vinculos_oficina=[
            InspecaoOficina(oficina=o) for o in ("BET", "BEI")]) for _ in range(6)]
        s.add_all(inspecoes)
        await s.commit()

    async def finalizar(inspecao, oficina):
        async with sessoes() as s:
            await service.finalizar_inspecao(s, inspecao.id, u.id, Escopo.montar(["BET", "BEI"], atua=[oficina]))
            await asyncio.sleep(0.05)  # a outra chega com esta já gravada e ainda sem commit
            await s.commit()

    await asyncio.gather(*(finalizar(i, o) for i in inspecoes for o in ("BET", "BEI")))
    async with sessoes() as s:
        status = list(await s.scalars(select(Inspecao.status)))
        assert (await s.get(Aeronave, a.id)).status == StatusAeronave.DISPONIVEL
    await engine.dispose()
    assert status == ["CONCLUIDA"] * 6


async def test_finalizar_e_acrescentar_juntos_nao_deixam_trabalho_em_inspecao_encerrada(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'corrida2.db').as_posix()}")
    _register_sqlite_pragmas(engine)
    sessoes = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    async with engine.begin() as con:
        await con.run_sync(Base.metadata.create_all)
    async with sessoes() as s:
        a = Aeronave(serial_number="X", matricula="X", modelo="A-29", status=StatusAeronave.INSPECAO)
        u = Usuario(nome="X", posto="Sgt", funcao="INSPETOR", username="x", senha_hash="x")
        s.add_all([Oficina(sigla=o, nome=o, ativa=True, ordem=n) for n, o in enumerate(("BET", "BEI"))] + [a, u])
        await s.flush()
        inspecoes = [Inspecao(aeronave_id=a.id, aberto_por_id=u.id, vinculos_oficina=[InspecaoOficina(oficina="BET")])
                     for _ in range(4)]
        s.add_all(inspecoes)
        await s.commit()
    escopo = Escopo.montar(["BET", "BEI"], atua=["BET", "BEI"])
    gravou = asyncio.Event()

    async def finalizar():
        async with sessoes() as s:
            for i in inspecoes:
                await service.finalizar_inspecao(s, i.id, u.id, escopo)
            gravou.set()
            await asyncio.sleep(0.3)  # os outros chegam com tudo gravado e ainda sem commit
            await s.commit()

    async def dar_trabalho(n, inspecao):
        await gravou.wait()
        async with sessoes() as s:
            with pytest.raises(ConflitoNegocioError):
                if n % 2:
                    await service.incluir_oficina(s, inspecao.id, "BEI", escopo)
                else:
                    await service.adicionar_tarefa_avulsa(s, inspecao.id, InspecaoTarefaCreate(titulo="Extra"), escopo)
                await s.commit()

    await asyncio.gather(finalizar(), *(dar_trabalho(n, i) for n, i in enumerate(inspecoes)))
    async with sessoes() as s:
        assert await s.scalar(select(func.count()).select_from(InspecaoTarefa)) == 0
        assert await s.scalar(select(func.count()).select_from(InspecaoOficina)) == 4
    await engine.dispose()


# ------------------------------------------------------------------ documentos


def _texto(resposta) -> str:
    pdf = pdfium.PdfDocument(resposta.content)
    texto = "\n".join(p.get_textpage().get_text_range() for p in pdf)
    pdf.close()
    return texto


async def test_uma_ordem_para_cada_oficina(pedir, abrir, db, aeronave, criar_conta, contas):
    await criar_equipamentos(db, aeronave)
    await db.commit()
    contas["consulta_tudo"] = await criar_conta(
        consultas=(("BEI", "INSPECOES"), ("BEI", "INVENTARIO"), ("BEI", "VENCIMENTOS")))
    aberta = await abrir()
    url = f"{URL}{aberta['id']}"

    r = await pedir("GET", f"{url}/pdf", "bet")
    assert f"OS_Inspecao_{aberta['id'][:8]}_BET.pdf" in r.headers["content-disposition"]
    texto = _texto(r)
    assert "ELETRÔNICA A-29" in texto and "Rádio" in texto and "SN-BET" in texto
    assert not any(x in texto for x in ("Bateria", "SN-BEI", "TESTE-BEI"))

    da_bei = _texto(await pedir("GET", f"{url}/pdf", "bei"))
    assert "ELÉTRICA A-29" in da_bei and "Bateria" in da_bei and "SN-BEI" in da_bei and "SN-BET" not in da_bei

    # Quem vê as duas escolhe. A janela liberada vale também dentro do documento.
    assert "Informe a oficina" in (await pedir("GET", f"{url}/pdf", "enc", 409))["detail"]
    assert "Bateria" in _texto(await pedir("GET", f"{url}/pdf?oficina=BEI", "enc"))
    so_inspecoes = _texto(await pedir("GET", f"{url}/pdf?oficina=BEI", "consulta"))
    assert "Bateria" in so_inspecoes and "SN-BEI" not in so_inspecoes and "não consulta" in so_inspecoes
    assert "SN-BEI" in _texto(await pedir("GET", f"{url}/pdf?oficina=BEI", "consulta_tudo"))
    await pedir("GET", f"{url}/pdf?oficina=BEI", "bet", 404)


async def test_checklist_so_da_oficina_que_ja_tem_o_seu(pedir, abrir, db, aeronave):
    await criar_equipamentos(db, aeronave)
    await db.commit()
    aberta = await abrir()
    url = f"{URL}{aberta['id']}/checklist"
    texto = _texto(await pedir("GET", url, "bet"))
    assert "CHECKLIST DE ELETRÔNICA" in texto and "SN-BET" in texto and "SN-BEI" not in texto
    assert "ainda não existe" in (await pedir("GET", url, "bei", 404))["detail"]
    partes = (await pedir("GET", f"{URL}{aberta['id']}", "enc"))["partes"]
    assert [(p["oficina"], p["tem_checklist"]) for p in partes] == [("BET", True), ("BEI", False)]


async def test_ordem_de_inspecao_de_que_a_oficina_nao_participa(pedir, abrir):
    aberta = await abrir(oficinas=["BET"])
    for documento in ("pdf", "checklist"):
        await pedir("GET", f"{URL}{aberta['id']}/{documento}", "bei", 404)
    r = await pedir("GET", f"{URL}{aberta['id']}/pdf", "enc")  # só uma participa: não precisa escolher
    assert f"OS_Inspecao_{aberta['id'][:8]}.pdf" in r.headers["content-disposition"]
