"""
scripts/seed/seed_panes.py
Gera panes aleatórias para as aeronaves para popular o dashboard.
"""
import os
import random
from datetime import timedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.oficinas.models import Oficina
from app.modules.panes import service
from app.modules.panes.models import Pane, SistemaAta
from app.modules.panes.schemas import PaneCreate
from app.shared.core.escopo import Escopo

DESCRICOES = [
    "Falha na comunicação UHF", "Divergência no GPS", "Vazamento hidráulico trem de pouso",
    "HUD piscando intermitente", "Luz de gerador acesa", "Falha no disparo do casulo"
]

async def run(session: AsyncSession):
    if os.getenv("APP_ENV", "development").lower() == "production":
        print("⏭️ [Panes] Pulando: Dados de teste não são carregados em produção.")
        return

    if await session.scalar(select(Pane.id).limit(1)):
        print("⏭️ [Panes] Já existem panes no banco. Nada a fazer.")
        return

    print("🚀 [Panes] Gerando panes aleatórias...")
    
    # Buscar Aeronaves e Usuários
    res_acfts = await session.execute(select(Aeronave))
    acfts = res_acfts.scalars().all()
    
    res_users = await session.execute(select(Usuario))
    users = res_users.scalars().all()

    res_atas = await session.execute(select(SistemaAta))
    atas = res_atas.scalars().all()
    
    if not acfts or not users:
        print("   ! Aeronaves ou usuários não encontrados. Pulando panes.")
        return

    admin = users[0]
    ativas = (await session.scalars(select(Oficina.sigla).where(Oficina.ativa.is_(True)).order_by(Oficina.ordem))).all()
    escopo = Escopo.montar(ativas, administrador=True)

    for _ in range(10):  # Criar 10 panes aleatórias
        ata = random.choice(atas) if atas else None
        pane = await service.criar_pane(session, PaneCreate(
            aeronave_id=random.choice(acfts).id,
            sistema_ata_id=ata.id if ata else None,
            descricao=random.choice(DESCRICOES),
            oficina=random.choice(ativas),
        ), admin.id, escopo)
        pane.data_abertura -= timedelta(hours=random.randint(1, 100))

    await session.flush()
