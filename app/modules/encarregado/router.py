"""
app/modules/encarregado/router.py
Endpoints REST do módulo Encarregado — Ciência de Alterações
(feature_encarregado_ciencia.md v2.0, §8).

Leitura aberta a qualquer autenticado; dar/desfazer ciência restrito a
ENCARREGADO/ADMINISTRADOR (§6).
"""

import uuid

from fastapi import APIRouter, status

from app.bootstrap.dependencies import CurrentUser, DBSession, EncarregadoOuAdmin, EscopoAtual
from app.modules.encarregado import schemas, service

router = APIRouter()


@router.get(
    "/pendentes",
    response_model=schemas.ListaPendentesResponse,
    summary="Listar alterações pendentes de ciência, agrupadas por categoria",
)
async def listar_pendentes(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
) -> schemas.ListaPendentesResponse:
    return await service.listar_pendentes(db, escopo)


@router.post(
    "/ciencia",
    response_model=schemas.CienciaOut,
    status_code=status.HTTP_200_OK,
    summary="Registrar ciência de um item (idempotente)",
)
async def dar_ciencia(
    dados: schemas.DarCienciaRequest,
    db: DBSession,
    usuario_atual: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> schemas.CienciaOut:
    return await service.dar_ciencia(db, dados, usuario_atual.id, escopo)


@router.post(
    "/ciencia/lote",
    response_model=schemas.CienciaEmLoteOut,
    summary="Registrar ciência de todos os itens pendentes de uma categoria",
)
async def dar_ciencia_em_lote(
    dados: schemas.DarCienciaEmLoteRequest,
    db: DBSession,
    usuario_atual: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> schemas.CienciaEmLoteOut:
    return await service.dar_ciencia_em_lote(db, dados, usuario_atual.id, escopo)


@router.post(
    "/ciencia/lote/desfazer",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Desfazer um lote de ciências",
)
async def desfazer_ciencias(
    dados: schemas.DesfazerCienciasRequest,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> None:
    await service.desfazer_ciencias(db, dados.ids, escopo)


@router.delete(
    "/ciencia/{ciencia_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Desfazer uma ciência já registrada",
)
async def desfazer_ciencia(
    ciencia_id: uuid.UUID,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> None:
    await service.desfazer_ciencia(db, ciencia_id, escopo)
