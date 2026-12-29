"""Motivo e observação, opcionais, na ciência do Encarregado.

Revision ID: c5e8a1d7f324
Revises: b2d9f4a6c731
Create Date: 2026-12-29 12:00:00
"""

import sqlalchemy as sa
from alembic import op

revision = "c5e8a1d7f324"
down_revision = "b2d9f4a6c731"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("encarregado_ciencias") as batch:
        batch.add_column(sa.Column("motivo", sa.String(30), nullable=True))
        batch.add_column(sa.Column("observacao", sa.String(500), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("encarregado_ciencias") as batch:
        batch.drop_column("observacao")
        batch.drop_column("motivo")
