"""panes por oficina: código gravado, origem, oficinas com a pane e mudanças

Etapa 2 das duas oficinas (ADR-007). As panes que já existem ficam com a BET e mantêm o
número que a tela mostrava: 001/26 vira 001/BET/26. A conta é a mesma de antes: por ano
de abertura no fuso da unidade, na ordem de abertura, com as excluídas.

Revision ID: d4e8b2f7a603
Revises: c1a7e5d3b901
Create Date: 2026-12-24 21:30:00.000000
"""
from collections import Counter
from datetime import datetime, timezone
from typing import Sequence, Union
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from alembic import op

from app.bootstrap.config import get_settings

revision: str = "d4e8b2f7a603"
down_revision: Union[str, None] = "c1a7e5d3b901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _gravar_codigos(banco) -> None:
    fuso = ZoneInfo(get_settings().app_timezone)
    por_ano: Counter[int] = Counter()
    for id_, abertura in banco.execute(sa.text("SELECT id, data_abertura FROM panes ORDER BY data_abertura, id")).fetchall():
        instante = datetime.fromisoformat(abertura)
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=timezone.utc)
        ano = instante.astimezone(fuso).year
        por_ano[ano] += 1
        banco.execute(
            sa.text("UPDATE panes SET codigo = :codigo WHERE id = :id"),
            {"codigo": f"{por_ano[ano]:03d}/BET/{ano % 100:02d}", "id": id_},
        )


def upgrade() -> None:
    with op.batch_alter_table("panes") as batch_op:
        batch_op.add_column(sa.Column("codigo", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("oficina_origem", sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column("oficina_resolveu", sa.String(length=10), nullable=True))

    op.execute("UPDATE panes SET oficina_origem = 'BET'")
    op.execute("UPDATE panes SET oficina_resolveu = 'BET' WHERE status = 'RESOLVIDA'")
    _gravar_codigos(op.get_bind())

    with op.batch_alter_table("panes") as batch_op:
        batch_op.alter_column("codigo", existing_type=sa.String(length=20), nullable=False)
        batch_op.alter_column("oficina_origem", existing_type=sa.String(length=10), nullable=False)
        batch_op.create_unique_constraint("uq_panes_codigo", ["codigo"])
        batch_op.create_index("ix_panes_oficina_origem", ["oficina_origem"])
        batch_op.create_foreign_key(
            "fk_panes_oficina_origem", "oficinas", ["oficina_origem"], ["sigla"], ondelete="RESTRICT"
        )
        batch_op.create_foreign_key(
            "fk_panes_oficina_resolveu", "oficinas", ["oficina_resolveu"], ["sigla"], ondelete="RESTRICT"
        )

    op.create_table(
        "pane_oficinas",
        sa.Column("pane_id", sa.Uuid(), nullable=False),
        sa.Column("oficina", sa.String(length=10), nullable=False),
        sa.ForeignKeyConstraint(["oficina"], ["oficinas.sigla"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["pane_id"], ["panes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("pane_id", "oficina"),
    )
    op.create_index("ix_pane_oficinas_oficina", "pane_oficinas", ["oficina"])
    op.execute("INSERT INTO pane_oficinas (pane_id, oficina) SELECT id, 'BET' FROM panes")

    op.create_table(
        "pane_mudancas",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("pane_id", sa.Uuid(), nullable=False),
        sa.Column("de", sa.String(length=60), nullable=False),
        sa.Column("para", sa.String(length=60), nullable=False),
        sa.Column("motivo", sa.Text(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["pane_id"], ["panes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pane_mudancas_pane_id", "pane_mudancas", ["pane_id"])


def downgrade() -> None:
    op.drop_table("pane_mudancas")
    op.drop_table("pane_oficinas")
    with op.batch_alter_table("panes") as batch_op:
        batch_op.drop_constraint("fk_panes_oficina_resolveu", type_="foreignkey")
        batch_op.drop_constraint("fk_panes_oficina_origem", type_="foreignkey")
        batch_op.drop_index("ix_panes_oficina_origem")
        batch_op.drop_constraint("uq_panes_codigo", type_="unique")
        batch_op.drop_column("oficina_resolveu")
        batch_op.drop_column("oficina_origem")
        batch_op.drop_column("codigo")
