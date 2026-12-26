"""
tests/unit/test_dashboard.py
Suite de testes TDD para o módulo de Dashboard Central.

Metodologia:
    - Escrito ANTES da implementação do service.py (TDD — Red phase)
    - Usa banco SQLite in-memory via fixture `db` do conftest.py
    - Testa cada função de service de forma isolada
    - Testa o endpoint REST via `client_autenticado`
"""

import uuid
import pytest
from datetime import date, datetime, timezone, timedelta
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from httpx import AsyncClient

import app.modules.dashboard.service as service
from app.modules.dashboard.schemas import (
    DashboardResumo, PanesSummary, VencimentosSummary,
    InspecaoAtiva, FrotaSummary,
)
from app.shared.core.escopo import Escopo
from tests.apoio import ELT

# ---------------------------------------------------------------------------
# Helpers para criação de dados de teste
# ---------------------------------------------------------------------------

async def _criar_aeronave(db: AsyncSession, matricula: str, status: str = "DISPONIVEL"):
    from app.modules.aeronaves.models import Aeronave
    from datetime import date as date_type
    aeronave = Aeronave(
        matricula=matricula,
        serial_number=f"SN-{matricula}-{uuid.uuid4().hex[:4]}",
        modelo="A-29",
        status=status,
        data_inicio_operacao=date_type(2020, 1, 1),
    )
    db.add(aeronave)
    await db.flush()
    return aeronave


async def _criar_usuario(db: AsyncSession, username: str = None):
    from app.modules.auth.models import Usuario
    from app.modules.auth.security import hash_senha
    usuario = Usuario(
        nome="Teste Dashboard",
        posto="Sgt",
        funcao="MANTENEDOR",
        username=username or f"test_{uuid.uuid4().hex[:6]}",
        senha_hash=hash_senha("senha123"),
    )
    db.add(usuario)
    await db.flush()
    return usuario


async def _criar_pane(db: AsyncSession, aeronave_id, criado_por_id,
                      status: str = "ABERTA", dias_atras: int = 0,
                      sistema_ata_id=None, descricao: str = "Falha de teste"):
    from tests.apoio import nova_pane
    data = datetime.now(timezone.utc) - timedelta(days=dias_atras)
    pane = nova_pane(
        aeronave_id=aeronave_id,
        status=status,
        descricao=descricao,
        criado_por_id=criado_por_id,
        data_abertura=data,
        sistema_ata_id=sistema_ata_id,
    )
    if status == "RESOLVIDA":
        pane.data_conclusao = data + timedelta(hours=2)
    db.add(pane)
    await db.flush()
    return pane


async def _criar_sistema_ata(db: AsyncSession, descricao: str = "Ar Condicionado"):
    from app.modules.panes.models import SistemaAta
    sistema = SistemaAta(codigo=f"AT{uuid.uuid4().hex[:6]}", descricao=descricao)
    db.add(sistema)
    await db.flush()
    return sistema


async def _criar_instalacao(db: AsyncSession, aeronave_id,
                            criado_em: datetime | None = None,
                            removido_em: datetime | None = None):
    from app.modules.equipamentos.models import (
        ModeloEquipamento, SlotInventario, ItemEquipamento, Instalacao,
    )
    suffix = uuid.uuid4().hex[:8]
    modelo = ModeloEquipamento(part_number=f"PN-{suffix}", nome_generico=f"Equip-{suffix}", oficina="ELT")
    db.add(modelo)
    await db.flush()
    slot = SlotInventario(
        nome_posicao=f"SLOT-{suffix}", sistema="CEI",
        posicao_xlsx=f"SLOT-{suffix}", modelo_id=modelo.id,
    )
    db.add(slot)
    await db.flush()
    item = ItemEquipamento(modelo_id=modelo.id, numero_serie=f"SN-{suffix}")
    db.add(item)
    await db.flush()

    criado_em = criado_em or datetime.now(timezone.utc)
    instalacao = Instalacao(
        item_id=item.id,
        aeronave_id=aeronave_id,
        slot_id=slot.id,
        data_instalacao=criado_em.date(),
        created_at=criado_em,
    )
    if removido_em is not None:
        instalacao.data_remocao = removido_em.date()
        instalacao.removido_em = removido_em
    db.add(instalacao)
    await db.flush()
    return instalacao


async def _criar_inspecao(db: AsyncSession, aeronave_id, aberto_por_id,
                          status: str = "ABERTA", cartoes=(("ELT", "PENDENTE"),), finalizadas=(), dpe=None):
    from app.modules.inspecoes.models import Inspecao, InspecaoOficina, InspecaoTarefa
    inspecao = Inspecao(
        aeronave_id=aeronave_id,
        status=status,
        aberto_por_id=aberto_por_id,
        data_fim_prevista=dpe,
        vinculos_oficina=[
            InspecaoOficina(oficina=o, finalizada_em=datetime.now(timezone.utc) if o in finalizadas else None)
            for o in ("ELT", "ELE")
        ],
        tarefas=[
            InspecaoTarefa(oficina=o, ordem=n, titulo=f"Cartão {n}", status=s, obrigatoria=n > 0)
            for n, (o, s) in enumerate(cartoes)
        ],
    )
    db.add(inspecao)
    await db.flush()
    return inspecao


async def _criar_slot_com_instalacao(
    db: AsyncSession, aeronave_id,
    *, data_vencimento: date | None = None, prorrogado_para: date | None = None,
):
    """Cria modelo/slot/item/instalação ATIVA para a aeronave e, opcionalmente,
    um controle de vencimento (com prorrogação ativa) vinculado ao item — setup
    mínimo para testar os contadores de vencimento."""
    from app.modules.equipamentos.models import ModeloEquipamento, SlotInventario, ItemEquipamento, Instalacao
    from app.modules.vencimentos.models import (
        ControleVencimento, EquipamentoControle, ProrrogacaoVencimento, TipoControle,
    )

    suffix = uuid.uuid4().hex[:8]
    modelo = ModeloEquipamento(part_number=f"PN-{suffix}", nome_generico=f"Equip-{suffix}", oficina="ELT")
    db.add(modelo)
    await db.flush()
    slot = SlotInventario(
        nome_posicao=f"SLOT-{suffix}", sistema="CEI",
        posicao_xlsx=f"SLOT-{suffix}", modelo_id=modelo.id,
    )
    db.add(slot)
    await db.flush()
    item = ItemEquipamento(modelo_id=modelo.id, numero_serie=f"SN-{suffix}")
    db.add(item)
    await db.flush()
    instalacao = Instalacao(
        item_id=item.id, aeronave_id=aeronave_id, slot_id=slot.id,
        data_instalacao=date(2024, 1, 1),
    )
    db.add(instalacao)
    await db.flush()

    controle = None
    if data_vencimento is not None:
        tipo = TipoControle(nome=f"TC-{suffix}", descricao="Tipo de teste")
        db.add(tipo)
        await db.flush()
        db.add(EquipamentoControle(modelo_id=modelo.id, tipo_controle_id=tipo.id, periodicidade_meses=12))
        controle = ControleVencimento(
            item_id=item.id, tipo_controle_id=tipo.id,
            data_vencimento=data_vencimento, status="OK",
        )
        db.add(controle)
        await db.flush()

        if prorrogado_para is not None:
            db.add(ProrrogacaoVencimento(
                controle_id=controle.id, numero_documento="AT-1",
                data_concessao=date.today(), data_nova_vencimento=prorrogado_para,
                dias_adicionais=30, ativo=True,
            ))
            await db.flush()

    return instalacao, controle


# ===========================================================================
# BLOCO 1: Panes Summary
# ===========================================================================

@pytest.mark.asyncio
async def test_panes_summary_banco_vazio_retorna_zeros(db: AsyncSession):
    """Com banco vazio, todos os contadores devem ser zero e a lista vazia."""
    resultado = await service.get_panes_summary(db, escopo=ELT)
    assert isinstance(resultado, PanesSummary)
    assert resultado.total_abertas == 0
    assert resultado.total_resolvidas_mes == 0
    assert resultado.panes_criticas == []


@pytest.mark.asyncio
async def test_panes_summary_conta_abertas_corretamente(db: AsyncSession):
    """Deve contar apenas panes com status ABERTA e ativas."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA")
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA")
    await _criar_pane(db, aeronave.id, usuario.id, status="RESOLVIDA")

    resultado = await service.get_panes_summary(db, escopo=ELT)

    assert resultado.total_abertas == 2


@pytest.mark.asyncio
async def test_panes_summary_resolvidas_mes_nao_inclui_mes_anterior(db: AsyncSession):
    """Panes resolvidas no mês anterior NÃO devem ser contadas no resumo do mês atual."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    # Pane resolvida no mês atual (dias_atras=0 → data_conclusao no mês atual)
    await _criar_pane(db, aeronave.id, usuario.id, status="RESOLVIDA", dias_atras=0)
    # Pane resolvida 40 dias atrás (mês anterior)
    await _criar_pane(db, aeronave.id, usuario.id, status="RESOLVIDA", dias_atras=40)

    resultado = await service.get_panes_summary(db, escopo=ELT)

    assert resultado.total_resolvidas_mes == 1


@pytest.mark.asyncio
async def test_panes_criticas_ordenadas_por_data_abertura_mais_antiga(db: AsyncSession):
    """As panes críticas devem ser as mais antigas (data_abertura ASC)."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA", dias_atras=1)
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA", dias_atras=10)
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA", dias_atras=5)

    resultado = await service.get_panes_summary(db, escopo=ELT)

    datas = [p.data_abertura for p in resultado.panes_criticas]
    assert datas == sorted(datas), "Panes críticas devem estar ordenadas da mais antiga para a mais nova"


@pytest.mark.asyncio
async def test_panes_criticas_limitadas_a_5_itens(db: AsyncSession):
    """Mesmo com 10 panes abertas, panes_criticas retorna no máximo 5."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    for i in range(10):
        await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA", dias_atras=i)

    resultado = await service.get_panes_summary(db, escopo=ELT)

    assert len(resultado.panes_criticas) <= 5


@pytest.mark.asyncio
async def test_panes_criticas_contem_matricula_da_aeronave(db: AsyncSession):
    """Cada pane crítica deve incluir a matrícula da aeronave."""
    matricula = f"T{uuid.uuid4().hex[:3].upper()}"
    aeronave = await _criar_aeronave(db, matricula)
    usuario = await _criar_usuario(db)
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA")

    resultado = await service.get_panes_summary(db, escopo=ELT)

    assert any(p.matricula == matricula for p in resultado.panes_criticas)


@pytest.mark.asyncio
async def test_pane_critica_sistema_usa_sistema_ata_quando_presente(db: AsyncSession):
    """MELHORIA-03: `sistema` deve refletir o sistema ATA real da pane, não
    um trecho arbitrário da descrição, quando `sistema_ata_id` está setado."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    sistema = await _criar_sistema_ata(db, descricao="Trem de Pouso")
    await _criar_pane(
        db, aeronave.id, usuario.id, status="ABERTA",
        sistema_ata_id=sistema.id, descricao="Descrição livre qualquer, não deveria aparecer aqui",
    )

    resultado = await service.get_panes_summary(db, escopo=ELT)

    assert any(p.sistema == "Trem de Pouso" for p in resultado.panes_criticas)


@pytest.mark.asyncio
async def test_pane_critica_sistema_usa_descricao_truncada_sem_sistema_ata(db: AsyncSession):
    """Sem `sistema_ata_id`, mantém o fallback de descrição truncada (comportamento pré-existente)."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    descricao_longa = "D" * 60
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA", descricao=descricao_longa)

    resultado = await service.get_panes_summary(db, escopo=ELT)

    pane_res = next(p for p in resultado.panes_criticas if p.matricula == aeronave.matricula)
    assert pane_res.sistema == descricao_longa[:40] + "..."


# ===========================================================================
# BLOCO 2: Vencimentos Summary
# ===========================================================================

@pytest.mark.asyncio
async def test_vencimentos_summary_banco_vazio_retorna_zeros(db: AsyncSession):
    """Com banco vazio, todos os contadores de vencimento devem ser zero."""
    resultado = await service.get_vencimentos_summary(db, escopo=ELT)
    assert isinstance(resultado, VencimentosSummary)
    assert resultado.ok == 0
    assert resultado.vencendo == 0
    assert resultado.vencido == 0
    assert resultado.prorrogado == 0


@pytest.mark.asyncio
async def test_vencimentos_summary_agrupa_por_status(db: AsyncSession):
    """Agrupa pela data, e não pelo status gravado, que aqui é sempre OK (LC-02)."""
    aeronave = await _criar_aeronave(db, "5999")
    hoje = date.today()
    for dias in (90, 90, 10, -5):
        await _criar_slot_com_instalacao(db, aeronave.id, data_vencimento=hoje + timedelta(days=dias))
    await _criar_slot_com_instalacao(
        db, aeronave.id, data_vencimento=hoje - timedelta(days=5), prorrogado_para=hoje + timedelta(days=20)
    )

    resultado = await service.get_vencimentos_summary(db, escopo=ELT)

    assert (resultado.ok, resultado.vencendo, resultado.vencido, resultado.prorrogado) == (2, 1, 1, 1)


# ===========================================================================
# BLOCO 3: Inspeções Ativas
# ===========================================================================

@pytest.mark.asyncio
async def test_inspecoes_ativas_banco_vazio_retorna_lista_vazia(db: AsyncSession):
    """Com banco vazio, deve retornar lista vazia."""
    resultado = await service.get_inspecoes_ativas(db, escopo=ELT)
    assert isinstance(resultado, list)
    assert resultado == []


@pytest.mark.asyncio
async def test_inspecoes_ativas_retorna_apenas_abertas_e_em_andamento(db: AsyncSession):
    """Deve incluir apenas inspeções com status ABERTA ou EM_ANDAMENTO."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    await _criar_inspecao(db, aeronave.id, usuario.id, status="ABERTA")
    await _criar_inspecao(db, aeronave.id, usuario.id, status="EM_ANDAMENTO")
    await _criar_inspecao(db, aeronave.id, usuario.id, status="CONCLUIDA")
    await _criar_inspecao(db, aeronave.id, usuario.id, status="CANCELADA")

    resultado = await service.get_inspecoes_ativas(db, escopo=ELT)

    assert len(resultado) == 2
    statuses = {r.status for r in resultado}
    assert statuses == {"ABERTA", "EM_ANDAMENTO"}


@pytest.mark.asyncio
async def test_inspecoes_ativas_inclui_matricula(db: AsyncSession):
    """Cada inspeção ativa deve conter a matrícula da aeronave."""
    matricula = f"T{uuid.uuid4().hex[:3].upper()}"
    aeronave = await _criar_aeronave(db, matricula)
    usuario = await _criar_usuario(db)
    await _criar_inspecao(db, aeronave.id, usuario.id, status="ABERTA")

    resultado = await service.get_inspecoes_ativas(db, escopo=ELT)

    assert any(r.matricula == matricula for r in resultado)


@pytest.mark.asyncio
async def test_inspecoes_ativas_retorna_instancias_corretas(db: AsyncSession):
    """Cada item da lista deve ser uma instância de InspecaoAtiva."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    await _criar_inspecao(db, aeronave.id, usuario.id, status="ABERTA")

    resultado = await service.get_inspecoes_ativas(db, escopo=ELT)

    for item in resultado:
        assert isinstance(item, InspecaoAtiva)


@pytest.mark.asyncio
async def test_inspecoes_ativas_limitadas_a_7_com_a_dpe_mais_proxima_primeiro(db: AsyncSession):
    """MELHORIA-07: diferente de panes/movimentações, get_inspecoes_ativas
    não tinha .limit(...) — o card podia crescer sem teto."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    await _criar_inspecao(db, aeronave.id, usuario.id)  # sem DPE: por último
    base = datetime(2026, 12, 25, tzinfo=timezone.utc)
    dias = [5, -3, 9, 1, 7, 2, 8]
    ids = {d: str((await _criar_inspecao(db, aeronave.id, usuario.id, dpe=base + timedelta(days=d))).id) for d in dias}

    resultado = await service.get_inspecoes_ativas(db, escopo=ELT)
    assert [r.inspecao_id for r in resultado] == [ids[d] for d in sorted(dias)]

    # As que não têm o que fazer não ocupam lugar no limite.
    await _criar_inspecao(db, aeronave.id, usuario.id, cartoes=(("ELE", "PENDENTE"),), dpe=base - timedelta(days=30))
    assert len(await service.get_inspecoes_ativas(db, escopo=ELT)) == 7


P, C, NA = "PENDENTE", "CONCLUIDA", "N/A"


@pytest.mark.asyncio
@pytest.mark.parametrize(("cartoes", "finalizadas", "bet", "bei"), [
    ([("ELT", P), ("ELT", C)], (), "PENDENTE", "SEM_CARTOES"),
    ([("ELT", P), ("ELE", P)], (), "PENDENTE", "PENDENTE"),
    ([("ELT", C), ("ELT", NA)], (), "A_FINALIZAR", "SEM_CARTOES"),
    ([("ELT", C), ("ELE", P)], ("ELT",), "FINALIZADA", "PENDENTE"),
    ([("ELT", P), ("ELT", C)], ("ELT",), "FINALIZADA", "SEM_CARTOES"),  # o primeiro é opcional
])
async def test_inspecoes_ativas_mantenedor_so_o_pendente_e_supervisao_todas(db, cartoes, finalizadas, bet, bei):
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    await _criar_inspecao(db, aeronave.id, usuario.id, cartoes=cartoes, finalizadas=finalizadas)

    for supervisao in (False, True):
        for selecionada in (None, "ELT", "ELE"):
            escopo = Escopo.montar(["ELT", "ELE"], atua=["ELT", "ELE"], selecionadas=[selecionada] if selecionada else [])
            esperado = {o: s for o, s in (("ELT", bet), ("ELE", bei))
                        if selecionada in (None, o) and (supervisao or s == "PENDENTE")}
            resultado = await service.get_inspecoes_ativas(db, escopo, supervisao)
            assert [{p.oficina: p.situacao for p in r.oficinas} for r in resultado] == ([esperado] if esperado else [])


@pytest.mark.asyncio
async def test_inspecao_cumprida_entre_as_duas_leituras_nao_derruba_o_dashboard(db: AsyncSession, monkeypatch):
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    await _criar_inspecao(db, aeronave.id, usuario.id, cartoes=[("ELT", P)])
    from app.modules.inspecoes.models import InspecaoTarefa
    ler_inspecoes = db.scalars

    async def e_outro_cumpre(*args, **kwargs):
        lidas = await ler_inspecoes(*args, **kwargs)
        await db.execute(update(InspecaoTarefa).values(status=C))
        return lidas

    monkeypatch.setattr(db, "scalars", e_outro_cumpre)
    assert await service.get_inspecoes_ativas(db, ELT) == []


@pytest.mark.asyncio
async def test_inspecoes_ativas_sem_limite_para_a_supervisao(db: AsyncSession):
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:3]}")
    usuario = await _criar_usuario(db)
    for _ in range(9):
        await _criar_inspecao(db, aeronave.id, usuario.id)
    assert len(await service.get_inspecoes_ativas(db, ELT, supervisao=True)) == 9


# ===========================================================================
# BLOCO 4: Frota Summary
# ===========================================================================

@pytest.mark.asyncio
async def test_frota_summary_banco_vazio_retorna_zeros(db: AsyncSession):
    """Com banco sem aeronaves (ou apenas frota padrão), todos os contadores devem ser consistentes."""
    resultado = await service.get_frota_summary(db)
    assert isinstance(resultado, FrotaSummary)
    assert resultado.disponivel >= 0
    assert resultado.indisponivel >= 0
    assert resultado.inspecao >= 0


@pytest.mark.asyncio
async def test_frota_summary_conta_por_status(db: AsyncSession):
    """Deve contar aeronaves agrupadas corretamente por status."""
    await _criar_aeronave(db, f"A{uuid.uuid4().hex[:3]}", "DISPONIVEL")
    await _criar_aeronave(db, f"B{uuid.uuid4().hex[:3]}", "DISPONIVEL")
    await _criar_aeronave(db, f"C{uuid.uuid4().hex[:3]}", "INDISPONIVEL")
    await _criar_aeronave(db, f"D{uuid.uuid4().hex[:3]}", "ESTOCADA")

    resultado = await service.get_frota_summary(db)

    assert resultado.disponivel >= 2
    assert resultado.indisponivel >= 1
    assert resultado.estocada >= 1


@pytest.mark.asyncio
async def test_frota_summary_inclui_lista_individual(db: AsyncSession):
    """Deve retornar a lista individual de aeronaves com matrícula e status."""
    matricula = f"A{uuid.uuid4().hex[:3].upper()}"
    await _criar_aeronave(db, matricula, "DISPONIVEL")

    resultado = await service.get_frota_summary(db)

    assert len(resultado.aeronaves) >= 1
    aeronave_res = next((a for a in resultado.aeronaves if a.matricula == matricula), None)
    assert aeronave_res is not None
    assert aeronave_res.status == "DISPONIVEL"


@pytest.mark.asyncio
async def test_frota_summary_override_status_inspecao_ativa(db: AsyncSession):
    """O Dashboard deve mostrar INSPEÇÃO se houver inspeção ativa, mesmo que o status da aeronave seja DISPONIVEL."""
    aeronave = await _criar_aeronave(db, "T-INS", "DISPONIVEL")
    usuario = await _criar_usuario(db)
    await _criar_inspecao(db, aeronave.id, usuario.id, status="EM_ANDAMENTO")

    resultado = await service.get_frota_summary(db)

    a_res = next(a for a in resultado.aeronaves if a.matricula == "T-INS")
    assert a_res.status == "INSPEÇÃO"


@pytest.mark.asyncio
async def test_frota_summary_respeita_aeronave_liberada_com_pane_aberta(db: AsyncSession):
    """LC-35: a pane indisponibiliza a aeronave ao ser aberta (panes.service);
    se ela foi liberada depois, o Dashboard mostra a situação escolhida."""
    aeronave = await _criar_aeronave(db, "T-PANE", "DISPONIVEL")
    usuario = await _criar_usuario(db)
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA")

    resultado = await service.get_frota_summary(db)

    a_res = next(a for a in resultado.aeronaves if a.matricula == "T-PANE")
    assert a_res.status == "DISPONIVEL"


@pytest.mark.asyncio
async def test_frota_summary_inativa_prevalece_sobre_inspecao_ativa(db: AsyncSession):
    aeronave = await _criar_aeronave(db, "T-INAT", "INATIVA")
    usuario = await _criar_usuario(db)
    await _criar_inspecao(db, aeronave.id, usuario.id, status="ABERTA")

    resultado = await service.get_frota_summary(db)

    a_res = next(a for a in resultado.aeronaves if a.matricula == "T-INAT")
    assert a_res.status == "INATIVA"


# ===========================================================================
# BLOCO 5: Movimentações Recentes
# ===========================================================================

# Nota de isolamento (mesma observação de test_panes_alta_prioridade.py): o
# banco de testes é SQLite in-memory compartilhado pela sessão inteira do
# pytest, e tests/architecture/test_performance_audit.py usa `db.commit()`
# explícito (fora do padrão flush+rollback), deixando linhas de Instalacao
# "TEST-PERF"/"TEST-HIST" persistidas para o resto da suíte. Por isso, os
# testes abaixo nunca assumem banco vazio nem contam o total de eventos —
# sempre filtram pela matrícula (única via uuid) da própria aeronave do teste.

@pytest.mark.asyncio
async def test_movimentacoes_recentes_instalacao_ativa_aparece_como_instalacao(db: AsyncSession):
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:6]}")
    await _criar_instalacao(db, aeronave.id)

    resultado = await service.get_movimentacoes_recentes(db, escopo=ELT)

    evento = next((r for r in resultado if r.aeronave_matricula == aeronave.matricula), None)
    assert evento is not None
    assert evento.tipo == "INSTALACAO"
    assert "instalado" in evento.descricao


@pytest.mark.asyncio
async def test_movimentacoes_recentes_remocao_aparece_como_evento_distinto(db: AsyncSession):
    """MELHORIA-04: a instalação removida deve gerar DOIS eventos no feed
    (instalação + remoção), não um só como se ainda estivesse ativa — decisão
    do desenvolvedor (achados_dashboard.md, MELHORIA-04, opção b)."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:6]}")
    # Timestamps o mais "agora" possível: precisam vencer a recência de
    # qualquer linha já commitada por outros testes na mesma sessão de banco
    # compartilhada (ver nota de isolamento acima).
    await _criar_instalacao(db, aeronave.id, removido_em=datetime.now(timezone.utc))

    resultado = await service.get_movimentacoes_recentes(db, escopo=ELT)

    eventos_desta_aeronave = [r for r in resultado if r.aeronave_matricula == aeronave.matricula]
    tipos = {r.tipo for r in eventos_desta_aeronave}
    assert tipos == {"INSTALACAO", "REMOCAO"}
    evento_remocao = next(r for r in eventos_desta_aeronave if r.tipo == "REMOCAO")
    assert "removido" in evento_remocao.descricao


@pytest.mark.asyncio
async def test_movimentacoes_recentes_remocao_de_instalacao_antiga_ainda_aparece_no_feed(db: AsyncSession):
    """Antes, a ordenação era só por created_at (data da instalação original)
    — uma instalação de 1 ano atrás nunca entraria no top-5 mais recente, e
    sua remoção de agora ficaria invisível no feed. Com o evento de remoção
    ordenado pelo próprio `removido_em`, ele aparece mesmo que a instalação
    original seja antiga."""
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:6]}")
    await _criar_instalacao(
        db, aeronave.id,
        criado_em=datetime.now(timezone.utc) - timedelta(days=365),
        removido_em=datetime.now(timezone.utc),
    )

    resultado = await service.get_movimentacoes_recentes(db, escopo=ELT)

    evento = next((r for r in resultado if r.aeronave_matricula == aeronave.matricula), None)
    assert evento is not None
    assert evento.tipo == "REMOCAO"


@pytest.mark.asyncio
async def test_movimentacoes_recentes_limitadas_a_5_itens(db: AsyncSession):
    aeronave = await _criar_aeronave(db, f"TEST{uuid.uuid4().hex[:6]}")
    for i in range(8):
        await _criar_instalacao(
            db, aeronave.id, criado_em=datetime.now(timezone.utc) - timedelta(days=i)
        )

    resultado = await service.get_movimentacoes_recentes(db, escopo=ELT)

    assert len(resultado) <= 5


# ===========================================================================
# BLOCO 6: Orquestrador e Endpoint REST
# ===========================================================================

@pytest.mark.asyncio
async def test_get_dashboard_resumo_retorna_schema_completo(db: AsyncSession):
    """O orquestrador deve retornar um DashboardResumo com todos os campos."""
    resultado = await service.get_dashboard_resumo(db, escopo=ELT)
    assert isinstance(resultado, DashboardResumo)
    assert hasattr(resultado, "panes")
    assert hasattr(resultado, "vencimentos")
    assert hasattr(resultado, "inspecoes_ativas")
    assert hasattr(resultado, "movimentacoes_recentes")
    assert hasattr(resultado, "frota")


@pytest.mark.asyncio
async def test_endpoint_dashboard_retorna_200_para_usuario_autenticado(
    client_autenticado: AsyncClient,
):
    """O endpoint GET /dashboard/resumo deve retornar 200 para qualquer usuário autenticado."""
    response = await client_autenticado.get("/dashboard/resumo")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_endpoint_dashboard_retorna_401_sem_autenticacao(client: AsyncClient):
    """O endpoint GET /dashboard/resumo deve retornar 401 sem token."""
    response = await client.get("/dashboard/resumo")
    assert response.status_code in [401, 403]


@pytest.mark.asyncio
async def test_endpoint_dashboard_estrutura_json(client_autenticado: AsyncClient):
    """O JSON retornado deve conter as 5 chaves esperadas."""
    response = await client_autenticado.get("/dashboard/resumo")
    assert response.status_code == 200
    data = response.json()
    assert "panes" in data
    assert "vencimentos" in data
    assert "inspecoes_ativas" in data
    assert "movimentacoes_recentes" in data
    assert "frota" in data


# ===========================================================================
# BLOCO 7: Frota Agregada (mobile — GET /dashboard/frota)
# ===========================================================================

@pytest.mark.asyncio
async def test_frota_agregada_conta_panes_inspecoes_e_vencimentos(db: AsyncSession):
    """Uma aeronave com pane aberta, inspeção ativa com 1 tarefa pendente e um
    vencimento vencido deve refletir os 3 contadores agregados numa única
    passada — RF-M02."""
    from app.modules.inspecoes.models import InspecaoTarefa

    aeronave = await _criar_aeronave(db, f"AGR{uuid.uuid4().hex[:3]}", "DISPONIVEL")
    usuario = await _criar_usuario(db)
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA")

    inspecao = await _criar_inspecao(db, aeronave.id, usuario.id, status="EM_ANDAMENTO", cartoes=())
    db.add(InspecaoTarefa(inspecao_id=inspecao.id, ordem=1, titulo="Tarefa X", status="PENDENTE", oficina="ELT"))
    await db.flush()

    await _criar_slot_com_instalacao(db, aeronave.id, data_vencimento=date.today() - timedelta(days=5))

    resultado = await service.get_frota_agregada(db, escopo=ELT)

    item = next(i for i in resultado if i.matricula == aeronave.matricula)
    assert item.panes_abertas == 1
    assert item.inspecoes_ativas == 1
    assert item.tarefas_pendentes == 1
    assert item.vencimentos_vencidos == 1
    assert item.vencimentos_vencendo == 0
    # Mesma hierarquia de status ao vivo de get_frota_summary: inspeção ativa
    # tem prioridade sobre pane aberta.
    assert item.status == "INSPEÇÃO"


@pytest.mark.asyncio
async def test_frota_agregada_respeita_aeronave_liberada_com_pane_aberta(db: AsyncSession):
    aeronave = await _criar_aeronave(db, f"AGR{uuid.uuid4().hex[:3]}", "DISPONIVEL")
    usuario = await _criar_usuario(db)
    await _criar_pane(db, aeronave.id, usuario.id, status="ABERTA")

    resultado = await service.get_frota_agregada(db, escopo=ELT)

    item = next(i for i in resultado if i.matricula == aeronave.matricula)
    assert item.status == "DISPONIVEL"
    assert item.panes_abertas == 1


@pytest.mark.asyncio
async def test_frota_agregada_vencimento_vencendo_em_30_dias(db: AsyncSession):
    aeronave = await _criar_aeronave(db, f"AGR{uuid.uuid4().hex[:3]}", "DISPONIVEL")
    await _criar_slot_com_instalacao(db, aeronave.id, data_vencimento=date.today() + timedelta(days=10))

    resultado = await service.get_frota_agregada(db, escopo=ELT)

    item = next(i for i in resultado if i.matricula == aeronave.matricula)
    assert item.vencimentos_vencendo == 1
    assert item.vencimentos_vencidos == 0


@pytest.mark.asyncio
async def test_frota_agregada_prorrogacao_ativa_nao_conta_como_vencido(db: AsyncSession):
    """O status usado na contagem é sempre o derivado (igual à matriz de
    vencimentos do desktop) — uma prorrogação ativa cujo novo prazo ainda não
    passou não deve inflar vencimentos_vencidos."""
    aeronave = await _criar_aeronave(db, f"AGR{uuid.uuid4().hex[:3]}", "DISPONIVEL")
    await _criar_slot_com_instalacao(
        db, aeronave.id,
        data_vencimento=date.today() - timedelta(days=10),
        prorrogado_para=date.today() + timedelta(days=20),
    )

    resultado = await service.get_frota_agregada(db, escopo=ELT)

    item = next(i for i in resultado if i.matricula == aeronave.matricula)
    assert item.vencimentos_vencidos == 0
    assert item.vencimentos_vencendo == 0


@pytest.mark.asyncio
async def test_frota_agregada_slots_vazios_desconta_instalacoes_ativas(db: AsyncSession):
    """slots_vazios = total de posições configuradas (frota de tipo único)
    menos as instalações ativas da própria aeronave."""
    from app.modules.equipamentos.models import SlotInventario

    aeronave = await _criar_aeronave(db, f"AGR{uuid.uuid4().hex[:3]}", "DISPONIVEL")
    total_slots_antes = (await db.execute(select(func.count()).select_from(SlotInventario))).scalar_one()

    # Cria 1 slot novo (soma +1 ao total) já com 1 instalação ativa para esta
    # aeronave (soma +1 às instaladas) — o líquido deve ser o mesmo de antes.
    await _criar_slot_com_instalacao(db, aeronave.id)

    resultado = await service.get_frota_agregada(db, escopo=ELT)

    item = next(i for i in resultado if i.matricula == aeronave.matricula)
    assert item.slots_vazios == total_slots_antes


@pytest.mark.asyncio
async def test_frota_agregada_exclui_aeronaves_inativas(db: AsyncSession):
    matricula = f"INA{uuid.uuid4().hex[:3]}"
    await _criar_aeronave(db, matricula, "INATIVA")

    resultado = await service.get_frota_agregada(db, escopo=ELT)

    assert not any(i.matricula == matricula for i in resultado)


@pytest.mark.asyncio
async def test_endpoint_frota_retorna_401_sem_autenticacao(client: AsyncClient):
    response = await client.get("/dashboard/frota")
    assert response.status_code in [401, 403]


@pytest.mark.asyncio
async def test_endpoint_frota_retorna_200_lista_com_contadores(
    client_autenticado: AsyncClient, db: AsyncSession
):
    aeronave = await _criar_aeronave(db, f"EP{uuid.uuid4().hex[:3]}", "DISPONIVEL")

    response = await client_autenticado.get("/dashboard/frota")

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    item = next((i for i in data if i["matricula"] == aeronave.matricula), None)
    assert item is not None
    assert item["panes_abertas"] == 0
    assert "vencimentos_vencidos" in item
    assert "slots_vazios" in item
