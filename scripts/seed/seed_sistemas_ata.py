"""
scripts/seed/seed_sistemas_ata.py
Garante o catálogo de Sistemas ATA no banco.
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.panes.models import SistemaAta

# Os 42 capítulos do AMM Parte 1 (1651), na numeração dele.
SISTEMAS_ATA = [
    ("21", "AR-CONDICIONADO"),
    ("22", "VOO AUTOMÁTICO"),
    ("23", "COMUNICAÇÃO"),
    ("24", "SISTEMA ELÉTRICO"),
    ("25", "EQUIPAMENTOS E MOBILIÁRIO DE BORDO"),
    ("26", "PROTEÇÃO CONTRA FOGO"),
    ("27", "COMANDOS DE VOO"),
    ("28", "SISTEMA DE COMBUSTÍVEL"),
    ("29", "SISTEMA HIDRÁULICO"),
    ("30", "PROTEÇÃO CONTRA GELO E CHUVA"),
    ("31", "SISTEMAS DE INDICAÇÃO E REGISTRO"),
    ("32", "SISTEMA DE TREM DE POUSO"),
    ("33", "SISTEMA DE ILUMINAÇÃO"),
    ("34", "NAVEGAÇÃO"),
    ("35", "SISTEMA DE OXIGÊNIO"),
    ("36", "SISTEMA PNEUMÁTICO"),
    ("42", "SISTEMA AVIÔNICO INTEGRADO"),
    ("50", "COMPARTIMENTOS DE ACESSÓRIOS E DE CARGA"),
    ("51", "ESTRUTURAS - PRÁTICAS PADRÕES"),
    ("52", "PORTAS"),
    ("53", "FUSELAGEM"),
    ("54", "NACELE"),
    ("55", "ESTABILIZADORES"),
    ("56", "PARA-BRISA E CAPOTA"),
    ("57", "SEMIASAS"),
    ("61", "SISTEMA DE HÉLICE"),
    ("71", "GRUPO TURBOPROPULSOR"),
    ("72", "MOTOR"),
    ("73", "SISTEMA DE CONTROLE E COMBUSTÍVEL DO MOTOR"),
    ("74", "SISTEMA DE IGNIÇÃO DO MOTOR"),
    ("75", "AR DO MOTOR"),
    ("76", "CONTROLE DO MOTOR"),
    ("77", "INDICAÇÕES DO MOTOR"),
    ("78", "ESCAPAMENTO"),
    ("79", "SISTEMA DE ÓLEO DO MOTOR"),
    ("80", "SISTEMA DE PARTIDA"),
    ("85", "SISTEMA DE GERAÇÃO DE FUMAÇA"),
    ("92", "MULTIPLEXAÇÃO ELÉTRICA"),
    ("93", "VIGILÂNCIA"),
    ("94", "ARMAMENTO"),
    ("95", "ABANDONO DA AERONAVE E SEGURANÇA DA TRIPULAÇÃO"),
    ("97", "GRAVAÇÃO DE IMAGENS"),
]

async def run(session: AsyncSession) -> None:
    print("🚀 [Sistemas ATA] Garantindo catálogo de Sistemas ATA...")
    count = 0
    for codigo, descricao in SISTEMAS_ATA:
        result = await session.execute(select(SistemaAta).where(SistemaAta.codigo == codigo))
        db_ata = result.scalar_one_or_none()
        if not db_ata:
            session.add(SistemaAta(codigo=codigo, descricao=descricao))
            count += 1

    if count > 0:
        await session.flush()
        print(f"   + {count} capítulos adicionados.")
    print("✅ Seed de Sistemas ATA concluído.")
