"""autoria da remocao de equipamento

A remoção trocava `usuario_id` por quem removeu e perdia quem instalou (LC-43).
As remoções antigas ficam com a coluna vazia: não há como saber, por elas, qual
dos dois está em `usuario_id`.

Revision ID: c9a2d7e45f18
Revises: b4e8f1a26d73
Create Date: 2026-12-22 22:30:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c9a2d7e45f18"
down_revision: Union[str, None] = "b4e8f1a26d73"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("instalacoes") as batch_op:
        batch_op.add_column(sa.Column("removido_por_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            "fk_instalacoes_removido_por_id_usuarios", "usuarios", ["removido_por_id"], ["id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("instalacoes") as batch_op:
        batch_op.drop_constraint("fk_instalacoes_removido_por_id_usuarios", type_="foreignkey")
        batch_op.drop_column("removido_por_id")
