"""
app/modules/oficinas/router.py
"""

from fastapi import APIRouter

from app.bootstrap.dependencies import AdminRequired, CurrentUser, DBSession
from app.modules.auth import roles
from app.modules.oficinas import schemas, service
from app.shared.core import exceptions as domain_exc

router = APIRouter()


@router.get("/", response_model=list[schemas.OficinaOut], summary="Listar oficinas")
async def listar(db: DBSession, usuario: CurrentUser, todas: bool = False) -> list[schemas.OficinaOut]:
    """Oficinas ativas. `todas=true` inclui as inativas e é só do Administrador."""
    if todas and usuario.funcao not in roles.ADMIN_FUNCTIONS:
        raise domain_exc.PermissaoNegadaError("Só o Administrador vê as oficinas inativas.")
    return [schemas.OficinaOut.model_validate(o) for o in await service.listar_oficinas(db, todas)]


@router.put("/{sigla}", response_model=schemas.OficinaOut, summary="Ativar ou desativar oficina (Admin)")
async def definir_ativa(
    sigla: str, dados: schemas.OficinaUpdate, db: DBSession, _: AdminRequired,
) -> schemas.OficinaOut:
    """Desativar esconde tudo o que é da oficina, sem apagar nada."""
    return schemas.OficinaOut.model_validate(await service.definir_ativa(db, sigla, dados.ativa))
