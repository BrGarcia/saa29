"""acentos nos tipos de evento do calendario

O seed gravava "Ferias" e "Servico" (LC-71). Só o nome muda, e só quando ainda
é o do seed e o nome correto não existe.

Revision ID: f2b8d4a63c57
Revises: e5a7c2f91b46
Create Date: 2026-12-23 10:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f2b8d4a63c57"
down_revision: Union[str, None] = "e5a7c2f91b46"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NOMES = (("Ferias", "Férias"), ("Servico", "Serviço"))


def _renomear(pares) -> None:
    conexao = op.get_bind()
    for antigo, novo in pares:
        conexao.execute(
            sa.text(
                "UPDATE event_types SET name = :novo WHERE name = :antigo "
                "AND NOT EXISTS (SELECT 1 FROM event_types WHERE name = :novo)"
            ),
            {"antigo": antigo, "novo": novo},
        )


def upgrade() -> None:
    _renomear(NOMES)


def downgrade() -> None:
    _renomear((novo, antigo) for antigo, novo in NOMES)
