"""
app/aeronaves/router.py
Endpoints de gestao de aeronaves.
"""

import uuid

from fastapi import APIRouter, HTTPException, Query, status

from app.modules.aeronaves import schemas, service
from app.bootstrap.dependencies import AdminRequired, CurrentUser, DBSession, EncarregadoOuAdmin, EscopoAtual

router = APIRouter()


@router.get(
    "/",
    response_model=list[schemas.AeronaveFrota],
    summary="Listar aeronaves",
    description="Retorna a lista de aeronaves cadastradas. (RF-15)",
)
async def listar_aeronaves(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    incluir_inativas: bool = Query(default=False),
) -> list[schemas.AeronaveFrota]:
    from app.modules.panes.service import oficinas_com_pane_aberta

    aeronaves = await service.listar_aeronaves(
        db,
        skip=skip,
        limit=limit,
        incluir_inativas=incluir_inativas,
    )
    com_pane = await oficinas_com_pane_aberta(db, escopo)
    resposta = []
    for aeronave in aeronaves:
        item = schemas.AeronaveFrota.model_validate(aeronave)
        item.oficinas_com_pane, item.pendencia_em_outra_oficina = com_pane.get(aeronave.id, ([], False))
        resposta.append(item)
    return resposta


@router.post(
    "/",
    response_model=schemas.AeronaveOut,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastrar aeronave",
)
async def criar_aeronave(
    dados: schemas.AeronaveCreate,
    db: DBSession,
    _: AdminRequired,
) -> schemas.AeronaveOut:
    aeronave = await service.criar_aeronave(db, dados)
    return schemas.AeronaveOut.model_validate(aeronave)


# As horas de voo vêm antes de /{aeronave_id}: "horas" seria lido como o id da aeronave.
@router.get("/horas", response_model=list[schemas.HorasFrotaOut], summary="Última leitura de horas de voo da frota")
async def listar_horas(db: DBSession, _: CurrentUser) -> list[schemas.HorasFrotaOut]:
    return [
        schemas.HorasFrotaOut(
            aeronave_id=aeronave.id, matricula=aeronave.matricula,
            horas=ultimo.horas if ultimo else aeronave.horas_voo_total or None, data=ultimo and ultimo.data, trigrama=ultimo and ultimo.trigrama,
        )
        for aeronave, ultimo in await service.listar_horas_da_frota(db)
    ]


@router.post(
    "/horas",
    response_model=list[schemas.HorasFrotaOut],
    status_code=status.HTTP_201_CREATED,
    summary="Lançar horas de voo",
    description="Grava as leituras de um dia, de uma ou mais aeronaves. Número menor que o anterior pede confirmação.",
)
async def lancar_horas(
    dados: schemas.HorasLancamentos, db: DBSession, usuario: EncarregadoOuAdmin
) -> list[schemas.HorasFrotaOut]:
    await service.lancar_horas(db, dados, usuario.id)
    return await listar_horas(db, usuario)


@router.get(
    "/{aeronave_id}/horas",
    response_model=list[schemas.HorasHistoricoOut],
    summary="Histórico das horas de voo da aeronave",
)
async def historico_horas(aeronave_id: uuid.UUID, db: DBSession, _: CurrentUser) -> list[schemas.HorasHistoricoOut]:
    return [schemas.HorasHistoricoOut.model_validate(h) for h in await service.listar_historico_horas(db, aeronave_id)]


@router.get(
    "/{aeronave_id}",
    response_model=schemas.AeronaveOut,
    summary="Detalhar aeronave",
)
async def buscar_aeronave(
    aeronave_id: uuid.UUID,
    db: DBSession,
    _: CurrentUser,
) -> schemas.AeronaveOut:
    aeronave = await service.buscar_aeronave(db, aeronave_id)
    if not aeronave:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aeronave não encontrada.",
        )
    return schemas.AeronaveOut.model_validate(aeronave)


@router.put(
    "/{aeronave_id}",
    response_model=schemas.AeronaveOut,
    summary="Atualizar aeronave",
)
async def atualizar_aeronave(
    aeronave_id: uuid.UUID,
    dados: schemas.AeronaveUpdate,
    db: DBSession,
    _: AdminRequired,
) -> schemas.AeronaveOut:
    aeronave = await service.atualizar_aeronave(db, aeronave_id, dados)
    return schemas.AeronaveOut.model_validate(aeronave)


@router.patch(
    "/{aeronave_id}/status",
    response_model=schemas.AeronaveOut,
    summary="Mudar a situação da aeronave",
    description="Inclui inativar e reativar. Com inspeção ativa, só é possível inativar.",
)
async def alterar_status(
    aeronave_id: uuid.UUID,
    dados: schemas.AeronaveStatusUpdate,
    db: DBSession,
    _: EncarregadoOuAdmin,
) -> schemas.AeronaveOut:
    aeronave = await service.alterar_status(db, aeronave_id, dados.status)
    return schemas.AeronaveOut.model_validate(aeronave)


@router.post(
    "/{aeronave_id}/toggle-status",
    response_model=schemas.AeronaveOut,
    summary="Alternar status operacional da aeronave",
)
async def alternar_status_aeronave(
    aeronave_id: uuid.UUID,
    db: DBSession,
    _: EncarregadoOuAdmin,
) -> schemas.AeronaveOut:
    aeronave = await service.alternar_status_aeronave(db, aeronave_id)
    return schemas.AeronaveOut.model_validate(aeronave)
