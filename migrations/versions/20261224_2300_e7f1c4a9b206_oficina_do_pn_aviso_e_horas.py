"""oficina no P/N, antecedência do aviso por tipo de controle e horas de voo

Etapa 3 das duas oficinas (ADR-007). Os P/N que já existem ficam com a BET, e posições,
itens, instalações e vencimentos herdam a oficina deles. Os tipos de controle ficam com
os 30 dias de aviso que valiam para todos. As horas de voo ganham histórico.

Revision ID: e7f1c4a9b206
Revises: d4e8b2f7a603
Create Date: 2026-12-24 23:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e7f1c4a9b206"
down_revision: Union[str, None] = "d4e8b2f7a603"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("modelos_equipamento") as batch_op:
        batch_op.add_column(sa.Column("oficina", sa.String(length=10), nullable=True))
    op.execute("UPDATE modelos_equipamento SET oficina = 'BET'")
    with op.batch_alter_table("modelos_equipamento") as batch_op:
        batch_op.alter_column("oficina", existing_type=sa.String(length=10), nullable=False)
        batch_op.create_index("ix_modelos_equipamento_oficina", ["oficina"])
        batch_op.create_foreign_key(
            "fk_modelos_equipamento_oficina", "oficinas", ["oficina"], ["sigla"], ondelete="RESTRICT"
        )

    with op.batch_alter_table("tipos_controle") as batch_op:
        batch_op.add_column(sa.Column("dias_aviso", sa.Integer(), server_default="30", nullable=False))

    op.create_table(
        "aeronave_horas",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("aeronave_id", sa.Uuid(), nullable=False),
        sa.Column("horas", sa.Float(), nullable=False),
        sa.Column("data", sa.Date(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["aeronave_id"], ["aeronaves.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_aeronave_horas_aeronave_id", "aeronave_horas", ["aeronave_id"])


def downgrade() -> None:
    op.drop_table("aeronave_horas")
    with op.batch_alter_table("tipos_controle") as batch_op:
        batch_op.drop_column("dias_aviso")
    with op.batch_alter_table("modelos_equipamento") as batch_op:
        batch_op.drop_constraint("fk_modelos_equipamento_oficina", type_="foreignkey")
        batch_op.drop_index("ix_modelos_equipamento_oficina")
        batch_op.drop_column("oficina")
