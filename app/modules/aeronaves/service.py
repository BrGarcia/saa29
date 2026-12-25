"""
app/aeronaves/service.py
Camada de serviço (regras de negócio) para gestão de aeronaves.
"""

import logging
import uuid
from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.aeronaves.models import Aeronave, AeronaveHoras
from app.modules.aeronaves.schemas import AeronaveCreate, AeronaveUpdate, HorasLancamentos
from app.shared.core.enums import StatusAeronave, StatusPane
from app.shared.core import exceptions as domain_exc
from app.shared.core.tempo import agora_utc

logger = logging.getLogger(__name__)


async def buscar_aeronave(
    db: AsyncSession,
    aeronave_id: uuid.UUID,
) -> Aeronave | None:
    """Busca uma aeronave pelo seu ID único."""
    result = await db.execute(select(Aeronave).where(Aeronave.id == aeronave_id))
    return result.scalar_one_or_none()


async def buscar_por_matricula(db: AsyncSession, matricula: str) -> Aeronave | None:
    """Busca uma aeronave pela matrícula."""
    result = await db.execute(select(Aeronave).where(Aeronave.matricula == matricula))
    return result.scalar_one_or_none()


async def buscar_pendencias(db: AsyncSession, aeronave_id: uuid.UUID) -> tuple[bool, bool]:
    """Diz se a aeronave tem pane aberta e se tem inspeção ativa, nessa ordem."""
    from app.modules.inspecoes.models import Inspecao
    from app.modules.inspecoes.service import STATUS_ATIVOS
    from app.modules.panes.models import Pane

    tem_pane = exists().where(
        Pane.aeronave_id == aeronave_id,
        Pane.status == StatusPane.ABERTA.value,
        Pane.ativo.is_(True),
    )
    tem_inspecao = exists().where(
        Inspecao.aeronave_id == aeronave_id,
        Inspecao.status.in_(STATUS_ATIVOS),
    )
    pane, inspecao = (await db.execute(select(tem_pane, tem_inspecao))).one()
    return bool(pane), bool(inspecao)


async def listar_aeronaves(
    db: AsyncSession,
    incluir_inativas: bool = False,
    skip: int = 0,
    limit: int = 100,
) -> list[Aeronave]:
    """Retorna a lista de todas as aeronaves cadastradas.

    Apenas leitura (RISCO-03, docs/backlog/revisor/achados_aeronaves.md):
    antes, esta função também gravava no banco para "corrigir" o status de
    aeronaves com pane/inspeção órfã — efeito colateral inesperado num
    endpoint GET, e reimplementação incompleta (BUG-02) da regra canônica em
    `panes.service.sincronizar_status_aeronave`, já chamada em todos os
    pontos reais de mutação (abrir/concluir pane e inspeção).
    """
    query = select(Aeronave)
    if not incluir_inativas:
        query = query.where(Aeronave.status != StatusAeronave.INATIVA)
    result = await db.execute(query.order_by(Aeronave.matricula).offset(skip).limit(limit))
    return list(result.scalars().all())


async def alternar_status_aeronave(
    db: AsyncSession,
    aeronave_id: uuid.UUID,
) -> Aeronave:
    """Inativa a aeronave ou a reativa.

    Inativar é permitido mesmo com inspeção ativa, que continua aberta (LC-35).

    Ao reativar, a situação é recalculada pelo que está aberto agora: inspeção
    ativa, depois pane aberta. `status_anterior_inativacao` só mantém ESTOCADA e
    INDISPONIVEL: reativar nunca libera sozinho uma aeronave que estava parada.
    ESTOCADA também vale quando era a situação antes de uma inspeção encerrada
    com a aeronave inativa (LC-63).

    Raises:
        EntidadeNaoEncontradaError: aeronave inexistente.
    """
    aeronave = await buscar_aeronave(db, aeronave_id)
    if not aeronave:
        raise domain_exc.EntidadeNaoEncontradaError("Aeronave não encontrada.")

    if aeronave.status == StatusAeronave.INATIVA:
        anterior = aeronave.status_anterior_inativacao
        tem_pane, tem_inspecao = await buscar_pendencias(db, aeronave_id)
        if tem_inspecao:
            aeronave.status = StatusAeronave.INSPECAO
        elif StatusAeronave.ESTOCADA in (anterior, aeronave.status_anterior_inspecao):
            aeronave.status = StatusAeronave.ESTOCADA
        elif tem_pane or anterior == StatusAeronave.INDISPONIVEL:
            aeronave.status = StatusAeronave.INDISPONIVEL
        else:
            aeronave.status = StatusAeronave.DISPONIVEL
        if not tem_inspecao:
            aeronave.status_anterior_inspecao = None
        aeronave.status_anterior_inativacao = None
    else:
        aeronave.status_anterior_inativacao = aeronave.status
        aeronave.status = StatusAeronave.INATIVA

    await db.flush()
    return aeronave


async def criar_aeronave(
    db: AsyncSession,
    dados: AeronaveCreate,
) -> Aeronave:
    """Cadastra uma nova aeronave no sistema.

    Raises:
        ConflitoNegocioError: matrícula ou serial number já cadastrados
            (checagem prévia ou violação de UNIQUE por criação concorrente);
            status INSPEÇÃO informado na criação (BUG-01 — a única fonte
            legítima desse status é o módulo de inspeções, mesma guarda já
            aplicada em `atualizar_aeronave`).
    """
    if dados.status == StatusAeronave.INSPECAO:
        raise domain_exc.ConflitoNegocioError(
            "Não é possível cadastrar uma aeronave já em INSPEÇÃO. Use o módulo de Inspeções."
        )

    # Verificar unicidade de matricula
    if await buscar_por_matricula(db, dados.matricula):
        raise domain_exc.ConflitoNegocioError(f"Matrícula '{dados.matricula}' já cadastrada.")

    # Verificar unicidade de serial_number
    res_sn = await db.execute(select(Aeronave).where(Aeronave.serial_number == dados.serial_number))
    if res_sn.scalar_one_or_none():
        raise domain_exc.ConflitoNegocioError(f"Serial number '{dados.serial_number}' já cadastrado.")

    aeronave = Aeronave(**dados.model_dump())
    try:
        # SAVEPOINT: em caso de criação concorrente com a mesma matrícula/serial,
        # desfaz apenas este insert e mantém a transação da requisição utilizável.
        async with db.begin_nested():
            db.add(aeronave)
            await db.flush()
    except IntegrityError as exc:
        logger.warning(
            "Conflito de UNIQUE ao criar aeronave (matricula=%s, serial=%s): %s",
            dados.matricula, dados.serial_number, exc.orig,
        )
        raise domain_exc.ConflitoNegocioError(
            f"Matrícula '{dados.matricula}' ou serial number '{dados.serial_number}' já cadastrados."
        ) from exc
    return aeronave


async def _validar_status_manual(
    db: AsyncSession, aeronave: Aeronave, novo_status: StatusAeronave
) -> None:
    """Situação escolhida à mão (RN-15).

    "Disponível" com pane aberta é permitido: há pane que não compromete o voo.
    Já a inspeção prende a aeronave até ser encerrada ou a aeronave, inativada.
    """
    if novo_status == StatusAeronave.INSPECAO:
        raise domain_exc.ConflitoNegocioError(
            "Não é possível definir o status como INSPEÇÃO via edição manual. Use o módulo de Inspeções."
        )
    if StatusAeronave.INATIVA in (novo_status, aeronave.status):
        raise domain_exc.ConflitoNegocioError(
            "Para inativar ou reativar a aeronave, use a mudança de situação."
        )
    _, tem_inspecao = await buscar_pendencias(db, aeronave.id)
    if tem_inspecao:
        raise domain_exc.ConflitoNegocioError(
            "Aeronave em inspeção ativa. Conclua a inspeção ou inative a aeronave."
        )


async def alterar_status(
    db: AsyncSession, aeronave_id: uuid.UUID, novo_status: StatusAeronave
) -> Aeronave:
    """Muda a situação da aeronave, incluindo inativar e reativar (RN-15).

    Ao reativar, vale a situação escolhida, exceto se houver inspeção ativa: aí a
    aeronave volta em INSPEÇÃO.

    Raises:
        EntidadeNaoEncontradaError: aeronave inexistente.
        ConflitoNegocioError: situação que não pode ser escolhida à mão.
    """
    aeronave = await buscar_aeronave(db, aeronave_id)
    if not aeronave:
        raise domain_exc.EntidadeNaoEncontradaError("Aeronave não encontrada.")
    if novo_status == aeronave.status:
        return aeronave

    if novo_status == StatusAeronave.INATIVA:
        return await alternar_status_aeronave(db, aeronave_id)
    if aeronave.status == StatusAeronave.INATIVA and novo_status != StatusAeronave.INSPECAO:
        await alternar_status_aeronave(db, aeronave_id)
        if aeronave.status in (StatusAeronave.INSPECAO, novo_status):
            return aeronave

    await _validar_status_manual(db, aeronave, novo_status)
    aeronave.status = novo_status
    await db.flush()
    return aeronave


async def atualizar_aeronave(
    db: AsyncSession,
    aeronave_id: uuid.UUID,
    dados: AeronaveUpdate,
) -> Aeronave:
    """Atualiza os dados de uma aeronave existente.

    Raises:
        EntidadeNaoEncontradaError: aeronave inexistente.
        ConflitoNegocioError: situação que não pode ser escolhida à mão (ver
            `_validar_status_manual`); matrícula/serial number já usados por outra aeronave
            (checagem prévia ou violação de UNIQUE por atualização concorrente).
    """
    aeronave = await buscar_aeronave(db, aeronave_id)
    if not aeronave:
        raise domain_exc.EntidadeNaoEncontradaError("Aeronave não encontrada.")

    changes = dados.model_dump(exclude_unset=True)

    novo_status = changes.get("status", aeronave.status)
    if novo_status != aeronave.status:
        await _validar_status_manual(db, aeronave, novo_status)

    if "matricula" in changes and changes["matricula"] != aeronave.matricula:
        if await buscar_por_matricula(db, changes["matricula"]):
            raise domain_exc.ConflitoNegocioError(f"Matrícula '{changes['matricula']}' já cadastrada.")

    if "serial_number" in changes and changes["serial_number"] != aeronave.serial_number:
        res_sn = await db.execute(select(Aeronave).where(Aeronave.serial_number == changes["serial_number"]))
        if res_sn.scalar_one_or_none():
            raise domain_exc.ConflitoNegocioError(f"Serial number '{changes['serial_number']}' já cadastrado.")

    for campo, valor in changes.items():
        setattr(aeronave, campo, valor)

    try:
        # SAVEPOINT: mesma rede de segurança de criar_aeronave, para o caso de
        # duas requisições concorrentes trocarem matrícula/serial para o
        # mesmo valor.
        async with db.begin_nested():
            await db.flush()
    except IntegrityError as exc:
        logger.warning("Conflito de UNIQUE ao atualizar aeronave %s: %s", aeronave_id, exc.orig)
        raise domain_exc.ConflitoNegocioError(
            "Matrícula ou serial number já cadastrados para outra aeronave."
        ) from exc
    return aeronave


# ============================================================
# Horas de voo
# ============================================================

async def _ultimos_lancamentos(db: AsyncSession) -> dict[uuid.UUID, AeronaveHoras]:
    """Último lançamento de cada aeronave, pela data da leitura."""
    ordem = func.row_number().over(
        partition_by=AeronaveHoras.aeronave_id,
        order_by=(AeronaveHoras.data.desc(), AeronaveHoras.created_at.desc()),
    ).label("ordem")
    numerados = select(AeronaveHoras.id, ordem).subquery()
    lancamentos = await db.scalars(
        select(AeronaveHoras)
        .join(numerados, numerados.c.id == AeronaveHoras.id)
        .where(numerados.c.ordem == 1)
        .options(selectinload(AeronaveHoras.usuario))
        .execution_options(populate_existing=True)
    )
    return {x.aeronave_id: x for x in lancamentos}


async def listar_horas_da_frota(db: AsyncSession) -> list[tuple[Aeronave, AeronaveHoras | None]]:
    """Aeronaves não inativas com o último lançamento de cada uma."""
    ultimos = await _ultimos_lancamentos(db)
    return [(a, ultimos.get(a.id)) for a in await listar_aeronaves(db, limit=1000)]


async def listar_historico_horas(db: AsyncSession, aeronave_id: uuid.UUID) -> list[AeronaveHoras]:
    """Lançamentos da aeronave, do mais recente para o mais antigo.

    Raises:
        EntidadeNaoEncontradaError: aeronave inexistente.
    """
    if not await buscar_aeronave(db, aeronave_id):
        raise domain_exc.EntidadeNaoEncontradaError("Aeronave não encontrada.")
    return list(await db.scalars(
        select(AeronaveHoras)
        .where(AeronaveHoras.aeronave_id == aeronave_id)
        .options(selectinload(AeronaveHoras.usuario))
        .order_by(AeronaveHoras.data.desc(), AeronaveHoras.created_at.desc())
    ))


async def lancar_horas(db: AsyncSession, dados: HorasLancamentos, usuario_id: uuid.UUID) -> None:
    """Grava as leituras do dia e atualiza o total de cada aeronave. Todas ou nenhuma.

    Raises:
        EntidadeNaoEncontradaError: aeronave inexistente.
        ConflitoNegocioError: data anterior ao último lançamento, ou número menor
            que o anterior sem confirmação.
    """
    aeronaves = {
        a.id: a for a in await db.scalars(
            select(Aeronave).where(Aeronave.id.in_([x.aeronave_id for x in dados.lancamentos]))
        )
    }
    ultimos = await _ultimos_lancamentos(db)
    menores = []
    for lancamento in dados.lancamentos:
        aeronave = aeronaves.get(lancamento.aeronave_id)
        if not aeronave:
            raise domain_exc.EntidadeNaoEncontradaError("Aeronave não encontrada.")
        ultimo = ultimos.get(aeronave.id)
        if ultimo and dados.data < ultimo.data:
            raise domain_exc.ConflitoNegocioError(
                f"A aeronave {aeronave.matricula} já tem leitura de {ultimo.data:%d/%m/%Y}. "
                "Use essa data ou uma depois."
            )
        if lancamento.horas < aeronave.horas_voo_total:
            menores.append(aeronave.matricula)
    if menores and not dados.confirmar_menor:
        raise domain_exc.ConflitoNegocioError(
            f"Horas menores que as da última leitura em {', '.join(sorted(menores))}. Confira e confirme."
        )

    for lancamento in dados.lancamentos:
        aeronave = aeronaves[lancamento.aeronave_id]
        db.add(AeronaveHoras(
            aeronave_id=aeronave.id, horas=lancamento.horas, data=dados.data,
            usuario_id=usuario_id, created_at=agora_utc(),
        ))
        aeronave.horas_voo_total = lancamento.horas
        aeronave.horas_atualizadas_em = agora_utc()
    await db.flush()
