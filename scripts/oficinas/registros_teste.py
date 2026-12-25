"""
Contas e registros fictícios das duas oficinas, para o banco de teste e para os testes no
navegador. Nada aqui é gravado no banco em uso.
"""

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Usuario, UsuarioConsulta, UsuarioOficina
from app.modules.auth.security import hash_senha
from app.modules.oficinas.models import Oficina
from app.shared.core.enums import Janela

TODAS = tuple(j.value for j in Janela)

# usuário, nome, trigrama, perfil, onde atua, o que só consulta
CONTAS = (
    ("t.mant.bet", "TESTE Mantenedor BET", "TMB", "MANTENEDOR", ("BET",), ()),
    ("t.mant.bei", "TESTE Mantenedor BEI", "TMI", "MANTENEDOR", ("BEI",), ()),
    ("t.consulta", "TESTE Mantenedor BET com consulta", "TMC", "MANTENEDOR", ("BET",), tuple(("BEI", j) for j in TODAS)),
    ("t.inspetor", "TESTE Inspetor das duas", "TIN", "INSPETOR", ("BET", "BEI"), ()),
    ("t.enc", "TESTE Encarregado das duas", "TEN", "ENCARREGADO", ("BET", "BEI"), ()),
    ("t.enc.bei", "TESTE Encarregado BEI", "TEI", "ENCARREGADO", ("BEI",), ()),
    ("t.admin", "TESTE Administrador", "TAD", "ADMINISTRADOR", ("BET",), ()),
)


async def criar_contas(db: AsyncSession, senha: str) -> dict[str, Usuario]:
    contas = {}
    for username, nome, trigrama, funcao, atua, consultas in CONTAS:
        usuario = await db.scalar(select(Usuario).where(Usuario.username == username))
        if usuario is None:
            usuario = Usuario(
                username=username, nome=nome, trigrama=trigrama, posto="Sgt", funcao=funcao,
                especialidade=atua[0], senha_hash=hash_senha(senha),
                vinculos_oficina=[UsuarioOficina(oficina=o) for o in atua],
                vinculos_consulta=[UsuarioConsulta(oficina=o, janela=j) for o, j in consultas],
            )
            db.add(usuario)
        contas[username] = usuario
    await db.flush()
    return contas


async def preparar(db: AsyncSession, senha: str) -> None:
    """Ativa a Elétrica e cria as contas e os registros fictícios."""
    await db.execute(update(Oficina).where(Oficina.sigla == "BEI").values(ativa=True))
    await criar_contas(db, senha)
