"""
tests/unit/test_encarregado.py
Testes do módulo Encarregado — Ciência de Alterações
(feature_encarregado_ciencia.md v2.0, §10).
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.auth.security import hash_senha
from app.modules.encarregado import service
from app.modules.encarregado.models import EncarregadoCiencia
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.equipamentos.schemas import AjusteInventarioCreate
from app.modules.equipamentos.service import ajustar_inventario_item
from app.modules.inspecoes.models import Inspecao, InspecaoTarefa
from app.modules.panes.models import Pane
from tests.apoio import ELT, nova_pane
from app.modules.vencimentos.models import (
    ControleVencimento,
    ExecucaoVencimentoHistorico,
    ProrrogacaoVencimento,
    TipoControle,
)
from app.shared.core.enums import CategoriaCiencia, EventoCiencia, StatusAeronave, StatusPane, StatusTarefaInspecao

ENDPOINT_PENDENTES = "/api/v1/encarregado/pendentes"
ENDPOINT_CIENCIA = "/api/v1/encarregado/ciencia"


# ------------------------------------------------------------------ #
#  Helpers de fixture (construção direta via ORM, fora da API)
# ------------------------------------------------------------------ #

async def _criar_usuario(db: AsyncSession, funcao: str = "MANTENEDOR") -> Usuario:
    suffix = uuid.uuid4().hex[:8]
    usuario = Usuario(
        nome=f"Usuario Enc {suffix}",
        posto="Sgt",
        especialidade="ELT",
        funcao=funcao,
        ramal="2500",
        trigrama=suffix[:3].upper(),
        username=f"enc_{funcao.lower()}_{suffix}",
        senha_hash=hash_senha("senha_teste_123"),
    )
    db.add(usuario)
    await db.flush()
    return usuario


async def _criar_aeronave(db: AsyncSession) -> Aeronave:
    suffix = uuid.uuid4().hex[:8].upper()
    aeronave = Aeronave(
        serial_number=f"SN-ENC-{suffix}",
        matricula=f"EN-{suffix[:6]}",
        modelo="A-29",
        status=StatusAeronave.DISPONIVEL,
        data_inicio_operacao=date(2020, 1, 1),
    )
    db.add(aeronave)
    await db.flush()
    return aeronave


async def _criar_pane_resolvida(
    db: AsyncSession, aeronave_id: uuid.UUID, usuario_id: uuid.UUID,
    data_conclusao: datetime, ativo: bool = True,
) -> Pane:
    pane = nova_pane(
        id=uuid.uuid4(),
        aeronave_id=aeronave_id,
        status=StatusPane.RESOLVIDA.value,
        descricao="Falha no rádio VHF",
        observacao_conclusao="Substituído o módulo defeituoso",
        ativo=ativo,
        criado_por_id=usuario_id,
        concluido_por_id=usuario_id,
        data_conclusao=data_conclusao,
    )
    db.add(pane)
    await db.flush()
    return pane


async def _criar_tarefa_concluida(
    db: AsyncSession, aeronave_id: uuid.UUID, usuario_id: uuid.UUID, data_execucao: datetime,
) -> InspecaoTarefa:
    inspecao = Inspecao(id=uuid.uuid4(), aeronave_id=aeronave_id, aberto_por_id=usuario_id)
    db.add(inspecao)
    await db.flush()

    tarefa = InspecaoTarefa(
        id=uuid.uuid4(),
        inspecao_id=inspecao.id,
        ordem=1,
        titulo="Verificação do sistema hidráulico",
        status=StatusTarefaInspecao.CONCLUIDA.value,
        executado_por_id=usuario_id,
        data_execucao=data_execucao,
        oficina="ELT",
    )
    db.add(tarefa)
    await db.flush()
    return tarefa


async def _criar_instalacao(
    db: AsyncSession, aeronave_id: uuid.UUID, usuario_id: uuid.UUID | None,
    data_instalacao: date, criado_em: datetime,
    data_remocao: date | None = None, removido_em: datetime | None = None,
) -> Instalacao:
    """Cada chamada cria modelo/slot/item próprios — evita colidir com a
    UNIQUE parcial (slot_id, aeronave_id) WHERE data_remocao IS NULL."""
    suffix = uuid.uuid4().hex[:8]
    modelo = ModeloEquipamento(id=uuid.uuid4(), part_number=f"PN-ENC-{suffix}", nome_generico="RADIO VHF", oficina="ELT")
    db.add(modelo)
    await db.flush()
    slot = SlotInventario(
        id=uuid.uuid4(), nome_posicao=f"MDP-{suffix[:4]}", sistema="CEI",
        posicao_xlsx=f"MDP-{suffix[:4]}", modelo_id=modelo.id,
    )
    db.add(slot)
    await db.flush()
    item = ItemEquipamento(id=uuid.uuid4(), modelo_id=modelo.id, numero_serie=f"SN-ENC-{suffix}")
    db.add(item)
    await db.flush()

    instalacao = Instalacao(
        id=uuid.uuid4(),
        item_id=item.id,
        aeronave_id=aeronave_id,
        slot_id=slot.id,
        usuario_id=usuario_id,
        data_instalacao=data_instalacao,
        data_remocao=data_remocao,
        removido_em=removido_em,
    )
    db.add(instalacao)
    await db.flush()
    # `created_at` (timestamp do evento de INSTALACAO) tem default server-side
    # — sobrescrito aqui para controlar o momento do evento nos testes.
    instalacao.created_at = criado_em
    await db.flush()
    return instalacao


async def _criar_controle_vencimento(
    db: AsyncSession, aeronave_id: uuid.UUID, usuario_id: uuid.UUID,
) -> ControleVencimento:
    suffix = uuid.uuid4().hex[:8]
    modelo = ModeloEquipamento(id=uuid.uuid4(), part_number=f"PN-VENC-{suffix}", nome_generico="TRANSPONDER", oficina="ELT")
    db.add(modelo)
    await db.flush()
    slot = SlotInventario(
        id=uuid.uuid4(), nome_posicao=f"XPD-{suffix[:4]}", sistema="CEI",
        posicao_xlsx=f"XPD-{suffix[:4]}", modelo_id=modelo.id,
    )
    db.add(slot)
    await db.flush()
    item = ItemEquipamento(id=uuid.uuid4(), modelo_id=modelo.id, numero_serie=f"SN-VENC-{suffix}")
    db.add(item)
    await db.flush()
    instalacao = Instalacao(
        id=uuid.uuid4(), item_id=item.id, aeronave_id=aeronave_id, slot_id=slot.id,
        usuario_id=usuario_id, data_instalacao=date.today(),
    )
    db.add(instalacao)
    await db.flush()

    tipo_controle = TipoControle(id=uuid.uuid4(), nome=f"TC-{suffix[:6]}")
    db.add(tipo_controle)
    await db.flush()

    controle = ControleVencimento(id=uuid.uuid4(), item_id=item.id, tipo_controle_id=tipo_controle.id)
    db.add(controle)
    await db.flush()
    return controle


async def _criar_execucao_vencimento(
    db: AsyncSession, controle_id: uuid.UUID, usuario_id: uuid.UUID, registrado_em: datetime,
) -> ExecucaoVencimentoHistorico:
    execucao = ExecucaoVencimentoHistorico(
        id=uuid.uuid4(),
        controle_id=controle_id,
        data_execucao=date.today(),
        data_vencimento_calculada=date.today() + timedelta(days=365),
        periodicidade_meses=12,
        executado_por_id=usuario_id,
        registrado_em=registrado_em,
    )
    db.add(execucao)
    await db.flush()
    return execucao


async def _criar_prorrogacao(
    db: AsyncSession, controle_id: uuid.UUID, usuario_id: uuid.UUID,
    criado_em: datetime, ativo: bool = True,
) -> ProrrogacaoVencimento:
    prorrogacao = ProrrogacaoVencimento(
        id=uuid.uuid4(),
        controle_id=controle_id,
        numero_documento=f"DOC-{uuid.uuid4().hex[:6]}",
        data_concessao=date.today(),
        data_nova_vencimento=date.today() + timedelta(days=180),
        dias_adicionais=180,
        registrado_por_id=usuario_id,
        ativo=ativo,
    )
    db.add(prorrogacao)
    await db.flush()
    prorrogacao.created_at = criado_em
    await db.flush()
    return prorrogacao


def _ids_por_categoria(dados: dict, categoria: str) -> set[str]:
    return {item["registro_id"] for item in dados["itens_por_categoria"][categoria]}


# ------------------------------------------------------------------ #
#  1. Agregação por categoria (inclui o discriminador de evento)
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_agregacao_por_categoria(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db, funcao="MANTENEDOR")
    aeronave = await _criar_aeronave(db)
    agora = datetime.now(timezone.utc)

    pane = await _criar_pane_resolvida(db, aeronave.id, ator.id, data_conclusao=agora - timedelta(days=1))
    tarefa = await _criar_tarefa_concluida(db, aeronave.id, ator.id, data_execucao=agora - timedelta(days=1))
    # Uma única instalação, já removida: gera 2 eventos (INSTALACAO + REMOCAO)
    # com o mesmo registro_id — é exatamente a correção §2.2 da spec.
    instalacao = await _criar_instalacao(
        db, aeronave.id, ator.id,
        data_instalacao=date.today() - timedelta(days=10),
        criado_em=agora - timedelta(days=9),
        data_remocao=date.today() - timedelta(days=1),
        removido_em=agora - timedelta(days=1),
    )
    controle = await _criar_controle_vencimento(db, aeronave.id, ator.id)
    execucao = await _criar_execucao_vencimento(db, controle.id, ator.id, registrado_em=agora - timedelta(days=1))
    prorrogacao = await _criar_prorrogacao(db, controle.id, ator.id, criado_em=agora - timedelta(days=1))

    resposta = await client.get(ENDPOINT_PENDENTES, headers=usuario_encarregado_e_token["headers"])
    assert resposta.status_code == 200
    dados = resposta.json()

    # >= 6, não ==: a suíte completa reaproveita a mesma conexão SQLite entre
    # testes (conftest.py documenta o quirk de SAVEPOINT/rollback do
    # aiosqlite), então outro teste pode deixar registros residuais no
    # mesmo banco em memória. A asserção relevante é a de membership abaixo,
    # que confirma os 6 eventos desta fixture especificamente.
    assert dados["total"] >= 6

    assert pane.id.hex in _ids_por_categoria(dados, "PANES")
    assert tarefa.id.hex in _ids_por_categoria(dados, "INSPECAO")

    eventos_inventario = {
        (item["registro_id"], item["evento"]) for item in dados["itens_por_categoria"]["INVENTARIO"]
    }
    assert (instalacao.id.hex, "INSTALACAO") in eventos_inventario
    assert (instalacao.id.hex, "REMOCAO") in eventos_inventario

    eventos_vencimentos = {
        (item["registro_id"], item["evento"]) for item in dados["itens_por_categoria"]["VENCIMENTOS"]
    }
    assert (execucao.id.hex, "EXECUCAO") in eventos_vencimentos
    assert (prorrogacao.id.hex, "PRORROGACAO") in eventos_vencimentos


# ------------------------------------------------------------------ #
#  2. Sem prazo e sem corte escondido (LC-73)
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_item_antigo_continua_ate_receber_ciencia(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    antiga = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc) - timedelta(days=400)
    )

    resposta = await client.get(ENDPOINT_PENDENTES, headers=usuario_encarregado_e_token["headers"])
    assert antiga.id.hex in _ids_por_categoria(resposta.json(), "PANES")


@pytest.mark.asyncio
async def test_total_conta_o_que_passa_do_limite(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict, monkeypatch,
):
    monkeypatch.setattr(service, "LIMITE_POR_CATEGORIA", 2)
    headers = usuario_encarregado_e_token["headers"]
    antes = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()

    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    for dias in range(3):
        await _criar_pane_resolvida(
            db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc) - timedelta(days=dias)
        )

    dados = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    assert len(dados["itens_por_categoria"]["PANES"]) == 2
    assert dados["totais_por_categoria"]["PANES"] == antes["totais_por_categoria"]["PANES"] + 3
    assert dados["total"] == sum(dados["totais_por_categoria"].values())


@pytest.mark.asyncio
async def test_carga_inicial_sem_autor_nao_e_alteracao(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    """A carga vem do SILOMS: não há o que transcrever. A remoção feita depois,
    por um usuário, aparece."""
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    agora = datetime.now(timezone.utc)
    carga = await _criar_instalacao(
        db, aeronave.id, None, data_instalacao=date(2026, 1, 1), criado_em=agora - timedelta(days=5),
        data_remocao=agora.date(), removido_em=agora - timedelta(hours=1),
    )
    carga.removido_por_id = ator.id
    await db.flush()

    dados = (await client.get(ENDPOINT_PENDENTES, headers=usuario_encarregado_e_token["headers"])).json()
    eventos = [i for i in dados["itens_por_categoria"]["INVENTARIO"] if i["registro_id"] == carga.id.hex]
    assert [(e["evento"], e["responsavel_trigrama"]) for e in eventos] == [("REMOCAO", ator.trigrama)]


# ------------------------------------------------------------------ #
#  3. Ciência oculta o item
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_ciencia_oculta_item_da_lista_de_pendentes(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc) - timedelta(days=1)
    )

    headers = usuario_encarregado_e_token["headers"]
    resposta_antes = await client.get(ENDPOINT_PENDENTES, headers=headers)
    assert pane.id.hex in _ids_por_categoria(resposta_antes.json(), "PANES")

    resposta_ciencia = await client.post(
        ENDPOINT_CIENCIA,
        headers=headers,
        json={"categoria": "PANES", "evento": "CONCLUSAO", "registro_id": pane.id.hex},
    )
    assert resposta_ciencia.status_code == 200

    resposta_depois = await client.get(ENDPOINT_PENDENTES, headers=headers)
    assert pane.id.hex not in _ids_por_categoria(resposta_depois.json(), "PANES")


# ------------------------------------------------------------------ #
#  4. Idempotência (RN-ENC-03)
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_dar_ciencia_e_idempotente(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc) - timedelta(days=1)
    )

    headers = usuario_encarregado_e_token["headers"]
    payload = {"categoria": "PANES", "evento": "CONCLUSAO", "registro_id": pane.id.hex}

    primeira = await client.post(ENDPOINT_CIENCIA, headers=headers, json=payload)
    segunda = await client.post(ENDPOINT_CIENCIA, headers=headers, json=payload)

    assert primeira.status_code == 200
    assert segunda.status_code == 200
    assert primeira.json()["id"] == segunda.json()["id"]

    total = (
        await db.execute(
            select(func.count()).select_from(EncarregadoCiencia).where(
                EncarregadoCiencia.categoria == "PANES",
                EncarregadoCiencia.registro_id == pane.id.hex,
            )
        )
    ).scalar_one()
    assert total == 1


# ------------------------------------------------------------------ #
#  5. Desfazer (RN-ENC-04)
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_desfazer_ciencia_traz_item_de_volta(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc) - timedelta(days=1)
    )

    headers = usuario_encarregado_e_token["headers"]
    resposta_ciencia = await client.post(
        ENDPOINT_CIENCIA, headers=headers,
        json={"categoria": "PANES", "evento": "CONCLUSAO", "registro_id": pane.id.hex},
    )
    ciencia_id = resposta_ciencia.json()["id"]

    resposta_undo = await client.delete(f"{ENDPOINT_CIENCIA}/{ciencia_id}", headers=headers)
    assert resposta_undo.status_code == 204

    resposta_depois = await client.get(ENDPOINT_PENDENTES, headers=headers)
    assert pane.id.hex in _ids_por_categoria(resposta_depois.json(), "PANES")


# ------------------------------------------------------------------ #
#  6. RBAC
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_rbac_leitura_aberta_escrita_restrita(
    client: AsyncClient, db: AsyncSession, usuario_mantenedor_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc) - timedelta(days=1)
    )

    # MANTENEDOR: leitura permitida.
    resposta_get = await client.get(ENDPOINT_PENDENTES, headers=usuario_mantenedor_e_token["headers"])
    assert resposta_get.status_code == 200

    # MANTENEDOR: escrita negada (RBAC restringe a ENCARREGADO/ADMINISTRADOR).
    resposta_post = await client.post(
        ENDPOINT_CIENCIA,
        headers=usuario_mantenedor_e_token["headers"],
        json={"categoria": "PANES", "evento": "CONCLUSAO", "registro_id": pane.id.hex},
    )
    assert resposta_post.status_code == 403

    # Não autenticado: 401.
    resposta_anonima = await client.get(ENDPOINT_PENDENTES)
    assert resposta_anonima.status_code == 401


# ------------------------------------------------------------------ #
#  7. Read-only (RN-ENC-05) — snapshot antes/depois do fluxo completo
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_modulo_nao_altera_tabelas_de_origem(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc) - timedelta(days=1)
    )

    async def _snapshot_pane() -> dict:
        atualizado = await db.get(Pane, pane.id)
        return {
            "status": atualizado.status,
            "ativo": atualizado.ativo,
            "descricao": atualizado.descricao,
            "observacao_conclusao": atualizado.observacao_conclusao,
            "data_conclusao": atualizado.data_conclusao,
            "updated_at": atualizado.updated_at,
        }

    antes = await _snapshot_pane()

    headers = usuario_encarregado_e_token["headers"]
    resposta_get = await client.get(ENDPOINT_PENDENTES, headers=headers)
    resposta_post = await client.post(
        ENDPOINT_CIENCIA, headers=headers,
        json={"categoria": "PANES", "evento": "CONCLUSAO", "registro_id": pane.id.hex},
    )
    ciencia_id = resposta_post.json()["id"]
    resposta_delete = await client.delete(f"{ENDPOINT_CIENCIA}/{ciencia_id}", headers=headers)

    assert resposta_get.status_code == 200
    assert resposta_post.status_code == 200
    assert resposta_delete.status_code == 204

    depois = await _snapshot_pane()
    assert antes == depois


# ------------------------------------------------------------------ #
#  8. Soft delete de panes (RN-ENC-06)
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_pane_excluida_nao_aparece_em_pendentes(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane_excluida = await _criar_pane_resolvida(
        db, aeronave.id, ator.id,
        data_conclusao=datetime.now(timezone.utc) - timedelta(days=1),
        ativo=False,
    )

    resposta = await client.get(ENDPOINT_PENDENTES, headers=usuario_encarregado_e_token["headers"])
    assert pane_excluida.id.hex not in _ids_por_categoria(resposta.json(), "PANES")


# ------------------------------------------------------------------ #
#  9. Serial que saiu na troca (LC-72)
# ------------------------------------------------------------------ #

async def _trocar_na_posicao(
    db: AsyncSession, anterior: Instalacao, usuario_id: uuid.UUID, em: datetime,
) -> Instalacao:
    """Troca o item da posição, como faz o Inventário: remoção e instalação
    no mesmo instante e no mesmo dia."""
    anterior.data_remocao = em.date()
    anterior.removido_em = em
    anterior.removido_por_id = usuario_id
    await db.flush()
    velho = await db.get(ItemEquipamento, anterior.item_id)
    item = ItemEquipamento(
        id=uuid.uuid4(), modelo_id=velho.modelo_id, numero_serie=f"SN-NOVO-{uuid.uuid4().hex[:6]}"
    )
    db.add(item)
    await db.flush()
    nova = Instalacao(
        id=uuid.uuid4(), item_id=item.id, aeronave_id=anterior.aeronave_id, slot_id=anterior.slot_id,
        usuario_id=usuario_id, data_instalacao=em.date(), created_at=em,
    )
    db.add(nova)
    await db.flush()
    return nova


async def _sn(db: AsyncSession, instalacao: Instalacao) -> str:
    return (await db.get(ItemEquipamento, instalacao.item_id)).numero_serie


@pytest.mark.asyncio
async def test_trocas_no_mesmo_dia_mostram_o_serial_que_saiu(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    """Instalação e duas trocas no mesmo dia: cada cartão mostra o serial certo."""
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    agora = datetime.now(timezone.utc)
    primeira = await _criar_instalacao(
        db, aeronave.id, ator.id, data_instalacao=agora.date(), criado_em=agora - timedelta(minutes=30)
    )
    segunda = await _trocar_na_posicao(db, primeira, ator.id, agora - timedelta(minutes=20))
    terceira = await _trocar_na_posicao(db, segunda, ator.id, agora - timedelta(minutes=10))

    dados = (await client.get(ENDPOINT_PENDENTES, headers=usuario_encarregado_e_token["headers"])).json()
    detalhes = {
        i["registro_id"]: i["detalhe"] for i in dados["itens_por_categoria"]["INVENTARIO"]
        if i["evento"] == "INSTALACAO"
    }
    sn1, sn2, sn3 = await _sn(db, primeira), await _sn(db, segunda), await _sn(db, terceira)
    assert detalhes[primeira.id.hex] == f"Entrou: S/N {sn1}"
    assert detalhes[segunda.id.hex] == f"Saiu: S/N {sn1} → Entrou: S/N {sn2}"
    assert detalhes[terceira.id.hex] == f"Saiu: S/N {sn2} → Entrou: S/N {sn3}"


@pytest.mark.asyncio
async def test_remocao_antiga_sem_momento_usa_o_dia(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    agora = datetime.now(timezone.utc)
    antiga = await _criar_instalacao(
        db, aeronave.id, ator.id, data_instalacao=date(2026, 1, 1), criado_em=agora - timedelta(days=9)
    )
    nova = await _trocar_na_posicao(db, antiga, ator.id, agora)
    antiga.removido_em = None
    await db.flush()

    dados = (await client.get(ENDPOINT_PENDENTES, headers=usuario_encarregado_e_token["headers"])).json()
    detalhe = next(
        i["detalhe"] for i in dados["itens_por_categoria"]["INVENTARIO"] if i["registro_id"] == nova.id.hex
    )
    assert detalhe == f"Saiu: S/N {await _sn(db, antiga)} → Entrou: S/N {await _sn(db, nova)}"


# ------------------------------------------------------------------ #
#  10. Ciência só do que existe (LC-74)
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
@pytest.mark.parametrize("categoria, evento, esperado", [
    ("PANES", "CONCLUSAO", 404),        # registro inexistente
    ("PANES", "PRORROGACAO", 409),      # evento de outra categoria
    ("INVENTARIO", "CONCLUSAO", 409),
])
async def test_ciencia_recusa_o_que_nao_existe(
    client: AsyncClient, usuario_encarregado_e_token: dict, categoria: str, evento: str, esperado: int,
):
    resposta = await client.post(
        ENDPOINT_CIENCIA, headers=usuario_encarregado_e_token["headers"],
        json={"categoria": categoria, "evento": evento, "registro_id": uuid.uuid4().hex},
    )
    assert resposta.status_code == esperado, resposta.text


@pytest.mark.asyncio
async def test_ciencia_recusa_pane_excluida(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc), ativo=False
    )
    resposta = await client.post(
        ENDPOINT_CIENCIA, headers=usuario_encarregado_e_token["headers"],
        json={"categoria": "PANES", "evento": "CONCLUSAO", "registro_id": pane.id.hex},
    )
    assert resposta.status_code == 404


# ------------------------------------------------------------------ #
#  11. Ciência em lote (LC-73)
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_lote_da_ciencia_so_na_categoria_e_no_que_estava_na_tela(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict, monkeypatch,
):
    monkeypatch.setattr(service, "LIMITE_POR_CATEGORIA", 2)
    monkeypatch.setattr(service, "TAMANHO_LOTE", 2)
    headers = usuario_encarregado_e_token["headers"]
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    agora = datetime.now(timezone.utc)
    vistas = [
        await _criar_pane_resolvida(db, aeronave.id, ator.id, data_conclusao=agora - timedelta(days=d))
        for d in (1, 2, 200)
    ]
    tarefa = await _criar_tarefa_concluida(db, aeronave.id, ator.id, data_execucao=agora - timedelta(days=1))

    tela = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    depois_da_tela = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc) + timedelta(seconds=2)
    )

    lote = await client.post(
        f"{ENDPOINT_CIENCIA}/lote", headers=headers,
        json={"categoria": "PANES", "ate": tela["consultado_em"]},
    )
    assert lote.status_code == 200, lote.text
    assert len(lote.json()["ids"]) == tela["totais_por_categoria"]["PANES"] >= len(vistas)

    dados = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    assert _ids_por_categoria(dados, "PANES") == {depois_da_tela.id.hex}
    assert tarefa.id.hex in _ids_por_categoria(dados, "INSPECAO")

    # Desfazer devolve tudo, e repetir não dá erro.
    for _ in range(2):
        desfeito = await client.post(
            f"{ENDPOINT_CIENCIA}/lote/desfazer", headers=headers, json={"ids": lote.json()["ids"]}
        )
        assert desfeito.status_code == 204
    dados = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    assert dados["totais_por_categoria"]["PANES"] == tela["totais_por_categoria"]["PANES"] + 1


@pytest.mark.asyncio
@pytest.mark.parametrize("rota, corpo", [
    ("lote", {"categoria": "PANES", "ate": "2026-12-23T10:00:00-03:00"}),
    ("lote/desfazer", {"ids": [str(uuid.uuid4())]}),
])
async def test_lote_e_restrito_ao_encarregado(
    client: AsyncClient, usuario_mantenedor_e_token: dict, rota: str, corpo: dict,
):
    resposta = await client.post(
        f"{ENDPOINT_CIENCIA}/{rota}", headers=usuario_mantenedor_e_token["headers"], json=corpo
    )
    assert resposta.status_code == 403


# ------------------------------------------------------------------ #
#  12. Horário com fuso (LC-93)
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_horario_sai_no_fuso_da_unidade(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane = await _criar_pane_resolvida(
        db, aeronave.id, ator.id, data_conclusao=datetime(2026, 12, 23, 1, 30, tzinfo=timezone.utc)
    )
    dados = (await client.get(ENDPOINT_PENDENTES, headers=usuario_encarregado_e_token["headers"])).json()
    data = next(i["data_evento"] for i in dados["itens_por_categoria"]["PANES"] if i["registro_id"] == pane.id.hex)
    assert data == "2026-12-22T22:30:00-03:00"


# ------------------------------------------------------------------ #
#  13. Motivo, observação e um cartão por troca
# ------------------------------------------------------------------ #

def _cartoes(dados: dict, *instalacoes: Instalacao) -> list[tuple[str, str]]:
    """(evento, detalhe) dos cartões destas instalações, do mais antigo para o mais novo."""
    ids = {i.id.hex for i in instalacoes}
    return [
        (c["evento"], c["detalhe"]) for c in reversed(dados["itens_por_categoria"]["INVENTARIO"])
        if c["registro_id"] in ids
    ]


async def _gravadas(db: AsyncSession, *instalacoes: Instalacao) -> dict[tuple[str, str], tuple]:
    linhas = await db.execute(
        select(EncarregadoCiencia.registro_id, EncarregadoCiencia.evento,
               EncarregadoCiencia.motivo, EncarregadoCiencia.observacao)
        .where(EncarregadoCiencia.registro_id.in_([i.id.hex for i in instalacoes]))
    )
    return {(r, e): (m, o) for r, e, m, o in linhas}


async def _troca_do_inventario(db: AsyncSession) -> tuple[Instalacao, Instalacao]:
    """Troca feita pelo próprio serviço do Inventário, sobre uma peça da carga inicial."""
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    velha = await _criar_instalacao(
        db, aeronave.id, None, data_instalacao=date(2026, 1, 1), criado_em=datetime(2026, 1, 1, tzinfo=timezone.utc)
    )
    resposta = await ajustar_inventario_item(
        db, AjusteInventarioCreate(aeronave_id=aeronave.id, slot_id=velha.slot_id, numero_serie_real="SN-QUE-ENTROU"),
        ELT, ator.id,
    )
    assert resposta.sucesso, resposta.mensagem
    await db.refresh(velha)
    nova = await db.scalar(
        select(Instalacao).where(Instalacao.slot_id == velha.slot_id, Instalacao.data_remocao.is_(None))
    )
    return velha, nova


@pytest.mark.asyncio
async def test_troca_e_um_cartao_e_a_ciencia_vale_para_as_duas_pecas(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    headers = usuario_encarregado_e_token["headers"]
    velha, nova = await _troca_do_inventario(db)
    antes = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    assert _cartoes(antes, velha, nova) == [
        ("INSTALACAO", f"Saiu: S/N {await _sn(db, velha)} → Entrou: S/N SN-QUE-ENTROU")
    ]

    corpo = {"categoria": "INVENTARIO", "evento": "INSTALACAO", "registro_id": nova.id.hex,
             "motivo": "PANE_CONFIRMADA", "observacao": "  Sem áudio na fonia  "}
    primeira = await client.post(ENDPOINT_CIENCIA, headers=headers, json=corpo)
    assert primeira.status_code == 200, primeira.text
    assert len(primeira.json()["ids"]) == 2
    esperado = ("PANE_CONFIRMADA", "Sem áudio na fonia")
    assert await _gravadas(db, velha, nova) == {
        (velha.id.hex, "REMOCAO"): esperado, (nova.id.hex, "INSTALACAO"): esperado,
    }
    depois = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    assert _cartoes(depois, velha, nova) == []

    # Repetir igual não dá erro.
    assert (await client.post(ENDPOINT_CIENCIA, headers=headers, json=corpo)).json() == primeira.json()

    # Desfazer devolve o cartão único, e não um para cada peça.
    desfeito = await client.post(
        f"{ENDPOINT_CIENCIA}/lote/desfazer", headers=headers, json={"ids": primeira.json()["ids"]}
    )
    assert desfeito.status_code == 204
    de_volta = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    assert _cartoes(de_volta, velha, nova) == _cartoes(antes, velha, nova)

    # Depois da ciência, outro motivo não troca o que está gravado, e avisa.
    assert (await client.post(ENDPOINT_CIENCIA, headers=headers, json=corpo)).status_code == 200
    outro = await client.post(ENDPOINT_CIENCIA, headers=headers, json={**corpo, "motivo": "CORRECAO_SN"})
    assert outro.status_code == 409 and "não foi gravado" in outro.text


@pytest.mark.asyncio
async def test_remover_e_instalar_depois_sao_dois_cartoes(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    """A peça retirada por um tempo e devolvida: cada passo tem o seu motivo."""
    headers = usuario_encarregado_e_token["headers"]
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    agora = datetime.now(timezone.utc)
    antes = await _criar_instalacao(
        db, aeronave.id, None, data_instalacao=date(2026, 1, 1), criado_em=agora - timedelta(days=9),
        data_remocao=agora.date(), removido_em=agora - timedelta(minutes=5),
    )
    volta = Instalacao(
        id=uuid.uuid4(), item_id=antes.item_id, aeronave_id=aeronave.id, slot_id=antes.slot_id,
        usuario_id=ator.id, data_instalacao=agora.date(), created_at=agora,
    )
    db.add(volta)
    await db.flush()
    sn = await _sn(db, antes)
    dados = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    assert _cartoes(dados, antes, volta) == [("REMOCAO", f"Saiu: S/N {sn}"), ("INSTALACAO", f"Entrou: S/N {sn}")]

    resposta = await client.post(ENDPOINT_CIENCIA, headers=headers, json={
        "categoria": "INVENTARIO", "evento": "REMOCAO", "registro_id": antes.id.hex, "motivo": "RETIRADA_TEMPORARIA"})
    assert len(resposta.json()["ids"]) == 1
    assert await _gravadas(db, antes, volta) == {(antes.id.hex, "REMOCAO"): ("RETIRADA_TEMPORARIA", None)}


@pytest.mark.asyncio
async def test_peca_que_saiu_nao_some_se_a_que_entrou_ja_tem_ciencia(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict,
):
    """Ciência dada antes desta mudança, só na instalação: a remoção continua na lista."""
    velha, nova = await _troca_do_inventario(db)
    categoria, evento = CategoriaCiencia.INVENTARIO, EventoCiencia.INSTALACAO
    await service.registrar_ciencias(db, [(categoria, evento, nova.id.hex)], usuario_encarregado_e_token["usuario"].id)
    dados = (await client.get(ENDPOINT_PENDENTES, headers=usuario_encarregado_e_token["headers"])).json()
    assert _cartoes(dados, velha, nova) == [("REMOCAO", f"Saiu: S/N {await _sn(db, velha)}")]


@pytest.mark.asyncio
async def test_lote_leva_o_que_foi_escrito_e_conta_cartoes(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict, monkeypatch,
):
    monkeypatch.setattr(service, "LIMITE_POR_CATEGORIA", 1)  # o total vem da contagem
    headers = usuario_encarregado_e_token["headers"]
    com_motivo, sem_nada = await _troca_do_inventario(db), await _troca_do_inventario(db)
    tela = (await client.get(ENDPOINT_PENDENTES, headers=headers)).json()
    corpo = {"categoria": "INVENTARIO", "ate": tela["consultado_em"], "anotacoes": [
        {"evento": "INSTALACAO", "registro_id": com_motivo[1].id.hex, "motivo": "TROCA_EXPERIMENTAL"}]}
    lote = await client.post(f"{ENDPOINT_CIENCIA}/lote", headers=headers, json=corpo)
    assert lote.status_code == 200, lote.text
    assert lote.json()["itens"] == tela["totais_por_categoria"]["INVENTARIO"]
    assert len(lote.json()["ids"]) >= lote.json()["itens"] + 2
    assert set((await _gravadas(db, *com_motivo)).values()) == {("TROCA_EXPERIMENTAL", None)}
    assert len(await _gravadas(db, *com_motivo)) == len(await _gravadas(db, *sem_nada)) == 2
    assert set((await _gravadas(db, *sem_nada)).values()) == {(None, None)}

    # O cartão escrito já saiu da lista: avisa em vez de perder o texto.
    repetido = await client.post(f"{ENDPOINT_CIENCIA}/lote", headers=headers, json=corpo)
    assert repetido.status_code == 409


@pytest.mark.asyncio
@pytest.mark.parametrize("extra, esperado", [
    ({"observacao": "Transcrito na ficha 12"}, 200),
    ({"observacao": "   "}, 200),
    ({"observacao": "x" * 501}, 422),
    ({"motivo": "PANE_CONFIRMADA"}, 422),  # o motivo é só do inventário
    ({"motivo": "QUALQUER"}, 422),
])
async def test_observacao_vale_para_todas_e_motivo_so_para_o_inventario(
    client: AsyncClient, db: AsyncSession, usuario_encarregado_e_token: dict, extra: dict, esperado: int,
):
    ator = await _criar_usuario(db)
    aeronave = await _criar_aeronave(db)
    pane = await _criar_pane_resolvida(db, aeronave.id, ator.id, data_conclusao=datetime.now(timezone.utc))
    resposta = await client.post(
        ENDPOINT_CIENCIA, headers=usuario_encarregado_e_token["headers"],
        json={"categoria": "PANES", "evento": "CONCLUSAO", "registro_id": pane.id.hex, **extra},
    )
    assert resposta.status_code == esperado, resposta.text
    if esperado == 200:
        assert resposta.json()["observacao"] == (extra["observacao"].strip() or None)
