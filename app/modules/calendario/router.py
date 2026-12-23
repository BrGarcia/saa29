"""
Router do módulo de calendário.
"""

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, status

from app.bootstrap.dependencies import AdminRequired, CurrentUser, DBSession
from app.modules.calendario import schemas, service
from app.shared.core.tempo import entrada_em_utc


router = APIRouter()


@router.get("/tipos", response_model=list[schemas.EventTypeOut])
async def listar_tipos_evento(
    db: DBSession,
    _: CurrentUser,
    only_active: bool = Query(True),
):
    tipos = await service.list_event_types(db, only_active=only_active)
    return [schemas.EventTypeOut.model_validate(tipo) for tipo in tipos]


@router.post("/tipos", response_model=schemas.EventTypeOut, status_code=status.HTTP_201_CREATED)
async def criar_tipo_evento(
    data: schemas.EventTypeCreate,
    db: DBSession,
    _: AdminRequired,
):
    # LookupError/PermissionError já viravam domain_exc no service (MELHORIA-05)
    # — HTTPException tipada se propaga sozinha, sem precisar de except aqui.
    try:
        tipo = await service.create_event_type(db, data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return schemas.EventTypeOut.model_validate(tipo)


@router.put("/tipos/{type_id}", response_model=schemas.EventTypeOut)
async def atualizar_tipo_evento(
    type_id: uuid.UUID,
    data: schemas.EventTypeUpdate,
    db: DBSession,
    _: AdminRequired,
):
    try:
        tipo = await service.update_event_type(db, type_id, data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return schemas.EventTypeOut.model_validate(tipo)


@router.delete("/tipos/{type_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deletar_tipo_evento(
    type_id: uuid.UUID,
    db: DBSession,
    _: AdminRequired,
):
    try:
        await service.delete_event_type(db, type_id)
        return None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/indisponiveis", response_model=list[schemas.IndisponibilidadeOut])
async def listar_indisponiveis(db: DBSession, usuario_atual: CurrentUser) -> list[schemas.IndisponibilidadeOut]:
    """Militares indisponíveis hoje, segundo o Calendário."""
    return await service.listar_indisponiveis_hoje(db, usuario_atual)


@router.get("/eventos", response_model=list[schemas.CalendarEventPayload])
async def listar_eventos(
    db: DBSession,
    current_user: CurrentUser,
    start_date: datetime = Query(...),
    end_date: datetime = Query(...),
):
    start_date, end_date = entrada_em_utc(start_date), entrada_em_utc(end_date)
    if end_date < start_date:
        raise HTTPException(status_code=422, detail="A data final não pode ser anterior à inicial.")
    # 10.4 — limite máximo de range para evitar DoS
    if (end_date - start_date).days > 366:
        raise HTTPException(status_code=422, detail="O período máximo é de 366 dias.")
    return await service.get_events(db, start_date, end_date, current_user)


@router.post("/eventos", response_model=schemas.CalendarEventOut, status_code=status.HTTP_201_CREATED)
async def criar_evento(
    data: schemas.CalendarEventCreate,
    db: DBSession,
    current_user: CurrentUser,
):
    try:
        return await service.create_event(db, data, current_user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.put("/eventos/{event_id}", response_model=schemas.CalendarEventOut)
async def atualizar_evento(
    event_id: uuid.UUID,
    data: schemas.CalendarEventUpdate,
    db: DBSession,
    current_user: CurrentUser,
):
    try:
        return await service.update_event(db, event_id, data, current_user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# 10.3 — AdminRequired delega 403 ao framework antes de chegar ao service
@router.delete("/eventos/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remover_evento(
    event_id: uuid.UUID,
    db: DBSession,
    current_user: AdminRequired,
):
    deleted = await service.delete_event(db, event_id, current_user)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evento não encontrado.")
    return None
