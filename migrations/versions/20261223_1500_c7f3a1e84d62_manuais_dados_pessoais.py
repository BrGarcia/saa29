"""favoritos, leituras e anotações dos manuais, por militar

Só cria tabelas novas; nenhum dado existente muda.

Revision ID: c7f3a1e84d62
Revises: a6c1e9d27b84
Create Date: 2026-12-23 15:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c7f3a1e84d62"
down_revision: Union[str, None] = "a6c1e9d27b84"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _comuns() -> list:
    """Colunas presentes nas três tabelas."""
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "usuario_id",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("caminho", sa.String(500), nullable=False),
        sa.Column("titulo", sa.String(500), nullable=False),
        sa.Column("manual", sa.String(100), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "manuais_favoritos",
        *_comuns(),
        sa.Column("tipo", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("usuario_id", "tipo", "caminho", name="uq_manuais_favoritos_item"),
    )
    op.create_table(
        "manuais_leituras",
        *_comuns(),
        sa.Column("posicao", sa.String(100), nullable=False),
        sa.Column("aberto_em", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("usuario_id", "caminho", name="uq_manuais_leituras_documento"),
    )
    op.create_index("ix_manuais_leituras_recentes", "manuais_leituras", ["usuario_id", "aberto_em"])
    op.create_table(
        "manuais_anotacoes",
        *_comuns(),
        sa.Column("uid", sa.String(32), nullable=False),
        sa.Column("pagina", sa.Integer(), nullable=False),
        sa.Column("dados", sa.Text(), nullable=False),
        sa.Column("fingerprint", sa.String(100), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("usuario_id", "uid", name="uq_manuais_anotacoes_uid"),
    )
    op.create_index("ix_manuais_anotacoes_documento", "manuais_anotacoes", ["usuario_id", "caminho"])


def downgrade() -> None:
    op.drop_table("manuais_anotacoes")
    op.drop_table("manuais_leituras")
    op.drop_table("manuais_favoritos")
