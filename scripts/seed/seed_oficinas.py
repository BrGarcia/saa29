"""
scripts/seed/seed_oficinas.py
Garante o cadastro de oficinas (ADR-007). Só cria o que falta: a que já existe não é
ativada nem desativada aqui.
"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.oficinas.models import Oficina

OFICINAS = (
    {"sigla": "BET", "nome": "Eletrônica", "ativa": True, "ordem": 1},
    {"sigla": "BEI", "nome": "Elétrica", "ativa": False, "ordem": 2},
)


async def run(session: AsyncSession) -> None:
    print("🚀 [Oficinas] Garantindo o cadastro de oficinas...")
    for dados in OFICINAS:
        if await session.get(Oficina, dados["sigla"]) is None:
            session.add(Oficina(**dados))
    await session.flush()
    print("✅ Seed de Oficinas concluído.")
