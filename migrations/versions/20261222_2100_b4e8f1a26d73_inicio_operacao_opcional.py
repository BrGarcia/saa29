"""data de inicio de operacao opcional

O formulário nunca pediu a data, e por isso o cadastro pela tela falhava (LC-03).

Revision ID: b4e8f1a26d73
Revises: a7d3e9c15b42
Create Date: 2026-12-22 21:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b4e8f1a26d73"
down_revision: Union[str, None] = "a7d3e9c15b42"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("aeronaves") as batch_op:
        batch_op.alter_column("data_inicio_operacao", existing_type=sa.Date(), nullable=True)


def downgrade() -> None:
    # A coluna volta a ser obrigatória; quem está sem data recebe a do cadastro.
    op.execute(
        "UPDATE aeronaves SET data_inicio_operacao = DATE(created_at) "
        "WHERE data_inicio_operacao IS NULL"
    )
    with op.batch_alter_table("aeronaves") as batch_op:
        batch_op.alter_column("data_inicio_operacao", existing_type=sa.Date(), nullable=False)
