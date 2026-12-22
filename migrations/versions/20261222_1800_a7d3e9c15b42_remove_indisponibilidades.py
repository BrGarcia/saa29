"""remove indisponibilidades

As ausências do efetivo passam a vir só do Calendário (LC-110). A tabela nunca
teve tela; se houver registro real, a migration para em vez de apagá-lo.

Revision ID: a7d3e9c15b42
Revises: c40c48254161
Create Date: 2026-12-22 18:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a7d3e9c15b42"
down_revision: Union[str, None] = "c40c48254161"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # O seed de desenvolvimento criava um registro fictício, que pode sair.
    reais = op.get_bind().execute(sa.text(
        "SELECT COUNT(*) FROM indisponibilidades "
        "WHERE COALESCE(observacao, '') <> 'Férias programadas (Seed Automático)'"
    )).scalar_one()
    if reais:
        raise RuntimeError(
            f"A tabela indisponibilidades tem {reais} registro(s). "
            "Lance-os no Calendário e apague-os da tabela antes de continuar."
        )
    op.drop_table("indisponibilidades")


def downgrade() -> None:
    op.create_table(
        "indisponibilidades",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("tipo", sa.String(length=50), nullable=False),
        sa.Column("data_inicio", sa.Date(), nullable=False),
        sa.Column("data_fim", sa.Date(), nullable=False),
        sa.Column("observacao", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_indisponibilidades_usuario_id", "indisponibilidades", ["usuario_id"])
