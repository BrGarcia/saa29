"""
app/modules/pedidos/service.py
Camada de serviço da Central de Pedidos — regras de negócio do ciclo de
vida administrativo/logístico (feature_controle_pedidos.md v2.0, §4).
"""

import uuid

from sqlalchemy import case, false, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.aeronaves.models import Aeronave
from app.modules.aeronaves.service import buscar_aeronave
from app.modules.pedidos.models import Pedido
from app.modules.pedidos.schemas import (
    FiltroPedido,
    PedidoCancelar,
    PedidoCreate,
    PedidoOut,
    PedidoResumo,
    PedidoUpdate,
)
from app.shared.contracts import OficinaDoPnLookup
from app.shared.core import exceptions as domain_exc
from app.shared.core.db_utils import contem_texto
from app.shared.core.enums import Janela, StatusPedido, TipoPedido
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import agora_utc, hoje_local

NAO_ENCONTRADO = "Pedido não encontrado."

_RELACOES_EAGER = (
    selectinload(Pedido.aeronave),
    selectinload(Pedido.solicitante),
    selectinload(Pedido.atendido_por),
    selectinload(Pedido.cancelado_por),
    selectinload(Pedido.excluido_por),
    selectinload(Pedido.restaurado_por),
)


def _to_out(pedido: Pedido) -> PedidoOut:
    """Monta o PedidoOut plano a partir do ORM.

    Pressupõe que as relações de `_RELACOES_EAGER` já foram carregadas —
    acessá-las sem isso dispararia lazy-load síncrono sob AsyncSession (MissingGreenlet).
    """
    return PedidoOut(
        id=pedido.id,
        numero_pedido=pedido.numero_pedido,
        aeronave_id=pedido.aeronave_id,
        aeronave_matricula=pedido.aeronave.matricula if pedido.aeronave else "",
        part_number=pedido.part_number,
        nomenclatura=pedido.nomenclatura,
        oficina=pedido.oficina,
        tipo_pedido=pedido.tipo_pedido,
        numero_emergencia=pedido.numero_emergencia,
        status=pedido.status,
        quantidade=pedido.quantidade,
        observacao=pedido.observacao,
        data_pedido=pedido.data_pedido,
        data_atendimento=pedido.data_atendimento,
        data_cancelamento=pedido.data_cancelamento,
        motivo_cancelamento=pedido.motivo_cancelamento,
        solicitante_trigrama=pedido.solicitante.trigrama if pedido.solicitante else None,
        atendido_por_trigrama=pedido.atendido_por.trigrama if pedido.atendido_por else None,
        cancelado_por_trigrama=pedido.cancelado_por.trigrama if pedido.cancelado_por else None,
        excluido_por_trigrama=pedido.excluido_por.trigrama if pedido.excluido_por else None,
        data_exclusao=pedido.data_exclusao,
        restaurado_por_trigrama=pedido.restaurado_por.trigrama if pedido.restaurado_por else None,
        data_restauracao=pedido.data_restauracao,
        ativo=pedido.ativo,
        created_at=pedido.created_at,
    )


async def _numero_pedido_em_uso(
    db: AsyncSession, numero: str, excluir_id: uuid.UUID | None = None
) -> bool:
    """Checa se o número já está em uso.

    NÃO filtra por `ativo`: a UNIQUE do banco cobre também os pedidos
    soft-deleted, então um pedido na lixeira continua ocupando o número —
    do contrário este pre-check passaria e o INSERT/UPDATE quebraria com
    IntegrityError.
    """
    query = select(Pedido.id).where(Pedido.numero_pedido == numero)
    if excluir_id is not None:
        query = query.where(Pedido.id != excluir_id)
    return (await db.execute(query.limit(1))).scalar_one_or_none() is not None


async def _definir_oficina(
    db: AsyncSession, part_number: str, informada: str | None, escopo: Escopo, oficina_do_pn: OficinaDoPnLookup
) -> str | None:
    """Quem define é o P/N. Fora do cadastro, vale a escolha da pessoa ou nenhuma."""
    do_pn = await oficina_do_pn(db, part_number)
    if do_pn:
        escopo.exigir_ativas([do_pn])
        if do_pn not in escopo.atua:
            raise domain_exc.PermissaoNegadaError(
                f"O P/N {part_number} é da oficina {do_pn}, e você não atua nela. O pedido precisa ser feito por quem atua."
            )
        if informada and informada != do_pn:
            raise domain_exc.ConflitoNegocioError(f"O P/N {part_number} é da oficina {do_pn}.")
        return do_pn
    if informada or not escopo.atua:  # quem não atua em nenhuma é recusado
        return escopo.oficina_do_registro(informada)
    # Com uma só ativa, não há o que escolher.
    return escopo.ativas[0] if len(escopo.ativas) == 1 else None


def _query_base(filtros: FiltroPedido | None, escopo: Escopo):
    """Monta o SELECT + WHERE compartilhado por listagem, contagem e resumo.

    Pedido sem oficina é das duas: aparece para quem vê alguma, com o seletor em
    qualquer posição.
    """
    query = select(Pedido)
    if escopo.permitidas(Janela.PEDIDOS):
        query = query.where(or_(Pedido.oficina.in_(escopo.visiveis(Janela.PEDIDOS)), Pedido.oficina.is_(None)))
    else:
        query = query.where(false())

    mostrar_excluidos = filtros.excluidos if filtros else False
    if mostrar_excluidos:
        query = query.where(Pedido.ativo == False)  # noqa: E712
    else:
        query = query.where(Pedido.ativo == True)  # noqa: E712

    if filtros:
        if filtros.status:
            query = query.where(Pedido.status == filtros.status.value)
        if filtros.tipo_pedido:
            query = query.where(Pedido.tipo_pedido == filtros.tipo_pedido.value)
        if filtros.aeronave_id:
            query = query.where(Pedido.aeronave_id == filtros.aeronave_id)
        if filtros.texto:
            query = query.outerjoin(Aeronave, Pedido.aeronave_id == Aeronave.id).where(
                or_(
                    contem_texto(Pedido.numero_pedido, filtros.texto),
                    contem_texto(Pedido.part_number, filtros.texto),
                    contem_texto(Pedido.nomenclatura, filtros.texto),
                    contem_texto(Aeronave.matricula, filtros.texto),
                )
            )

    return query


async def criar_pedido(
    db: AsyncSession,
    dados: PedidoCreate,
    solicitante_id: uuid.UUID,
    escopo: Escopo,
    oficina_do_pn: OficinaDoPnLookup,
) -> Pedido:
    """Cria um novo pedido. Status inicial sempre PENDENTE (RN-05).

    RN-02: `numero_pedido` é informado manualmente pelo usuário — é o número
    emitido no sistema interno da FAB, apenas transcrito para o SAA29. O
    servidor não gera mais número nenhum; só garante unicidade.

    Aeronave INATIVA é aceita: o material pode ser justamente para reativá-la.
    A tela avisa (decisão do responsável, LC-75).
    """
    aeronave = await buscar_aeronave(db, dados.aeronave_id)
    if not aeronave:
        raise domain_exc.EntidadeNaoEncontradaError("Aeronave não encontrada.")

    # RN-03/RN-04: reforçado no servidor como defesa em profundidade, além
    # da validação já feita no schema PedidoCreate.
    numero_emergencia = dados.numero_emergencia
    if dados.tipo_pedido == TipoPedido.EMERGENCIA and not numero_emergencia:
        raise domain_exc.ConflitoNegocioError(
            "numero_emergencia é obrigatório para pedidos de EMERGENCIA."
        )
    if dados.tipo_pedido == TipoPedido.NORMAL:
        numero_emergencia = None

    oficina = await _definir_oficina(db, dados.part_number, dados.oficina, escopo, oficina_do_pn)
    if await _numero_pedido_em_uso(db, dados.numero_pedido):
        raise domain_exc.ConflitoNegocioError(
            f"Já existe um pedido com o número '{dados.numero_pedido}'."
        )

    pedido = Pedido(
        numero_pedido=dados.numero_pedido,
        aeronave_id=dados.aeronave_id,
        part_number=dados.part_number,
        nomenclatura=dados.nomenclatura,
        oficina=oficina,
        tipo_pedido=dados.tipo_pedido.value,
        numero_emergencia=numero_emergencia,
        quantidade=dados.quantidade,
        status=StatusPedido.PENDENTE.value,
        observacao=dados.observacao,
        data_pedido=hoje_local(),
        solicitante_id=solicitante_id,
    )
    try:
        # SAVEPOINT: cobre a corrida entre duas criações concorrentes com o
        # mesmo numero_pedido (o pre-check acima não é atômico sozinho).
        async with db.begin_nested():
            db.add(pedido)
            await db.flush()
    except IntegrityError as exc:
        raise domain_exc.ConflitoNegocioError(
            f"Já existe um pedido com o número '{dados.numero_pedido}'."
        ) from exc

    await db.refresh(pedido, ["aeronave", "solicitante"])
    return pedido


async def listar_pedidos(db: AsyncSession, filtros: FiltroPedido, escopo: Escopo) -> tuple[list[Pedido], int]:
    """Lista pedidos com filtros e paginação. Retorna (itens, total)."""
    query = _query_base(filtros, escopo)

    # `maintain_column_froms=True`: sem isso, with_only_columns recalcula o
    # FROM a partir apenas das novas colunas — como func.count(Pedido.id)
    # não referencia Aeronave, o outerjoin usado pelo filtro `texto` seria
    # descartado silenciosamente, mas o WHERE (que ainda cita
    # Aeronave.matricula) continuaria ali, quebrando a query.
    total_query = query.with_only_columns(func.count(Pedido.id), maintain_column_froms=True)
    total = (await db.execute(total_query)).scalar_one()

    query = (
        query.order_by(Pedido.data_pedido.desc(), Pedido.created_at.desc())
        .offset(filtros.skip)
        .limit(filtros.limit)
        .options(*_RELACOES_EAGER)
    )
    result = await db.execute(query)
    itens = list(result.scalars().unique().all())
    return itens, int(total)


async def obter_resumo(db: AsyncSession, filtros: FiltroPedido, escopo: Escopo) -> PedidoResumo:
    """Contadores agregados para os cards de resumo — respeita os mesmos
    filtros da listagem (exceto paginação), numa única query."""
    base = _query_base(filtros, escopo)
    agregada = base.with_only_columns(
        func.count().label("total"),
        func.sum(case((Pedido.status == StatusPedido.PENDENTE.value, 1), else_=0)).label("pendentes"),
        func.sum(case((Pedido.status == StatusPedido.ATENDIDO.value, 1), else_=0)).label("atendidos"),
        func.sum(case((Pedido.status == StatusPedido.CANCELADO.value, 1), else_=0)).label("cancelados"),
        func.sum(case((Pedido.tipo_pedido == TipoPedido.EMERGENCIA.value, 1), else_=0)).label("emergencias"),
        maintain_column_froms=True,
    )

    row = (await db.execute(agregada)).one()
    return PedidoResumo(
        total=row.total or 0,
        pendentes=row.pendentes or 0,
        atendidos=row.atendidos or 0,
        cancelados=row.cancelados or 0,
        emergencias=row.emergencias or 0,
    )


def _oficinas_do(pedido: Pedido, escopo: Escopo) -> tuple[str, ...]:
    """Pedido sem oficina é das duas."""
    return (pedido.oficina,) if pedido.oficina else escopo.ativas


async def buscar_pedido(
    db: AsyncSession, pedido_id: uuid.UUID, escopo: Escopo, incluir_inativos: bool = False
) -> Pedido:
    """Raises: EntidadeNaoEncontradaError, também para o pedido de oficina que a pessoa não vê."""
    query = select(Pedido).where(Pedido.id == pedido_id).options(*_RELACOES_EAGER)
    if not incluir_inativos:
        query = query.where(Pedido.ativo == True)  # noqa: E712
    pedido = (await db.execute(query)).scalar_one_or_none()
    if pedido is None:
        raise domain_exc.EntidadeNaoEncontradaError(NAO_ENCONTRADO)
    escopo.exigir_visao(Janela.PEDIDOS, _oficinas_do(pedido, escopo), NAO_ENCONTRADO)
    return pedido


async def _abrir_para_alterar(
    db: AsyncSession, pedido_id: uuid.UUID, escopo: Escopo, incluir_inativos: bool = False
) -> Pedido:
    pedido = await buscar_pedido(db, pedido_id, escopo, incluir_inativos)
    escopo.exigir_atuacao(Janela.PEDIDOS, _oficinas_do(pedido, escopo), NAO_ENCONTRADO)
    return pedido


async def editar_pedido(
    db: AsyncSession, pedido_id: uuid.UUID, dados: PedidoUpdate, escopo: Escopo, oficina_do_pn: OficinaDoPnLookup
) -> Pedido:
    """RN-09: apenas pedidos PENDENTE podem ser editados."""
    pedido = await _abrir_para_alterar(db, pedido_id, escopo)

    if StatusPedido(pedido.status) != StatusPedido.PENDENTE:
        raise domain_exc.ConflitoNegocioError(
            "Apenas pedidos com status PENDENTE podem ser editados."
        )

    if dados.numero_pedido is not None and dados.numero_pedido != pedido.numero_pedido:
        if await _numero_pedido_em_uso(db, dados.numero_pedido, excluir_id=pedido_id):
            raise domain_exc.ConflitoNegocioError(
                f"Já existe um pedido com o número '{dados.numero_pedido}'."
            )
        pedido.numero_pedido = dados.numero_pedido
    # A oficina só é revista se o P/N ou ela mesma mudar.
    escolheu = "oficina" in dados.model_fields_set
    outro_pn = dados.part_number is not None and dados.part_number != pedido.part_number
    if outro_pn or (escolheu and dados.oficina != pedido.oficina):
        definida = await _definir_oficina(
            db, dados.part_number or pedido.part_number, dados.oficina, escopo, oficina_do_pn
        )
        pedido.oficina = definida if escolheu else definida or pedido.oficina
    if dados.part_number is not None:
        pedido.part_number = dados.part_number
    if dados.nomenclatura is not None:
        pedido.nomenclatura = dados.nomenclatura
    if dados.quantidade is not None:
        pedido.quantidade = dados.quantidade
    if "observacao" in dados.model_fields_set:
        pedido.observacao = dados.observacao
    if dados.tipo_pedido is not None:
        pedido.tipo_pedido = dados.tipo_pedido.value
    if "numero_emergencia" in dados.model_fields_set:
        pedido.numero_emergencia = dados.numero_emergencia

    # Reforça a coerência tipo/emergência após aplicar as mudanças (RN-03/RN-04).
    if pedido.tipo_pedido == TipoPedido.NORMAL.value:
        pedido.numero_emergencia = None
    elif pedido.tipo_pedido == TipoPedido.EMERGENCIA.value and not pedido.numero_emergencia:
        raise domain_exc.ConflitoNegocioError(
            "numero_emergencia é obrigatório para pedidos de EMERGENCIA."
        )

    try:
        # SAVEPOINT: cobre a corrida entre duas edições concorrentes trocando
        # para o mesmo numero_pedido (o pre-check acima não é atômico sozinho).
        async with db.begin_nested():
            await db.flush()
    except IntegrityError as exc:
        raise domain_exc.ConflitoNegocioError(
            f"Já existe um pedido com o número '{dados.numero_pedido}'."
        ) from exc

    return pedido


async def atender_pedido(db: AsyncSession, pedido_id: uuid.UUID, usuario_id: uuid.UUID, escopo: Escopo) -> Pedido:
    """RN-10/RN-11: marcação puramente administrativa — não escreve em
    nenhuma outra tabela (inventário/instalações permanecem intocados)."""
    pedido = await _abrir_para_alterar(db, pedido_id, escopo)

    if StatusPedido(pedido.status) != StatusPedido.PENDENTE:
        raise domain_exc.ConflitoNegocioError(
            "Apenas pedidos com status PENDENTE podem ser atendidos."
        )

    pedido.status = StatusPedido.ATENDIDO.value
    pedido.data_atendimento = agora_utc()
    pedido.atendido_por_id = usuario_id

    await db.flush()
    await db.refresh(pedido, ["atendido_por"])
    return pedido


async def cancelar_pedido(
    db: AsyncSession, pedido_id: uuid.UUID, usuario_id: uuid.UUID, dados: PedidoCancelar, escopo: Escopo
) -> Pedido:
    """RN-10/RN-12: cancelamento exige motivo e só é permitido a partir de PENDENTE."""
    pedido = await _abrir_para_alterar(db, pedido_id, escopo)

    if StatusPedido(pedido.status) != StatusPedido.PENDENTE:
        raise domain_exc.ConflitoNegocioError(
            "Apenas pedidos com status PENDENTE podem ser cancelados."
        )

    pedido.status = StatusPedido.CANCELADO.value
    pedido.data_cancelamento = agora_utc()
    pedido.cancelado_por_id = usuario_id
    pedido.motivo_cancelamento = dados.motivo

    await db.flush()
    await db.refresh(pedido, ["cancelado_por"])
    return pedido


async def excluir_pedido(db: AsyncSession, pedido_id: uuid.UUID, usuario_id: uuid.UUID, escopo: Escopo) -> Pedido:
    """RN-13: soft delete. Idempotência — já inativo é conflito."""
    pedido = await _abrir_para_alterar(db, pedido_id, escopo, incluir_inativos=True)

    if not pedido.ativo:
        raise domain_exc.ConflitoNegocioError("Pedido já está excluído.")

    pedido.ativo = False
    pedido.excluido_por_id = usuario_id
    pedido.data_exclusao = agora_utc()
    await db.flush()
    await db.refresh(pedido, ["excluido_por"])
    return pedido


async def restaurar_pedido(
    db: AsyncSession, pedido_id: uuid.UUID, usuario_id: uuid.UUID, escopo: Escopo
) -> Pedido:
    """RN-13: restaura um pedido soft-deleted. Idempotência — já ativo é conflito."""
    pedido = await _abrir_para_alterar(db, pedido_id, escopo, incluir_inativos=True)

    if pedido.ativo:
        raise domain_exc.ConflitoNegocioError("Pedido já está ativo.")

    pedido.ativo = True
    pedido.restaurado_por_id = usuario_id
    pedido.data_restauracao = agora_utc()
    await db.flush()
    await db.refresh(pedido, ["restaurado_por"])
    return pedido
