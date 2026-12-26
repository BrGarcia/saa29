"""Oficina opcional nos pedidos. Os que existem ficam com a BET (ADR-007, etapa 5).

Revision ID: a7c2e5b8d914
Revises: f3a9d6b1c874
Create Date: 2026-12-25 03:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "a7c2e5b8d914"
down_revision = "f3a9d6b1c874"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("pedidos") as batch:
        batch.add_column(sa.Column("oficina", sa.String(10), nullable=True))
        batch.create_index("ix_pedidos_oficina", ["oficina"])
        batch.create_foreign_key("fk_pedidos_oficina", "oficinas", ["oficina"], ["sigla"], ondelete="RESTRICT")
    op.execute("UPDATE pedidos SET oficina = 'BET'")


def downgrade() -> None:
    with op.batch_alter_table("pedidos") as batch:
        batch.drop_constraint("fk_pedidos_oficina", type_="foreignkey")
        batch.drop_index("ix_pedidos_oficina")
        batch.drop_column("oficina")
