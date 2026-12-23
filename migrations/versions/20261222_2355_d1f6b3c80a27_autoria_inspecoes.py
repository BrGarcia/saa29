"""autoria do cancelamento e do lancamento nas inspecoes

Guarda quem cancelou a inspeção e quando, quem lançou cada tarefa (LC-64) e a
situação da aeronave antes da inspeção (LC-63). As inspeções e tarefas antigas
ficam com as colunas vazias: não há como saber esses dados.

Revision ID: d1f6b3c80a27
Revises: c9a2d7e45f18
Create Date: 2026-12-22 23:55:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d1f6b3c80a27"
down_revision: Union[str, None] = "c9a2d7e45f18"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("inspecoes") as batch_op:
        batch_op.add_column(sa.Column("cancelado_por_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("cancelado_por_trigrama", sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column("data_cancelamento", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_foreign_key(
            "fk_inspecoes_cancelado_por_id_usuarios",
            "usuarios", ["cancelado_por_id"], ["id"], ondelete="RESTRICT",
        )
    with op.batch_alter_table("inspecao_tarefas") as batch_op:
        batch_op.add_column(sa.Column("lancado_por_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            "fk_inspecao_tarefas_lancado_por_id_usuarios",
            "usuarios", ["lancado_por_id"], ["id"], ondelete="RESTRICT",
        )
    op.add_column("aeronaves", sa.Column("status_anterior_inspecao", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("aeronaves", "status_anterior_inspecao")
    with op.batch_alter_table("inspecao_tarefas") as batch_op:
        batch_op.drop_constraint("fk_inspecao_tarefas_lancado_por_id_usuarios", type_="foreignkey")
        batch_op.drop_column("lancado_por_id")
    with op.batch_alter_table("inspecoes") as batch_op:
        batch_op.drop_constraint("fk_inspecoes_cancelado_por_id_usuarios", type_="foreignkey")
        batch_op.drop_column("data_cancelamento")
        batch_op.drop_column("cancelado_por_trigrama")
        batch_op.drop_column("cancelado_por_id")
