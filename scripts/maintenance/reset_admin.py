"""
Redefine a senha de um administrador que perdeu o acesso.

    python scripts/maintenance/reset_admin.py [login]

Pede o login, se não for informado, e a senha nova, que não aparece na tela.
Também desfaz o bloqueio por tentativas e encerra as sessões da conta.
Para os demais usuários, um administrador usa a tela Efetivo.
"""

import asyncio
import getpass
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import app.bootstrap.main  # noqa: E402, F401  registra todos os modelos
from app.bootstrap.database import dispose_engine, get_session_factory  # noqa: E402
from app.modules.auth import roles, service  # noqa: E402
from app.modules.auth.models import Usuario  # noqa: E402

TAMANHO_MINIMO = 6


async def listar_administradores(db: AsyncSession) -> list[str]:
    resultado = await db.execute(
        select(Usuario.username)
        .where(Usuario.funcao == roles.ADMINISTRADOR, Usuario.ativo.is_(True))
        .order_by(Usuario.username)
    )
    return list(resultado.scalars().all())


async def redefinir(db: AsyncSession, login: str, senha: str) -> None:
    """Redefine a senha da conta indicada, e só dela. Quem chama faz o commit."""
    if len(senha) < TAMANHO_MINIMO:
        raise ValueError(f"A senha precisa de pelo menos {TAMANHO_MINIMO} caracteres.")
    usuario = await service.buscar_por_username(db, login.strip())
    if usuario is None or not usuario.ativo or usuario.funcao != roles.ADMINISTRADOR:
        raise ValueError(f"'{login}' não é um administrador ativo.")
    await service.definir_senha(db, usuario, senha)


async def main() -> int:
    async with get_session_factory()() as db:
        administradores = await listar_administradores(db)
        if not administradores:
            print("Nenhum administrador ativo no banco.")
            return 1
        print("Administradores ativos:", ", ".join(administradores))
        login = sys.argv[1] if len(sys.argv) > 1 else await asyncio.to_thread(input, "Login da conta: ")
        senha = await asyncio.to_thread(getpass.getpass, "Senha nova: ")
        if senha != await asyncio.to_thread(getpass.getpass, "Repita a senha: "):
            print("As senhas não conferem. Nada foi alterado.")
            return 1
        try:
            await redefinir(db, login, senha)
        except ValueError as erro:
            print(erro, "Nada foi alterado.")
            return 1
        await db.commit()
    await dispose_engine()
    print("Senha redefinida. As sessões abertas dessa conta foram encerradas.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
