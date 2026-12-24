"""autoria da exclusao e da restauracao nos pedidos

Guarda quem excluiu e quem restaurou o pedido, e quando (LC-75). Os pedidos
excluídos antes ficam com as colunas vazias: não há como saber esses dados.

Revision ID: e5a7c2f91b46
Revises: d1f6b3c80a27
Create Date: 2026-12-23 09:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e5a7c2f91b46"
down_revision: Union[str, None] = "d1f6b3c80a27"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("pedidos") as batch_op:
        batch_op.add_column(sa.Column("excluido_por_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("data_exclusao", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("restaurado_por_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("data_restauracao", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_foreign_key(
            "fk_pedidos_excluido_por_id_usuarios",
            "usuarios", ["excluido_por_id"], ["id"], ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_pedidos_restaurado_por_id_usuarios",
            "usuarios", ["restaurado_por_id"], ["id"], ondelete="RESTRICT",
        )


def downgrade() -> None:
    with op.batch_alter_table("pedidos") as batch_op:
        batch_op.drop_constraint("fk_pedidos_restaurado_por_id_usuarios", type_="foreignkey")
        batch_op.drop_constraint("fk_pedidos_excluido_por_id_usuarios", type_="foreignkey")
        batch_op.drop_column("data_restauracao")
        batch_op.drop_column("restaurado_por_id")
        batch_op.drop_column("data_exclusao")
        batch_op.drop_column("excluido_por_id")
