"""Pedidos, Calendário, Dashboard e Ciência com duas oficinas (ADR-007, etapa 5)."""

from datetime import timedelta

import pytest
from sqlalchemy import delete, func, select

from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import UsuarioOficina
from app.modules.encarregado.models import EncarregadoCiencia
from app.modules.equipamentos.models import ItemEquipamento, ModeloEquipamento
from app.modules.equipamentos.oficina import oficina_do_pn
from app.modules.inspecoes.models import InspecaoTarefa
from app.modules.vencimentos.models import ControleVencimento, ExecucaoVencimentoHistorico, ProrrogacaoVencimento
from app.shared.core.enums import Janela, StatusAeronave
from app.shared.core.tempo import agora_utc, hoje_local
from scripts.oficinas.registros_teste import criar_contas, criar_equipamentos, criar_inspecao, criar_panes
from tests.apoio import nova_pane

PEDIDOS, CIENCIA = "/pedidos/", "/api/v1/encarregado"
pytestmark = pytest.mark.usefixtures("bei_ativa")


def _consulta(*janelas) -> tuple:
    return tuple(("BEI", j) for j in janelas)


@pytest.fixture
async def aeronave(db) -> Aeronave:
    a = Aeronave(serial_number="SN-CRZ", matricula="CR-01", modelo="A-29", status=StatusAeronave.DISPONIVEL)
    db.add(a)
    await db.commit()
    return a


@pytest.fixture
async def contas(criar_conta) -> dict:
    return {
        "bet": await criar_conta(), "bei": await criar_conta(atua=("BEI",)),
        "consulta": await criar_conta(consultas=_consulta(*Janela)),
        "enc_bet": await criar_conta("ENCARREGADO"), "enc_bei": await criar_conta("ENCARREGADO", atua=("BEI",)),
        "enc_consulta": await criar_conta("ENCARREGADO", consultas=_consulta(*Janela)),
        "enc": await criar_conta("ENCARREGADO", atua=("BET", "BEI")), "adm": await criar_conta("ADMINISTRADOR"),
    }


@pytest.fixture
def pedir(client, contas):
    async def _pedir(metodo, caminho, conta, codigo=200, **campos):
        r = await client.request(metodo, caminho, headers=contas[conta]["headers"], **campos)
        assert r.status_code == codigo, f"{metodo} {caminho}: {r.status_code} {r.text}"
        return r.json() if r.content and "json" in r.headers.get("content-type", "") else r
    return _pedir


@pytest.fixture
async def registros(db, aeronave):
    """Panes, equipamentos e inspeção dos dados fictícios: BET, BEI e em conjunto."""
    fict = await criar_contas(db, "senha-de-teste")
    await criar_panes(db, fict, aeronave)
    await criar_equipamentos(db, aeronave, fict["t.enc"])
    await criar_inspecao(db, fict, aeronave)
    await db.commit()
    return fict


# ------------------------------------------------------------------ Pedidos

@pytest.fixture
def novo_pedido(pedir, aeronave):
    anv = str(aeronave.id)

    async def _novo(numero, pn, conta="enc", codigo=201, **campos):
        corpo = {"numero_pedido": numero, "aeronave_id": anv, "part_number": pn, "nomenclatura": "X"}
        return await pedir("POST", PEDIDOS, conta, codigo, json=corpo | campos)
    return _novo


@pytest.fixture
async def catalogo(db):
    db.add_all(
        ModeloEquipamento(part_number=pn, nome_generico="X", oficina=oficina)
        for pn, oficina in (("RADIO-01", "BET"), ("FAROL-01", "BEI"), ("DK120", "BEI"), ("MISTO-01", "BET"), ("MISTO-02", "BEI"))
    )
    await db.commit()


async def test_o_pn_define_a_oficina_do_pedido(novo_pedido, catalogo):
    assert (await novo_pedido("1", "RADIO-01"))["oficina"] == "BET"
    # Outra versão do mesmo equipamento, e maiúsculas à parte.
    assert (await novo_pedido("2", "farol-09"))["oficina"] == "BEI"
    assert (await novo_pedido("3", "ABRACADEIRA"))["oficina"] is None
    assert (await novo_pedido("4", "FITA", oficina="BEI"))["oficina"] == "BEI"
    assert "é da oficina BET" in (await novo_pedido("5", "RADIO-01", codigo=409, oficina="BEI"))["detail"]
    assert (await novo_pedido("5", "RADIO-01", oficina="BET"))["oficina"] == "BET", "A recusa não gravou o número."


async def test_versoes_do_pn_em_oficinas_diferentes_nao_definem(db, catalogo):
    assert await oficina_do_pn(db, "MISTO-01") == "BET"
    assert await oficina_do_pn(db, "MISTO-03") is None
    assert await oficina_do_pn(db, " dk120 ") == "BEI"


async def test_pedido_para_oficina_em_que_nao_atua_e_recusado(novo_pedido, catalogo):
    assert "é da oficina BEI, e você não atua nela" in (await novo_pedido("1", "FAROL-01", "enc_bet", 403))["detail"]
    await novo_pedido("1", "FITA", "enc_bet", 403, oficina="BEI")
    await novo_pedido("1", "FITA", "bet", 403)
    assert (await novo_pedido("1", "FITA", "enc_bet"))["oficina"] is None


async def test_quem_so_consulta_nao_cria_pedido(db, novo_pedido, contas, criar_conta, catalogo):
    contas["so_consulta"] = conta = await criar_conta("ENCARREGADO", consultas=_consulta(*Janela))
    await db.execute(delete(UsuarioOficina).where(UsuarioOficina.usuario_id == conta["usuario"].id))
    await db.commit()
    assert "não atua em nenhuma" in (await novo_pedido("1", "FITA", "so_consulta", 403))["detail"]


async def test_com_uma_so_ativa_o_pedido_e_dela(client, criar_conta, db, aeronave):
    from sqlalchemy import update

    from app.modules.oficinas.models import Oficina
    await db.execute(update(Oficina).where(Oficina.sigla == "BEI").values(ativa=False))
    conta = await criar_conta("ENCARREGADO")
    r = await client.post(PEDIDOS, headers=conta["headers"], json={
        "numero_pedido": "9", "aeronave_id": str(aeronave.id), "part_number": "FITA", "nomenclatura": "X"})
    assert r.status_code == 201 and r.json()["oficina"] == "BET"


@pytest.fixture
async def tres_pedidos(novo_pedido, catalogo) -> dict[str, str]:
    return {
        "BET": (await novo_pedido("TESTE-BET", "RADIO-01"))["id"], "BEI": (await novo_pedido("TESTE-BEI", "FAROL-01"))["id"],
        "LIVRE": (await novo_pedido("TESTE-LIVRE", "FITA"))["id"],
    }


@pytest.mark.parametrize("conta, ve", [
    ("bet", {"TESTE-BET", "TESTE-LIVRE"}), ("bei", {"TESTE-BEI", "TESTE-LIVRE"}),
    ("consulta", {"TESTE-BET", "TESTE-BEI", "TESTE-LIVRE"}), ("enc", {"TESTE-BET", "TESTE-BEI", "TESTE-LIVRE"}),
])
async def test_cada_um_ve_os_pedidos_da_sua_oficina_e_os_sem_oficina(client, contas, pedir, tres_pedidos, conta, ve):
    r = await client.get(PEDIDOS, headers=contas[conta]["headers"])
    assert {p["numero_pedido"] for p in r.json()} == ve and r.headers["X-Total-Count"] == str(len(ve))
    assert (await pedir("GET", PEDIDOS + "resumo", conta))["total"] == len(ve)
    exportado = (await pedir("GET", PEDIDOS + "export", conta)).text
    assert {n for n in ("TESTE-BET", "TESTE-BEI", "TESTE-LIVRE") if n in exportado} == ve
    for marca, id_ in tres_pedidos.items():
        await pedir("GET", PEDIDOS + id_, conta, 200 if f"TESTE-{marca}" in ve else 404)


async def test_o_seletor_mantem_os_pedidos_sem_oficina(pedir, tres_pedidos):
    lista = await pedir("GET", PEDIDOS, "enc", params={"oficina": "BEI"})
    assert {p["numero_pedido"] for p in lista} == {"TESTE-BEI", "TESTE-LIVRE"}


@pytest.mark.parametrize("conta, alvo, codigo", [
    ("enc_bet", "BEI", 404), ("enc_consulta", "BEI", 403), ("enc_bet", "LIVRE", 200), ("enc_bei", "LIVRE", 200),
])
async def test_so_altera_pedido_de_onde_atua(pedir, tres_pedidos, conta, alvo, codigo):
    url = PEDIDOS + tres_pedidos[alvo]
    await pedir("PUT", url, conta, codigo, json={"quantidade": 2})
    await pedir("POST", url + "/atender", conta, codigo)
    await pedir("POST", url + "/cancelar", conta, 409 if codigo == 200 else codigo, json={"motivo": "teste"})
    await pedir("DELETE", url, conta, 204 if codigo == 200 else codigo)
    await pedir("POST", url + "/restaurar", conta, codigo)


async def test_o_numero_e_unico_para_as_duas(novo_pedido, tres_pedidos):
    assert "Já existe" in (await novo_pedido("TESTE-BET", "FITA", "enc_bei", 409))["detail"]


async def test_trocar_o_pn_revê_a_oficina(pedir, tres_pedidos):
    url = PEDIDOS + tres_pedidos["LIVRE"]
    assert (await pedir("PUT", url, "enc", json={"part_number": "FAROL-01"}))["oficina"] == "BEI"
    # P/N desconhecido não apaga a oficina que já estava; em branco, sim.
    assert (await pedir("PUT", url, "enc", json={"part_number": "FITA"}))["oficina"] == "BEI"
    assert (await pedir("PUT", url, "enc", json={"part_number": "FITA", "oficina": None}))["oficina"] is None
    await pedir("PUT", url, "enc_bet", 403, json={"part_number": "FAROL-01"})
    assert (await pedir("GET", url, "enc"))["part_number"] == "FITA"


# ------------------------------------------------------------------ Calendário

@pytest.mark.parametrize("conta, vencimentos", [
    ("bet", ["BET"]), ("bei", ["BEI"]), ("consulta", ["BEI", "BET"]), ("enc", ["BEI", "BET"]),
])
async def test_calendario_filtra_so_os_vencimentos(pedir, registros, conta, vencimentos):
    hoje = hoje_local()
    periodo = {"start_date": f"{hoje}T00:00:00Z", "end_date": f"{hoje + timedelta(days=300)}T00:00:00Z"}
    eventos = await pedir("GET", "/api/v1/calendario/eventos", conta, params=periodo)
    assert [e["oficina"] for e in eventos if e["source"] == "vencimento"] == vencimentos
    # A previsão da inspeção é da aeronave.
    assert [e["title"] for e in eventos if e["source"] == "inspecao"] == ["DPE CR-01 TESTE"]


async def test_vencimentos_do_mesmo_dia_ficam_separados_por_oficina(db, pedir, registros):
    dia = hoje_local() + timedelta(days=5)
    for controle in await db.scalars(select(ControleVencimento)):
        controle.data_vencimento = dia
    await db.commit()
    eventos = await pedir("GET", "/api/v1/calendario/eventos", "enc", params={
        "start_date": f"{hoje_local()}T00:00:00Z", "end_date": f"{dia + timedelta(days=1)}T00:00:00Z"})
    vencimentos = [e for e in eventos if e["source"] == "vencimento"]
    assert {(e["oficina"], e["title"]) for e in vencimentos} == {
        ("BET", "Venc. CR-01 TESTE-BET TESTE"), ("BEI", "Venc. CR-01 TESTE-BEI TESTE")}
    assert len({e["id"] for e in vencimentos}) == 2


# ------------------------------------------------------------------ Dashboard

async def test_dashboard_soma_as_oficinas_e_mostra_a_parte_de_cada(db, pedir, registros, aeronave):
    db.add_all([
        nova_pane("BET", "BEI", aeronave_id=aeronave.id, descricao="resolvida", status="RESOLVIDA",
                  data_conclusao=agora_utc(), criado_por_id=registros["t.enc"].id),
        nova_pane("BEI", aeronave_id=aeronave.id, descricao="excluída", ativo=False, criado_por_id=registros["t.enc"].id),
    ])
    await db.commit()
    resumo = await pedir("GET", "/dashboard/resumo", "enc")
    # Três abertas: BET, BEI e em conjunto, que entra na parte das duas.
    assert resumo["panes"]["total_abertas"] == 3 and resumo["panes"]["total_resolvidas_mes"] == 1
    assert resumo["panes"]["por_oficina"] == {
        "BET": {"abertas": 2, "resolvidas_mes": 1}, "BEI": {"abertas": 2, "resolvidas_mes": 1}}
    assert sorted(len(p["oficinas"]) for p in resumo["panes"]["panes_criticas"]) == [1, 1, 2]
    venc = resumo["vencimentos"]
    assert (venc["ok"], venc["vencendo"]) == (1, 1)
    assert venc["por_oficina"]["BET"]["ok"] == 1 and venc["por_oficina"]["BEI"]["vencendo"] == 1
    assert {m["oficina"] for m in resumo["movimentacoes_recentes"]} == {"BET", "BEI"}
    assert resumo["inspecoes_ativas"][0]["oficinas"] == [
        {"oficina": "BET", "situacao": "PENDENTE"}, {"oficina": "BEI", "situacao": "PENDENTE"}]


async def test_dashboard_mostra_a_inspecao_cumprida_so_a_supervisao(db, pedir, registros):
    from sqlalchemy import update

    from app.modules.inspecoes.models import InspecaoTarefa
    await db.execute(update(InspecaoTarefa).where(InspecaoTarefa.oficina == "BET").values(status="CONCLUIDA"))
    await db.commit()
    vistas = {c: [{p["oficina"]: p["situacao"] for p in i["oficinas"]}
                  for i in (await pedir("GET", "/dashboard/resumo", c))["inspecoes_ativas"]]
              for c in ("bet", "bei", "enc_bet", "enc_bei", "enc", "adm")}
    bet, bei = {"BET": "A_FINALIZAR"}, {"BEI": "PENDENTE"}
    assert vistas == {"bet": [], "bei": [bei], "enc_bet": [bet], "enc_bei": [bei], "enc": [bet | bei], "adm": [bet | bei]}


async def test_dashboard_so_conta_o_que_a_pessoa_ve(pedir, registros, criar_conta, contas):
    # Só consulta os Vencimentos da BEI: as panes e o inventário dela continuam de fora.
    contas["parcial"] = await criar_conta(consultas=_consulta("VENCIMENTOS"))
    resumo = await pedir("GET", "/dashboard/resumo", "parcial")
    assert resumo["panes"]["total_abertas"] == 2 and list(resumo["panes"]["por_oficina"]) == ["BET"]
    assert list(resumo["vencimentos"]["por_oficina"]) == ["BET", "BEI"]
    assert "TESTE-BEI" not in str(resumo["movimentacoes_recentes"])
    seletor = await pedir("GET", "/dashboard/resumo", "enc", params={"oficina": "BEI"})
    assert seletor["panes"]["total_abertas"] == 2 and list(seletor["panes"]["por_oficina"]) == ["BEI"]


@pytest.mark.parametrize("conta, panes, tarefas, vencendo", [("bet", 2, 2, 0), ("bei", 2, 1, 1), ("enc", 3, 3, 1)])
async def test_frota_do_celular_segue_o_acesso(pedir, registros, conta, panes, tarefas, vencendo):
    [anv] = await pedir("GET", "/dashboard/frota", conta)
    assert (anv["panes_abertas"], anv["tarefas_pendentes"], anv["vencimentos_vencendo"]) == (panes, tarefas, vencendo)
    assert anv["inspecoes_ativas"] == 1 and anv["slots_vazios"] == 0


async def test_posicao_vazia_conta_so_para_quem_ve(db, pedir, registros):
    from app.modules.equipamentos.models import Instalacao
    item = await db.scalar(select(ItemEquipamento).where(ItemEquipamento.numero_serie == "SN-BEI"))
    inst = await db.scalar(select(Instalacao).where(Instalacao.item_id == item.id))
    inst.data_remocao = hoje_local()
    await db.commit()
    assert [(await pedir("GET", "/dashboard/frota", c))[0]["slots_vazios"] for c in ("bet", "bei", "enc")] == [0, 1, 1]


# ------------------------------------------------------------------ Ciência

@pytest.fixture
async def alteracoes(db, registros, aeronave):
    """As seis origens, uma por oficina, e uma pane em conjunto que a BEI resolveu."""
    autor = registros["t.enc"].id
    agora = agora_utc() - timedelta(minutes=1)
    for oficina in ("BET", "BEI"):
        db.add(nova_pane(oficina, aeronave_id=aeronave.id, descricao=f"TESTE-{oficina} pane", status="RESOLVIDA",
                         data_conclusao=agora, criado_por_id=autor, concluido_por_id=autor))
        controle = await db.scalar(
            select(ControleVencimento).join(ItemEquipamento).where(ItemEquipamento.numero_serie == f"SN-{oficina}"))
        db.add_all([
            ExecucaoVencimentoHistorico(
                controle_id=controle.id, data_execucao=hoje_local(), data_vencimento_calculada=hoje_local(),
                periodicidade_meses=12, executado_por_id=autor, registrado_em=agora),
            ProrrogacaoVencimento(
                controle_id=controle.id, numero_documento="1", data_concessao=hoje_local(), registrado_por_id=autor,
                data_nova_vencimento=hoje_local(), dias_adicionais=1, ativo=True, created_at=agora),
        ])
    db.add(nova_pane("BET", "BEI", aeronave_id=aeronave.id, descricao="TESTE-CONJUNTO", status="RESOLVIDA",
                     oficina_resolveu="BEI", data_conclusao=agora, criado_por_id=autor, concluido_por_id=autor))
    from app.modules.equipamentos.models import Instalacao
    for inst in await db.scalars(select(Instalacao)):
        inst.data_remocao, inst.removido_em = hoje_local(), agora
    for tarefa in await db.scalars(select(InspecaoTarefa).where(InspecaoTarefa.obrigatoria.is_(True))):
        tarefa.status, tarefa.data_execucao, tarefa.executado_por_id = "CONCLUIDA", agora, autor
    await db.commit()


def _por_oficina(resposta) -> dict:
    itens = [i for lista in resposta["itens_por_categoria"].values() for i in lista]
    return {o: sorted((i["categoria"], i["evento"]) for i in itens if i["oficina"] == o) for o in {i["oficina"] for i in itens}}


SEIS = sorted([
    ("PANES", "CONCLUSAO"), ("INSPECAO", "EXECUCAO"), ("INVENTARIO", "INSTALACAO"), ("INVENTARIO", "REMOCAO"),
    ("VENCIMENTOS", "EXECUCAO"), ("VENCIMENTOS", "PRORROGACAO"),
])


async def test_ciencia_segue_a_oficina_do_registro(pedir, alteracoes):
    da_bei = sorted([*SEIS, ("PANES", "CONCLUSAO")])  # e a em conjunto, que ela resolveu
    assert _por_oficina(await pedir("GET", CIENCIA + "/pendentes", "bet")) == {"BET": SEIS}
    assert _por_oficina(await pedir("GET", CIENCIA + "/pendentes", "bei")) == {"BEI": da_bei}
    todas = await pedir("GET", CIENCIA + "/pendentes", "enc")
    assert _por_oficina(todas) == {"BET": SEIS, "BEI": da_bei} and todas["total"] == 13
    uma = await pedir("GET", CIENCIA + "/pendentes", "enc", params={"oficina": "BET"})
    assert _por_oficina(uma) == {"BET": SEIS} and uma["totais_por_categoria"]["INVENTARIO"] == 2


async def test_ciencia_so_de_onde_atua(db, pedir, alteracoes):
    pendentes = await pedir("GET", CIENCIA + "/pendentes", "enc")
    da_bei = [i for lista in pendentes["itens_por_categoria"].values() for i in lista if i["oficina"] == "BEI"]
    for item in da_bei:
        chave = {k: item[k] for k in ("categoria", "evento", "registro_id")}
        await pedir("POST", CIENCIA + "/ciencia", "enc_bet", 404, json=chave)
        await pedir("POST", CIENCIA + "/ciencia", "enc_consulta", 403, json=chave)
        ciencia = await pedir("POST", CIENCIA + "/ciencia", "enc_bei", json=chave)
        # Repetir continua sem criar outra, e quem não vê a oficina não descobre que ela existe.
        await pedir("POST", CIENCIA + "/ciencia", "enc_bet", 404, json=chave)
        await pedir("DELETE", f"{CIENCIA}/ciencia/{ciencia['id']}", "enc_bet", 404)
        await pedir("DELETE", f"{CIENCIA}/ciencia/{ciencia['id']}", "enc_consulta", 403)
        await pedir("DELETE", f"{CIENCIA}/ciencia/{ciencia['id']}", "enc_bei", 204)
    assert await db.scalar(select(func.count(EncarregadoCiencia.id))) == 0


async def test_lote_vale_para_uma_oficina_por_vez(db, pedir, alteracoes):
    ate = (await pedir("GET", CIENCIA + "/pendentes", "enc"))["consultado_em"]
    lote = {"categoria": "PANES", "ate": ate}
    assert "Informe a oficina" in (await pedir("POST", CIENCIA + "/ciencia/lote", "enc", 409, json=lote))["detail"]
    await pedir("POST", CIENCIA + "/ciencia/lote", "enc_consulta", 403, json=lote | {"oficina": "BEI"})
    da_bet = (await pedir("POST", CIENCIA + "/ciencia/lote", "enc", json=lote | {"oficina": "BET"}))["ids"]
    assert len(da_bet) == 1
    restam = await pedir("GET", CIENCIA + "/pendentes", "enc")
    assert [i["oficina"] for i in restam["itens_por_categoria"]["PANES"]] == ["BEI", "BEI"]
    # Quem atua em uma só não precisa dizer qual.
    da_bei = (await pedir("POST", CIENCIA + "/ciencia/lote", "enc_bei", json=lote))["ids"]
    assert len(da_bei) == 2
    # Desfazer só alcança o que é da oficina de quem desfaz.
    await pedir("POST", CIENCIA + "/ciencia/lote/desfazer", "enc_bet", 204, json={"ids": da_bei + da_bet})
    assert await db.scalar(select(func.count(EncarregadoCiencia.id))) == 2
