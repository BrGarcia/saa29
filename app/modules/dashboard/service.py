"""
app/modules/dashboard/service.py
Camada de serviço do Dashboard Central.

Princípios:
    - Apenas queries SELECT (zero DDL, zero escrita)
    - Importa modelos diretamente. Exceção: a situação dos vencimentos vem de
      vencimentos.service, para ser a mesma em todas as telas (LC-02)
    - Retorna schemas Pydantic (não objetos ORM)
    - Cada card mostra só as oficinas que a pessoa vê na janela dele (ADR-007)
    - Todas as funções são async/await com AsyncSession
"""

import uuid
from collections import Counter
from datetime import datetime

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.panes.models import Pane, PaneOficina
from app.modules.vencimentos.service import SituacaoVencimento, listar_situacoes
from app.modules.inspecoes.models import Inspecao, InspecaoOficina, InspecaoTarefa
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, SlotInventario
from app.modules.equipamentos.oficina import modelos_de
from app.modules.aeronaves.models import Aeronave
from app.shared.core.enums import Janela, StatusAeronave, StatusPane, StatusTarefaInspecao, StatusVencimento
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import inicio_do_dia_utc, inicio_do_mes_utc, para_local

from app.modules.dashboard.schemas import (
    DashboardResumo,
    PanesDaOficina, PanesSummary, PaneCritica,
    VencimentosContagem, VencimentosSummary,
    InspecaoAtiva, InspecaoDaOficina,
    MovimentacaoRecente,
    FrotaSummary,
    FrotaAgregadaItem,
)


# ---------------------------------------------------------------------------
# 1. Panes
# ---------------------------------------------------------------------------

async def get_panes_summary(db: AsyncSession, escopo: Escopo) -> PanesSummary:
    """
    Retorna:
        - total de panes abertas e ativas
        - total de panes resolvidas no mês corrente
        - as 5 panes abertas mais antigas (críticas)
    """
    # Uma linha por oficina da pane: a pane em conjunto vem em duas, e conta uma vez no total.
    oficinas = escopo.visiveis(Janela.PANES)
    linhas = (await db.execute(
        select(Pane.id, Pane.status, PaneOficina.oficina)
        .join(PaneOficina, PaneOficina.pane_id == Pane.id)
        .where(
            PaneOficina.oficina.in_(oficinas),
            Pane.ativo.is_(True),
            or_(
                Pane.status == StatusPane.ABERTA.value,
                and_(Pane.status == StatusPane.RESOLVIDA.value, Pane.data_conclusao >= inicio_do_mes_utc()),
            ),
        )
    )).all()
    abertas = [(id_, oficina) for id_, status, oficina in linhas if status == StatusPane.ABERTA.value]
    resolvidas = [(id_, oficina) for id_, status, oficina in linhas if status != StatusPane.ABERTA.value]
    abertas_por, resolvidas_por = Counter(o for _, o in abertas), Counter(o for _, o in resolvidas)

    # 5 panes abertas mais antigas — eager-load aeronave e sistema_ata
    q_criticas = (
        select(Pane)
        .where(Pane.id.in_({id_ for id_, _ in abertas}))
        .order_by(Pane.data_abertura.asc())
        .limit(5)
        .options(
            selectinload(Pane.aeronave),
            selectinload(Pane.sistema_ata)
        )
    )
    rows = (await db.execute(q_criticas)).scalars().all()

    panes_criticas = [
        PaneCritica(
            id=str(p.id),
            matricula=p.aeronave.matricula if p.aeronave else "—",
            # Sistema ATA quando cadastrado (sistema_ata_id é opcional na Pane);
            # cai para a descrição truncada só quando não há sistema associado.
            sistema=(
                p.sistema_ata.descricao if p.sistema_ata
                else p.descricao[:40] + ("..." if len(p.descricao) > 40 else "")
            ),
            data_abertura=para_local(p.data_abertura).isoformat(),
            oficinas=p.oficinas,
        )
        for p in rows
    ]

    return PanesSummary(
        total_abertas=len({id_ for id_, _ in abertas}),
        total_resolvidas_mes=len({id_ for id_, _ in resolvidas}),
        panes_criticas=panes_criticas,
        por_oficina={
            o: PanesDaOficina(abertas=abertas_por[o], resolvidas_mes=resolvidas_por[o]) for o in oficinas
        },
    )


# ---------------------------------------------------------------------------
# 2. Vencimentos
# ---------------------------------------------------------------------------

def _contar_situacoes(situacoes: list[SituacaoVencimento]) -> dict[str, int]:
    contagens = Counter(s.status for s in situacoes)
    return {
        "ok": contagens[StatusVencimento.OK.value],
        "vencendo": contagens[StatusVencimento.VENCENDO.value],
        "vencido": contagens[StatusVencimento.VENCIDO.value],
        "prorrogado": contagens[StatusVencimento.PRORROGADO.value],
    }


async def get_vencimentos_summary(db: AsyncSession, escopo: Escopo) -> VencimentosSummary:
    """Conta os controles instalados na frota por situação, como a tela Vencimentos."""
    oficinas = escopo.visiveis(Janela.VENCIMENTOS)
    situacoes = await listar_situacoes(db, oficinas)
    return VencimentosSummary(
        **_contar_situacoes(situacoes),
        por_oficina={
            o: VencimentosContagem(**_contar_situacoes([s for s in situacoes if s.oficina == o])) for o in oficinas
        },
    )


# ---------------------------------------------------------------------------
# 3. Inspeções Ativas
# ---------------------------------------------------------------------------

LIMITE_INSPECOES = 7  # para o Mantenedor; as demais ficam na página de Inspeções


async def get_inspecoes_ativas(db: AsyncSession, escopo: Escopo, supervisao: bool = False) -> list[InspecaoAtiva]:
    """Inspeções ativas das oficinas que a pessoa vê, a DPE mais próxima primeiro.

    O Mantenedor recebe só o que tem para fazer: a parte de uma oficina com cartão
    pendente e ainda não finalizada. A supervisão (`roles.FINALIZA_INSPECAO`) recebe todas.
    """
    da_parte = select(InspecaoTarefa.id).where(
        InspecaoTarefa.inspecao_id == InspecaoOficina.inspecao_id,
        InspecaoTarefa.oficina == InspecaoOficina.oficina,
    ).correlate(InspecaoOficina)
    pendente = da_parte.where(InspecaoTarefa.status == StatusTarefaInspecao.PENDENTE.value).exists()
    situacao = case(
        (InspecaoOficina.finalizada_em.is_not(None), "FINALIZADA"),
        (pendente, "PENDENTE"),
        (da_parte.exists(), "A_FINALIZAR"),
        else_="SEM_CARTOES",
    )
    partes = select(InspecaoOficina.inspecao_id, InspecaoOficina.oficina, situacao).where(
        InspecaoOficina.oficina.in_(escopo.visiveis(Janela.INSPECOES))
    )
    if not supervisao:
        partes = partes.where(situacao == "PENDENTE")

    inspecoes = (await db.scalars(
        select(Inspecao)
        .where(
            Inspecao.status.in_(["ABERTA", "EM_ANDAMENTO"]),
            Inspecao.id.in_(select(partes.subquery().c.inspecao_id)),
        )
        .order_by(Inspecao.data_fim_prevista.is_(None), Inspecao.data_fim_prevista, Inspecao.data_abertura)
        .limit(None if supervisao else LIMITE_INSPECOES)
        .options(selectinload(Inspecao.aeronave), selectinload(Inspecao.tipos_aplicados))
    )).all()

    # Outra pessoa pode cumprir o último cartão entre as duas leituras: a inspeção fica de fora.
    situacoes: dict[uuid.UUID, dict[str, str]] = {}
    for inspecao_id, oficina, da_oficina in await db.execute(
        partes.where(InspecaoOficina.inspecao_id.in_([i.id for i in inspecoes]))
    ):
        situacoes.setdefault(inspecao_id, {})[oficina] = da_oficina

    return [
        InspecaoAtiva(
            inspecao_id=str(insp.id),
            matricula=insp.aeronave.matricula if insp.aeronave else "—",
            tipos=[t.codigo for t in insp.tipos_aplicados],
            status=insp.status,
            data_fim_prevista=insp.data_fim_prevista.isoformat() if insp.data_fim_prevista else None,
            oficinas=[
                InspecaoDaOficina(oficina=o, situacao=situacoes[insp.id][o])
                for o in escopo.ativas if o in situacoes[insp.id]
            ],
        )
        for insp in inspecoes if insp.id in situacoes
    ]


# ---------------------------------------------------------------------------
# 4. Movimentações Recentes (Instalações)
# ---------------------------------------------------------------------------

def _instalacao_opcoes_eager_load():
    return (
        selectinload(Instalacao.aeronave),
        selectinload(Instalacao.slot),
        selectinload(Instalacao.item).selectinload(ItemEquipamento.modelo),
    )


def _montar_evento_movimentacao(inst: Instalacao, tipo: str, quando: datetime) -> MovimentacaoRecente:
    nome_equip = inst.item.modelo.nome_generico if inst.item and inst.item.modelo else "Equipamento"
    slot_nome = inst.slot.nome_posicao if inst.slot else "?"
    verbo = "removido" if tipo == "REMOCAO" else "instalado"
    return MovimentacaoRecente(
        tipo=tipo,
        descricao=f"{nome_equip} {verbo} (slot {slot_nome})",
        aeronave_matricula=inst.aeronave.matricula if inst.aeronave else None,
        data=para_local(quando).isoformat(),
        oficina=inst.item.modelo.oficina,
    )


async def get_movimentacoes_recentes(db: AsyncSession, escopo: Escopo) -> list[MovimentacaoRecente]:
    """
    Retorna os 5 eventos mais recentes de movimentação de equipamentos.

    Uma `Instalacao` pode gerar até dois eventos no feed: a instalação
    original (`created_at`) e, se já removida, a remoção (`removido_em` —
    timestamp dedicado ao evento, gravado na mesma linha por
    `equipamentos.service._registrar_remocao`). Os dois tipos de evento são
    combinados e reordenados pelo timestamp real de cada um, para que uma
    remoção recente apareça como evento próprio mesmo quando a instalação
    original é antiga.
    """
    opcoes = _instalacao_opcoes_eager_load()
    das_oficinas = Instalacao.item.has(ItemEquipamento.modelo_id.in_(modelos_de(escopo.visiveis(Janela.INVENTARIO))))

    q_instaladas = (
        select(Instalacao)
        .where(das_oficinas)
        .order_by(Instalacao.created_at.desc())
        .limit(5)
        .options(*opcoes)
    )
    q_removidas = (
        select(Instalacao)
        .where(das_oficinas, Instalacao.removido_em.is_not(None))
        .order_by(Instalacao.removido_em.desc())
        .limit(5)
        .options(*opcoes)
    )
    instaladas = (await db.execute(q_instaladas)).scalars().all()
    removidas = (await db.execute(q_removidas)).scalars().all()

    eventos: list[MovimentacaoRecente] = []
    for inst in instaladas:
        quando = inst.created_at or inicio_do_dia_utc(inst.data_instalacao)
        eventos.append(_montar_evento_movimentacao(inst, "INSTALACAO", quando))
    for inst in removidas:
        eventos.append(_montar_evento_movimentacao(inst, "REMOCAO", inst.removido_em))

    # Ordena pela data ISO (string) em vez do objeto datetime: created_at e
    # removido_em vêm ambos de func.now() e produzem o mesmo formato, então a
    # ordenação lexicográfica equivale à cronológica, sem risco de comparar
    # datetime aware × naive entre as duas origens.
    eventos.sort(key=lambda evento: evento.data, reverse=True)
    return eventos[:5]


# ---------------------------------------------------------------------------
# 5. Frota
# ---------------------------------------------------------------------------

async def get_frota_summary(db: AsyncSession) -> FrotaSummary:
    """
    Retorna contagem de aeronaves e lista individual com a situação de cada uma.

    Vale a situação gravada, a mesma do Controle de Frota: uma pane aberta não a
    altera aqui, porque a aeronave pode ter sido liberada com ela (LC-35).
    """
    from app.modules.dashboard.schemas import AeronaveStatus

    # 1. Identificar aeronaves com Inspeções Ativas
    q_insp = select(Inspecao.aeronave_id).where(
        Inspecao.status.in_(["ABERTA", "EM_ANDAMENTO"])
    )
    inspecoes_ativas = {str(id_) for id_ in (await db.execute(q_insp)).scalars().all()}

    # 2. Buscar todas as aeronaves
    q = select(Aeronave).order_by(Aeronave.matricula.asc())
    aeronaves_rows = (await db.execute(q)).scalars().all()

    contagens = {}
    lista_aeronaves = []

    for a in aeronaves_rows:
        # Status base do banco - normalizado para string
        status_final = a.status.value if hasattr(a.status, 'value') else str(a.status)
        
        # Forçar string para comparação de ID (garante compatibilidade UUID vs UUID)
        ac_id_str = str(a.id)

        # Inspeção ativa prevalece, exceto sobre INATIVA.
        if ac_id_str in inspecoes_ativas and status_final != StatusAeronave.INATIVA.value:
            status_final = "INSPEÇÃO"

        # Incrementar contagem consolidada
        contagens[status_final] = contagens.get(status_final, 0) + 1
        
        lista_aeronaves.append(AeronaveStatus(
            matricula=a.matricula,
            status=status_final
        ))

    return FrotaSummary(
        disponivel=contagens.get("DISPONIVEL", 0),
        operacional=contagens.get("OPERACIONAL", 0),
        indisponivel=contagens.get("INDISPONIVEL", 0),
        inspecao=contagens.get("INSPEÇÃO", 0),
        estocada=contagens.get("ESTOCADA", 0),
        inativa=contagens.get("INATIVA", 0),
        aeronaves=lista_aeronaves
    )


# ---------------------------------------------------------------------------
# 6. Frota agregada (mobile — GET /dashboard/frota)
# ---------------------------------------------------------------------------

async def get_frota_agregada(db: AsyncSession, escopo: Escopo) -> list[FrotaAgregadaItem]:
    """
    Agregação por aeronave para a Frota mobile: uma única resposta com os
    contadores de pendência de cada módulo (panes, inspeções, vencimentos,
    inventário), eliminando o N+1 (1 requisição de panes por aeronave) que a
    tela inicial do mobile fazia antes — achado #6,
    docs/backlog/modulo_mobile/01_especificacao_mobile.md.

    Número fixo de queries, independente da quantidade de aeronaves. As inspeções são
    de todos; os outros contadores, só das oficinas que a pessoa vê em cada janela.
    """
    q_aeronaves = (
        select(Aeronave)
        .where(Aeronave.status != StatusAeronave.INATIVA)
        .order_by(Aeronave.matricula)
    )
    aeronaves = (await db.execute(q_aeronaves)).scalars().all()
    if not aeronaves:
        return []

    # 1. Panes abertas por aeronave
    q_panes = (
        select(Pane.aeronave_id, func.count())
        .where(
            Pane.status == StatusPane.ABERTA.value,
            Pane.ativo.is_(True),
            Pane.vinculos_oficina.any(PaneOficina.oficina.in_(escopo.visiveis(Janela.PANES))),
        )
        .group_by(Pane.aeronave_id)
    )
    panes_map = {str(aeronave_id): total for aeronave_id, total in (await db.execute(q_panes)).all()}

    # 2. Inspeções ativas por aeronave + tarefas PENDENTES dessas inspeções
    status_ativos = ("ABERTA", "EM_ANDAMENTO")
    q_insp = select(Inspecao.id, Inspecao.aeronave_id).where(Inspecao.status.in_(status_ativos))
    inspecoes_ativas_rows = (await db.execute(q_insp)).all()

    inspecoes_map: dict[str, int] = {}
    inspecao_para_aeronave: dict = {}
    for insp_id, aeronave_id in inspecoes_ativas_rows:
        chave = str(aeronave_id)
        inspecoes_map[chave] = inspecoes_map.get(chave, 0) + 1
        inspecao_para_aeronave[insp_id] = chave

    tarefas_map: dict[str, int] = {}
    if inspecao_para_aeronave:
        q_tarefas = (
            select(InspecaoTarefa.inspecao_id, func.count())
            .where(
                InspecaoTarefa.inspecao_id.in_(inspecao_para_aeronave.keys()),
                InspecaoTarefa.status == StatusTarefaInspecao.PENDENTE.value,
                InspecaoTarefa.oficina.in_(escopo.visiveis(Janela.INSPECOES)),
            )
            .group_by(InspecaoTarefa.inspecao_id)
        )
        for insp_id, total in (await db.execute(q_tarefas)).all():
            chave = inspecao_para_aeronave.get(insp_id)
            if chave:
                tarefas_map[chave] = tarefas_map.get(chave, 0) + total

    # 3. Vencimentos vencidos e a vencer, com a mesma regra da tela Vencimentos
    situacoes = await listar_situacoes(db, escopo.visiveis(Janela.VENCIMENTOS))
    vencimentos_map = Counter((str(s.aeronave_id), s.status) for s in situacoes)

    # 4. Slots vazios: posições ativas (frota de tipo único — slots não são
    # filtrados por aeronave, mesma base de
    # equipamentos.service.listar_inventario_aeronave) menos as ocupadas em
    # cada aeronave. Posição inativa não conta em nenhum dos dois lados.
    posicoes = and_(
        SlotInventario.ativo.is_(True), SlotInventario.modelo_id.in_(modelos_de(escopo.visiveis(Janela.INVENTARIO)))
    )
    total_slots = (await db.execute(
        select(func.count()).select_from(SlotInventario).where(posicoes)
    )).scalar_one() or 0

    q_instaladas = (
        select(Instalacao.aeronave_id, func.count())
        .join(SlotInventario, Instalacao.slot_id == SlotInventario.id)
        .where(Instalacao.data_remocao.is_(None), posicoes)
        .group_by(Instalacao.aeronave_id)
    )
    instaladas_map = {str(aeronave_id): total for aeronave_id, total in (await db.execute(q_instaladas)).all()}

    resultado: list[FrotaAgregadaItem] = []
    for aeronave in aeronaves:
        chave = str(aeronave.id)
        status_final = aeronave.status.value if hasattr(aeronave.status, "value") else str(aeronave.status)

        # Mesma regra de get_frota_summary (as inativas já ficaram de fora).
        if chave in inspecoes_map:
            status_final = "INSPEÇÃO"

        resultado.append(
            FrotaAgregadaItem(
                aeronave_id=chave,
                matricula=aeronave.matricula,
                status=status_final,
                panes_abertas=panes_map.get(chave, 0),
                inspecoes_ativas=inspecoes_map.get(chave, 0),
                tarefas_pendentes=tarefas_map.get(chave, 0),
                vencimentos_vencidos=vencimentos_map[chave, StatusVencimento.VENCIDO.value],
                vencimentos_vencendo=vencimentos_map[chave, StatusVencimento.VENCENDO.value],
                slots_vazios=max(0, total_slots - instaladas_map.get(chave, 0)),
            )
        )

    return resultado


# ---------------------------------------------------------------------------
# 7. Orquestrador
# ---------------------------------------------------------------------------

async def get_dashboard_resumo(db: AsyncSession, escopo: Escopo, supervisao: bool = False) -> DashboardResumo:
    """
    Função orquestradora: executa todas as queries e consolida
    o resumo completo do Dashboard em um único objeto.
    """
    panes = await get_panes_summary(db, escopo)
    vencimentos = await get_vencimentos_summary(db, escopo)
    inspecoes = await get_inspecoes_ativas(db, escopo, supervisao)
    movimentacoes = await get_movimentacoes_recentes(db, escopo)
    frota = await get_frota_summary(db)

    return DashboardResumo(
        panes=panes,
        vencimentos=vencimentos,
        inspecoes_ativas=inspecoes,
        movimentacoes_recentes=movimentacoes,
        frota=frota,
    )
