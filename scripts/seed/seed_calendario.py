"""
Seed idempotente dos tipos base do calendário. Tipo que já existe fica como está,
para não desfazer o que foi mudado em Configurações.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.calendario.models import EventType
from app.shared.core.db_utils import sem_acento


BASE_EVENT_TYPES = [
    {
        "name": "Férias",
        "visibility_type": "public",
        "color": "#16a34a",
        "icon": "PALM",
    },
    {
        "name": "Consulta",
        "visibility_type": "private",
        "color": "#dc2626",
        "icon": "MED",
    },
    {
        "name": "Serviço",
        "visibility_type": "public",
        "color": "#2563eb",
        "icon": "SHIELD",
    },
]


async def run(session: AsyncSession) -> None:
    existentes = {sem_acento(nome) for nome in (await session.execute(select(EventType.name))).scalars()}
    for item in BASE_EVENT_TYPES:
        if sem_acento(item["name"]) not in existentes:
            session.add(EventType(**item, active=True))
    await session.flush()
