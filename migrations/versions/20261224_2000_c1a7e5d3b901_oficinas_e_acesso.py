"""oficinas, acesso por oficina na conta e capítulos ATA do AMM

Etapa 1 das duas oficinas (ADR-007). A Eletrônica (BET) entra ativa e a Elétrica
(BEI), inativa. Os Encarregados passam a atuar nas duas, e as demais contas, na BET.

A lista de ATA vai de 8 para os 42 capítulos do AMM Parte 1 (1651). O nome antigo só
é trocado onde ainda for o original.

Revision ID: c1a7e5d3b901
Revises: b8e4d2c6a913
Create Date: 2026-12-24 20:00:00.000000
"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c1a7e5d3b901"
down_revision: Union[str, None] = "b8e4d2c6a913"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CAPITULOS = (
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
)

NOMES_ANTIGOS = {
    "22": "VOO AUTOMÁTICO",
    "23": "COMUNICAÇÃO",
    "27": "COMANDOS DE VOO",
    "31": "INDICAÇÃO E REGISTRO",
    "34": "RÁDIO-NAVEGAÇÃO",
    "42": "AVIÔNICA INTEGRADA",
    "94": "HOTAS",
    "97": "SISTEMA DE GRAVAÇÃO",
}


def upgrade() -> None:
    op.create_table(
        "oficinas",
        sa.Column("sigla", sa.String(length=10), nullable=False),
        sa.Column("nome", sa.String(length=60), nullable=False),
        sa.Column("ativa", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("sigla"),
        sa.UniqueConstraint("nome"),
    )
    op.execute("""
        INSERT INTO oficinas (sigla, nome, ativa, ordem, created_at) VALUES
        ('BET', 'Eletrônica', 1, 1, CURRENT_TIMESTAMP),
        ('BEI', 'Elétrica', 0, 2, CURRENT_TIMESTAMP)
    """)

    op.create_table(
        "usuario_oficinas",
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("oficina", sa.String(length=10), nullable=False),
        sa.ForeignKeyConstraint(["oficina"], ["oficinas.sigla"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("usuario_id", "oficina"),
    )
    op.create_index("ix_usuario_oficinas_oficina", "usuario_oficinas", ["oficina"])
    op.create_table(
        "usuario_consultas",
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("oficina", sa.String(length=10), nullable=False),
        sa.Column("janela", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(["oficina"], ["oficinas.sigla"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("usuario_id", "oficina", "janela"),
    )
    op.execute("INSERT INTO usuario_oficinas (usuario_id, oficina) SELECT id, 'BET' FROM usuarios")
    op.execute(
        "INSERT INTO usuario_oficinas (usuario_id, oficina) SELECT id, 'BEI' FROM usuarios WHERE funcao = 'ENCARREGADO'"
    )

    banco = op.get_bind()
    atuais = dict(banco.execute(sa.text("SELECT codigo, descricao FROM sistemas_ata")).fetchall())
    for codigo, descricao in CAPITULOS:
        if codigo not in atuais:
            banco.execute(
                sa.text("INSERT INTO sistemas_ata (id, codigo, descricao, ativo) VALUES (:id, :codigo, :descricao, 1)"),
                {"id": uuid.uuid4().hex, "codigo": codigo, "descricao": descricao},
            )
        elif atuais[codigo] == NOMES_ANTIGOS.get(codigo):
            banco.execute(
                sa.text("UPDATE sistemas_ata SET descricao = :descricao WHERE codigo = :codigo"),
                {"codigo": codigo, "descricao": descricao},
            )


def downgrade() -> None:
    banco = op.get_bind()
    for codigo, descricao in CAPITULOS:
        if codigo in NOMES_ANTIGOS:
            banco.execute(
                sa.text("UPDATE sistemas_ata SET descricao = :antigo WHERE codigo = :codigo AND descricao = :descricao"),
                {"codigo": codigo, "descricao": descricao, "antigo": NOMES_ANTIGOS[codigo]},
            )
        else:
            # O capítulo já usado em uma pane ou publicação avulsa fica.
            banco.execute(
                sa.text("DELETE FROM sistemas_ata WHERE codigo = :codigo AND descricao = :descricao "
                        "AND id NOT IN (SELECT sistema_ata_id FROM panes WHERE sistema_ata_id IS NOT NULL) "
                        "AND id NOT IN (SELECT sistema_ata_id FROM publicacoes_avulsas WHERE sistema_ata_id IS NOT NULL)"),
                {"codigo": codigo, "descricao": descricao},
            )
    op.drop_table("usuario_consultas")
    op.drop_index("ix_usuario_oficinas_oficina", table_name="usuario_oficinas")
    op.drop_table("usuario_oficinas")
    op.drop_table("oficinas")
