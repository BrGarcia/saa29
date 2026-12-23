"""remove o icone dos tipos de evento

O campo guardava um texto que repetia o nome no Calendário ("FERIAS Férias").
O texto não é recuperado na volta: a coluna retorna vazia.

Revision ID: a6c1e9d27b84
Revises: f2b8d4a63c57
Create Date: 2026-12-23 11:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a6c1e9d27b84"
down_revision: Union[str, None] = "f2b8d4a63c57"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("event_types", "icon")


def downgrade() -> None:
    op.add_column("event_types", sa.Column("icon", sa.String(length=20), nullable=False, server_default=""))
