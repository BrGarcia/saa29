"""oficina nos cartões de inspeção e as oficinas que participam de cada uma

Etapa 4 das duas oficinas (ADR-007). As inspeções e os cartões que já existem ficam com a
BET. Nas concluídas, a BET entra como já finalizada, por quem concluiu e na mesma hora.

Revision ID: f3a9d6b1c874
Revises: e7f1c4a9b206
Create Date: 2026-12-25 01:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f3a9d6b1c874"
down_revision: Union[str, None] = "e7f1c4a9b206"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABELAS = ("tarefas_catalogo", "inspecao_tarefas")


def upgrade() -> None:
    for tabela in TABELAS:
        with op.batch_alter_table(tabela) as batch_op:
            batch_op.add_column(sa.Column("oficina", sa.String(length=10), nullable=True))
        op.execute(f"UPDATE {tabela} SET oficina = 'BET'")
        with op.batch_alter_table(tabela) as batch_op:
            batch_op.alter_column("oficina", existing_type=sa.String(length=10), nullable=False)
            batch_op.create_index(f"ix_{tabela}_oficina", ["oficina"])
            batch_op.create_foreign_key(f"fk_{tabela}_oficina", "oficinas", ["oficina"], ["sigla"], ondelete="RESTRICT")

    op.create_table(
        "inspecao_oficinas",
        sa.Column("inspecao_id", sa.Uuid(), nullable=False),
        sa.Column("oficina", sa.String(length=10), nullable=False),
        sa.Column("finalizada_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finalizada_por_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["finalizada_por_id"], ["usuarios.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["inspecao_id"], ["inspecoes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["oficina"], ["oficinas.sigla"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("inspecao_id", "oficina"),
    )
    op.create_index("ix_inspecao_oficinas_oficina", "inspecao_oficinas", ["oficina"])
    op.execute(
        "INSERT INTO inspecao_oficinas (inspecao_id, oficina, finalizada_em, finalizada_por_id) "
        "SELECT id, 'BET', "
        "CASE WHEN status = 'CONCLUIDA' THEN COALESCE(data_conclusao, updated_at, data_abertura) END, "
        "CASE WHEN status = 'CONCLUIDA' THEN concluido_por_id END FROM inspecoes"
    )


def downgrade() -> None:
    op.drop_table("inspecao_oficinas")
    for tabela in reversed(TABELAS):
        with op.batch_alter_table(tabela) as batch_op:
            batch_op.drop_constraint(f"fk_{tabela}_oficina", type_="foreignkey")
            batch_op.drop_index(f"ix_{tabela}_oficina")
            batch_op.drop_column("oficina")
