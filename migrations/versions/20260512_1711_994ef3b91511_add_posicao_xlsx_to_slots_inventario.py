"""
migrations/script.py.mako
Template para geração de scripts de migração pelo Alembic.
"""

"""add_posicao_xlsx_to_slots_inventario

Revision ID: 994ef3b91511
Revises: d1e2f3a4b5c6
Create Date: 2026-05-12 17:11:50.098246

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '994ef3b91511'
down_revision: Union[str, None] = 'd1e2f3a4b5c6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # O autogenerate incluiu aqui a remoção de `event_types` e `calendar_events`, porque
    # o env.py ainda não importava o Calendário. Num banco novo elas sumiam, e a cadeia
    # parava em f2b8d4a63c57 (LC-115). Retirado em 23/12/2026; bancos já migrados não mudam.
    with op.batch_alter_table('slots_inventario', schema=None) as batch_op:
        batch_op.add_column(sa.Column('posicao_xlsx', sa.String(length=20), nullable=True))
        batch_op.create_index(batch_op.f('ix_slots_inventario_posicao_xlsx'), ['posicao_xlsx'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('slots_inventario', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_slots_inventario_posicao_xlsx'))
        batch_op.drop_column('posicao_xlsx')
