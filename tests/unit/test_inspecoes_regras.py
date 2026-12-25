"""
tests/unit/test_inspecoes_regras.py
Regras da Etapa 7 das correções (LC-37 e LC-60 a LC-67).
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from reportlab.platypus import Paragraph
from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.aeronaves.service import alternar_status_aeronave
from app.modules.auth.models import Usuario
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.inspecoes import pdf_service, schemas, service
from app.modules.inspecoes.models import Inspecao
from tests.apoio import BET, cartoes, nova_pane
from app.shared.core.enums import StatusAeronave, StatusTarefaInspecao
from tests.unit.test_inspecoes_refatoracao import (
    criar_aeronave_teste,
    criar_tipo_com_tarefas,
    criar_usuario_teste,
)

CONCLUIDA = StatusTarefaInspecao.CONCLUIDA


async def abrir(db: AsyncSession, usuario: Usuario, aeronave: Aeronave, tipo_id: uuid.UUID, **dados) -> Inspecao:
    return await service.abrir_inspecao(
        db, schemas.InspecaoCreate(aeronave_id=aeronave.id, tipos_inspecao_ids=[tipo_id], **dados), usuario.id, escopo=BET
    )


async def lancar(db: AsyncSession, tarefa, usuario: Usuario, **dados):
    dados = {"status": CONCLUIDA, **dados}
    return await service.atualizar_tarefa_inspecao(
        db, tarefa.id, schemas.InspecaoTarefaUpdate(**dados), usuario_padrao_id=usuario.id, escopo=BET
    )


@pytest.fixture
def textos_do_pdf(monkeypatch) -> list[str]:
    """Textos entregues ao ReportLab, na ordem em que entram no documento."""
    textos: list[str] = []

    class ParagraphEspiao(Paragraph):
        def __init__(self, texto, *args, **kwargs):
            textos.append(texto)
            super().__init__(texto, *args, **kwargs)

    monkeypatch.setattr(pdf_service, "Paragraph", ParagraphEspiao)
    return textos


# ------------------------------------------------------------------ #
#  LC-60 e LC-65 — documentos em PDF
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_pdf_aceita_qualquer_texto_digitado(db: AsyncSession, textos_do_pdf: list[str]):
    usuario = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    texto = '<b>aberto & "sem fim" <img src="C:/segredo.png"/> <para> tensão < 28 V\nsegunda linha'
    inspecao = await abrir(db, usuario, aeronave, tipo.id, observacoes=texto)
    await service.adicionar_tarefa_avulsa(
        db, inspecao.id, schemas.InspecaoTarefaCreate(titulo="</b><i>extra", descricao=texto), escopo=BET
    )
    await lancar(db, (await cartoes(db, inspecao))[0], usuario, observacao_execucao=texto)

    _, ordem = await pdf_service.gerar_pdf_ordem_inspecao(db, inspecao.id, escopo=BET)
    _, checklist = await pdf_service.gerar_pdf_checklist_inspecao(db, inspecao.id, escopo=BET)

    assert ordem.startswith(b"%PDF-") and checklist.startswith(b"%PDF-")
    assert not any("<img" in t for t in textos_do_pdf)
    assert any("tensão &lt; 28 V<br/>segunda linha" in t for t in textos_do_pdf)


@pytest.mark.asyncio
async def test_pdf_com_texto_maior_que_uma_pagina(db: AsyncSession):
    usuario = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    inspecao = await abrir(db, usuario, aeronave, tipo.id, observacoes="observação longa " * 1000)
    await lancar(db, (await cartoes(db, inspecao))[0], usuario, observacao_execucao="execução detalhada " * 400)

    assert (await pdf_service.gerar_pdf_ordem_inspecao(db, inspecao.id, escopo=BET))[1].startswith(b"%PDF-")


@pytest.mark.asyncio
async def test_pdf_mostra_nome_na_falta_de_trigrama_e_hora_local(db: AsyncSession, textos_do_pdf: list[str]):
    usuario = await criar_usuario_teste(db)
    usuario.trigrama = None
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=2)
    # 1h em UTC ainda é a noite do dia anterior na unidade.
    inspecao = await abrir(
        db, usuario, aeronave, tipo.id, data_inicio=datetime(2026, 5, 10, 1, 0, tzinfo=timezone.utc)
    )
    tarefa, segunda = (await cartoes(db, inspecao))
    await lancar(db, tarefa, usuario)
    tarefa.data_execucao = datetime(2026, 5, 11, 1, 30, tzinfo=timezone.utc)
    await lancar(db, segunda, usuario, status=StatusTarefaInspecao.NA)

    await pdf_service.gerar_pdf_ordem_inspecao(db, inspecao.id, escopo=BET)

    assert not any("None" in t for t in textos_do_pdf)
    assert f"<b>{usuario.nome}</b>" in textos_do_pdf
    assert "09/05/2026" in textos_do_pdf
    assert "10/05/2026 22:30" in textos_do_pdf
    # A tarefa N/A saía com as caixas em branco, como se estivesse pendente.
    assert any("NÃO APLICÁVEL" in t for t in textos_do_pdf)
    assert not any("NOk" in t for t in textos_do_pdf)


@pytest.mark.asyncio
async def test_pdf_lista_inventario_na_ordem_da_tela(db: AsyncSession, textos_do_pdf: list[str]):
    usuario = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    modelo = ModeloEquipamento(part_number=f"PN-{uuid.uuid4().hex[:6]}", nome_generico="Rádio", oficina="BET")
    db.add(modelo)
    await db.flush()
    for nome, sistema, ordem in [("SEM-ORDEM", "AAA", None), ("SEGUNDO", "ZZZ", 2), ("PRIMEIRO", "ZZZ", 1)]:
        slot = SlotInventario(nome_posicao=nome, posicao_xlsx=nome, sistema=sistema, modelo_id=modelo.id, ordem_exibicao=ordem)
        item = ItemEquipamento(modelo_id=modelo.id, numero_serie=f"SN-{nome}")
        db.add_all([slot, item])
        await db.flush()
        db.add(Instalacao(
            item_id=item.id, slot_id=slot.id, aeronave_id=aeronave.id,
            data_instalacao=date(2026, 1, 1), usuario_id=usuario.id,
        ))
    inspecao = await abrir(db, usuario, aeronave, tipo.id)

    await pdf_service.gerar_pdf_ordem_inspecao(db, inspecao.id, escopo=BET)

    nomes = [t for t in textos_do_pdf if t in ("PRIMEIRO", "SEGUNDO", "SEM-ORDEM")]
    assert nomes == ["PRIMEIRO", "SEGUNDO", "SEM-ORDEM"]
    assert "<b>S/N no SAA29</b>" in textos_do_pdf


# ------------------------------------------------------------------ #
#  LC-37 e LC-61 — lista paginada e exportação completa
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_lista_informa_o_total_e_exportacao_nao_corta(client: AsyncClient, usuario_e_token: dict, db: AsyncSession):
    usuario = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    await db.execute(insert(Inspecao), [
        {"aeronave_id": aeronave.id, "aberto_por_id": usuario.id, "status": "CONCLUIDA"}
        for _ in range(service.LIMITE_MAXIMO_LISTAGEM + 5)
    ])
    await db.flush()
    filtro = f"aeronave_id={aeronave.id}"
    headers = usuario_e_token["headers"]

    vistos: set[str] = set()
    for skip in (0, 100, 200):
        pagina = await client.get(f"/inspecoes/?{filtro}&skip={skip}&limit=100", headers=headers)
        assert pagina.headers["X-Total-Count"] == "205"
        vistos |= {i["id"] for i in pagina.json()}
    assert len(vistos) == 205

    export = await client.get(f"/inspecoes/export?{filtro}", headers=headers)
    assert len(export.text.strip().splitlines()) == 206


# ------------------------------------------------------------------ #
#  LC-62 — tarefa desativada e tipo sem tarefas
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_tarefa_desativada_nao_entra_em_inspecao_nova(db: AsyncSession):
    usuario = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    tipo, templates = await criar_tipo_com_tarefas(db, obrigatorias=2)
    desativada = templates[0].tarefa_catalogo_id
    await service.atualizar_tarefa_catalogo(db, desativada, schemas.TarefaCatalogoUpdate(ativa=False), escopo=BET)

    inspecao = await abrir(db, usuario, aeronave, tipo.id)

    assert [t.tarefa_catalogo_id for t in (await cartoes(db, inspecao))] == [templates[1].tarefa_catalogo_id]
    assert (await service.contar_tarefas_por_tipo(db, escopo=BET))[tipo.id] == {"BET": 1}


@pytest.mark.asyncio
async def test_tipo_sem_tarefas_avisa_mas_abre_e_conclui(client: AsyncClient, usuario_e_token: dict, db: AsyncSession):
    usuario = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    tipo = await service.criar_tipo_inspecao(
        db, schemas.TipoInspecaoCreate(codigo=f"VAZIO-{uuid.uuid4().hex[:6]}", nome="Sem tarefas")
    )

    inspecao = await abrir(db, usuario, aeronave, tipo.id)
    assert (await cartoes(db, inspecao)) == []
    concluida = await service.finalizar_inspecao(db, inspecao.id, usuario.id, escopo=BET)
    assert concluida.status == "CONCLUIDA"

    tipos = (await client.get("/inspecoes/tipos", headers=usuario_e_token["headers"])).json()
    assert next(t for t in tipos if t["id"] == str(tipo.id))["total_tarefas"] == 0


# ------------------------------------------------------------------ #
#  LC-63 — aeronave estocada
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
@pytest.mark.parametrize("com_pane", [False, True])
async def test_aeronave_estocada_volta_a_estocada(db: AsyncSession, com_pane: bool):
    usuario = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    aeronave.status = StatusAeronave.ESTOCADA
    if com_pane:
        db.add(nova_pane(aeronave_id=aeronave.id, criado_por_id=usuario.id, descricao="Pane antiga"))
    tipo1, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    tipo2, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    primeira = await abrir(db, usuario, aeronave, tipo1.id)
    segunda = await abrir(db, usuario, aeronave, tipo2.id)

    await service.cancelar_inspecao(db, primeira.id, usuario.id, escopo=BET)
    assert aeronave.status == StatusAeronave.INSPECAO
    await service.cancelar_inspecao(db, segunda.id, usuario.id, escopo=BET)

    assert aeronave.status == StatusAeronave.ESTOCADA
    assert aeronave.status_anterior_inspecao is None


@pytest.mark.asyncio
async def test_estocada_inativada_durante_a_inspecao_reativa_como_estocada(db: AsyncSession):
    usuario = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    aeronave.status = StatusAeronave.ESTOCADA
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    inspecao = await abrir(db, usuario, aeronave, tipo.id)

    await alternar_status_aeronave(db, aeronave.id)
    await service.cancelar_inspecao(db, inspecao.id, usuario.id, escopo=BET)
    assert aeronave.status == StatusAeronave.INATIVA
    await alternar_status_aeronave(db, aeronave.id)

    assert aeronave.status == StatusAeronave.ESTOCADA


# ------------------------------------------------------------------ #
#  LC-64 — autoria
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_cancelamento_registra_autor_e_data(client: AsyncClient, usuario_e_token: dict, db: AsyncSession):
    quem_abriu = await criar_usuario_teste(db)
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    inspecao = await abrir(db, quem_abriu, aeronave, tipo.id)

    resp = await client.post(f"/inspecoes/{inspecao.id}/cancelar", headers=usuario_e_token["headers"])

    assert resp.status_code == 200
    dados = resp.json()
    assert dados["cancelado_por_id"] == dados["cancelado_por"]["id"] != str(quem_abriu.id)
    assert dados["aeronave"]["status"] == "DISPONIVEL"
    quando = datetime.fromisoformat(dados["data_cancelamento"])
    assert abs(datetime.now(timezone.utc) - quando) < timedelta(minutes=1)
    assert inspecao.data_conclusao is None


@pytest.mark.asyncio
async def test_lancamento_por_outro_militar_guarda_executor_e_lancador(db: AsyncSession):
    lancador = await criar_usuario_teste(db)
    executor = await criar_usuario_teste(db, funcao="MANTENEDOR")
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=2)
    tarefa, propria = (await cartoes(db, await abrir(db, lancador, aeronave, tipo.id)))

    em_nome = await lancar(db, tarefa, lancador, executado_por_id=executor.id)
    assert (em_nome.executado_por.id, em_nome.lancado_por.id) == (executor.id, lancador.id)

    sozinho = await lancar(db, propria, executor)
    assert sozinho.executado_por_id == sozinho.lancado_por_id == executor.id

    # Corrigir só o executor mantém a data e troca quem lançou.
    data = sozinho.data_execucao
    corrigida = await lancar(db, propria, lancador, executado_por_id=lancador.id)
    assert (corrigida.executado_por.id, corrigida.lancado_por.id) == (lancador.id, lancador.id)
    assert corrigida.data_execucao == data

    desfeita = await lancar(db, propria, lancador, status=StatusTarefaInspecao.PENDENTE)
    assert (desfeita.executado_por_id, desfeita.lancado_por_id, desfeita.data_execucao) == (None, None, None)


@pytest.mark.asyncio
async def test_observacao_editavel_depois_que_o_executor_sai_do_efetivo(db: AsyncSession):
    lancador = await criar_usuario_teste(db)
    executor = await criar_usuario_teste(db, funcao="MANTENEDOR")
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    tarefa = (await cartoes(db, await abrir(db, lancador, aeronave, tipo.id)))[0]
    await lancar(db, tarefa, executor)
    executor.ativo = False
    await db.flush()

    editada = await lancar(db, tarefa, lancador, executado_por_id=executor.id, observacao_execucao="Conferido")

    assert editada.observacao_execucao == "Conferido"
    assert editada.executado_por_id == editada.lancado_por_id == executor.id


@pytest.mark.asyncio
async def test_inspetor_pode_executar_tarefa(db: AsyncSession):
    """Decidido em 22/12/2026 (LC-108): vale o nome de quem executou."""
    inspetor = await criar_usuario_teste(db, funcao="INSPETOR")
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)
    tarefa = (await cartoes(db, await abrir(db, inspetor, aeronave, tipo.id)))[0]

    assert (await lancar(db, tarefa, inspetor)).executado_por_id == inspetor.id


# ------------------------------------------------------------------ #
#  LC-93 — hora local na API
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_datas_gravadas_em_utc_e_devolvidas_com_fuso(client: AsyncClient, usuario_e_token: dict, db: AsyncSession):
    aeronave = await criar_aeronave_teste(db)
    tipo, _ = await criar_tipo_com_tarefas(db, obrigatorias=1)

    resp = await client.post("/inspecoes/", headers=usuario_e_token["headers"], json={
        "aeronave_id": str(aeronave.id), "tipos_inspecao_ids": [str(tipo.id)],
        "data_inicio": "2026-05-10T12:00:00-03:00",
    })

    assert resp.status_code == 201
    inspecao_id = uuid.UUID(resp.json()["id"])
    db.expire_all()
    gravada = (await db.execute(select(Inspecao.data_inicio).where(Inspecao.id == inspecao_id))).scalar_one()
    assert gravada.replace(tzinfo=None) == datetime(2026, 5, 10, 15, 0)
    detalhe = (await client.get(f"/inspecoes/{inspecao_id}", headers=usuario_e_token["headers"])).json()
    assert detalhe["data_inicio"] == "2026-05-10T12:00:00-03:00"
