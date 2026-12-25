"""
app/dependencies.py
Dependências reutilizáveis do FastAPI (injeção de dependência).
"""

from collections.abc import Iterable
from typing import AsyncGenerator, Annotated

from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import OAuth2PasswordBearer
from jwt import PyJWTError
from pydantic import StringConstraints
from sqlalchemy import literal, null, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap.database import get_session_factory
from app.modules.auth import roles
from app.modules.auth.models import Usuario, UsuarioConsulta, UsuarioOficina
from app.modules.equipamentos.oficina import oficina_do_pn
from app.modules.oficinas.models import Oficina
from app.shared.contracts import OficinaDoPnLookup
from app.shared.core.escopo import Escopo

# Esquema OAuth2 – endpoint de token em /auth/login
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency que fornece uma sessão de banco de dados assíncrona.
    A sessão é fechada automaticamente ao final de cada requisição.

    Uso:
        @router.get("/rota")
        async def endpoint(db: DBSession):
            ...
    """
    async with get_session_factory()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def get_token_from_request(
    request: Request,
    token_header: str | None = Depends(OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False))
) -> str:
    """Extrai JWT: tenta primeiro do header (Swagger/API), depois do Cookie (Web)."""
    if token_header:
        return token_header
    token_cookie = request.cookies.get("saa29_token")
    if token_cookie:
        return token_cookie
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Não autenticado.",
        headers={"WWW-Authenticate": "Bearer"},
    )

async def get_current_user(
    token: Annotated[str, Depends(get_token_from_request)],
    db: AsyncSession = Depends(get_db),
) -> Usuario:
    """
    Dependency que valida o token JWT e retorna o usuário autenticado.

    Lança HTTPException 401 se o token for inválido ou expirado.
    Lança HTTPException 401 se o usuário não existir mais no banco.

    Uso:
        @router.get("/protegida")
        async def endpoint(usuario: CurrentUser):
            return {"usuario": usuario.username}
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token inválido ou expirado.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        from app.modules.auth.security import decodificar_token, impressao_senha
        payload = decodificar_token(token)
        # Access e refresh tokens são assinados com a mesma chave/algoritmo —
        # sem esta checagem, um refresh token (validade de 7 dias) seria
        # aceito aqui como access token, ignorando a blacklist de access e a
        # janela de expiração de 15 minutos.
        if payload.get("type") != "access":
            raise credentials_exception
        username: str | None = payload.get("sub")
        jti: str | None = payload.get("jti")
        if username is None or jti is None:
            raise credentials_exception
            
        # Verificar Blacklist no banco de dados
        from sqlalchemy import select
        from app.modules.auth.models import TokenBlacklist
        result = await db.execute(select(TokenBlacklist).where(TokenBlacklist.jti == jti))
        if result.scalar_one_or_none() is not None:
            raise credentials_exception
            
    except PyJWTError as exc:
        raise credentials_exception from exc

    from app.modules.auth.service import buscar_por_username
    usuario = await buscar_por_username(db, username)
    if usuario is None or not usuario.ativo:
        raise credentials_exception
    # Senha trocada depois da emissão do token (LC-31).
    if payload.get("pwd") != impressao_senha(usuario.senha_hash):
        raise credentials_exception

    return usuario


# Anotações de tipo para uso nos endpoints (DX ergonômica)
DBSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[Usuario, Depends(get_current_user)]


async def carregar_escopo(db: AsyncSession, usuario: Usuario, selecionadas: Iterable[str] = ()) -> Escopo:
    """Lê o acesso no cadastro do momento: a mudança feita pelo Administrador vale na hora."""
    ativas = select(
        literal(0).label("tipo"), Oficina.ordem.label("ordem"), Oficina.sigla.label("sigla"), null().label("janela"),
    ).where(Oficina.ativa.is_(True))
    atua = select(literal(1), literal(0), UsuarioOficina.oficina, null()).where(UsuarioOficina.usuario_id == usuario.id)
    consulta = select(literal(2), literal(0), UsuarioConsulta.oficina, UsuarioConsulta.janela).where(
        UsuarioConsulta.usuario_id == usuario.id
    )
    linhas = (await db.execute(union_all(ativas, atua, consulta).order_by("tipo", "ordem", "sigla"))).all()
    return Escopo.montar(
        [sigla for tipo, _, sigla, _ in linhas if tipo == 0],
        administrador=usuario.funcao in roles.ADMIN_FUNCTIONS,
        atua=[sigla for tipo, _, sigla, _ in linhas if tipo == 1],
        consultas=[(sigla, janela) for tipo, _, sigla, janela in linhas if tipo == 2],
        selecionadas=selecionadas,
    )


async def get_escopo(
    usuario: CurrentUser,
    db: DBSession,
    oficina: Annotated[
        list[Annotated[str, StringConstraints(max_length=10)]] | None,
        Query(max_length=20, description="Seletor da tela: estreita a lista às oficinas informadas; pode repetir"),
    ] = None,
) -> Escopo:
    """
    O que a pessoa vê e em qual oficina atua (ADR-007). Toda rota com registro de
    oficina depende desta função; `tests/security/test_varredura_oficinas.py`
    reprova a rota que não a usa nem está na lista de exceções.
    """
    return await carregar_escopo(db, usuario, oficina or ())


EscopoAtual = Annotated[Escopo, Depends(get_escopo)]


def get_oficina_do_pn() -> OficinaDoPnLookup:
    """Liga o contrato a quem responde por ele, para Pedidos não importar Equipamentos."""
    return oficina_do_pn


OficinaDoPn = Annotated[OficinaDoPnLookup, Depends(get_oficina_do_pn)]


def ensure_role(usuario: Usuario, *roles: str) -> Usuario:
    """
    Valida, em código de aplicação, se o usuário possui um dos papéis exigidos.
    """
    if usuario.funcao not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Acesso restrito a: {', '.join(roles)}.",
        )
    return usuario


def require_role(*roles: str):
    """
    Factory de dependency para RBAC.
    Verifica se o usuário autenticado possui uma das funções permitidas.

    Uso:
        @router.post("/admin", dependencies=[Depends(require_role("INSPETOR"))])
        async def admin_endpoint(...): ...

    Ou via Annotated:
        InspetorRequired = Annotated[Usuario, Depends(require_role("INSPETOR"))]
    """
    async def _check_role(
        usuario: CurrentUser,
    ) -> Usuario:
        return ensure_role(usuario, *roles)
    return _check_role


# Atalhos de RBAC para uso direto nos routers
AdminRequired = Annotated[Usuario, Depends(require_role(roles.ADMINISTRADOR))]
EncarregadoRequired = Annotated[Usuario, Depends(require_role(roles.ENCARREGADO))]
InspetorRequired = Annotated[Usuario, Depends(require_role(roles.INSPETOR))]

EncarregadoOuAdmin = Annotated[
    Usuario, Depends(require_role(*roles.PRIVILEGED_FUNCTIONS))
]

InspetorOuAdmin = Annotated[
    Usuario, Depends(require_role(roles.INSPETOR, roles.ADMINISTRADOR))
]

EncarregadoInspetorOuAdmin = Annotated[
    Usuario, Depends(require_role(*sorted(roles.FINALIZA_INSPECAO)))
]

ExecucaoPermitida = Annotated[
    Usuario, Depends(require_role(roles.MANTENEDOR, roles.ENCARREGADO, roles.ADMINISTRADOR))
]
