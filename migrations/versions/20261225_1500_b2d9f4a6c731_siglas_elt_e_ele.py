"""Siglas das oficinas: BET vira ELT (Eletrônica) e BEI vira ELE (Elétrica) (ADR-007).

BET e BEI são as especialidades dos militares, e `usuarios.especialidade` não muda. A
sigla também está no código das panes: 001/BET/26 vira 001/ELT/26.

Revision ID: b2d9f4a6c731
Revises: a7c2e5b8d914
Create Date: 2026-12-25 15:00:00
"""

from alembic import op

revision = "b2d9f4a6c731"
down_revision = "a7c2e5b8d914"
branch_labels = None
depends_on = None

COLUNAS = (
    ("usuario_oficinas", "oficina"), ("usuario_consultas", "oficina"),
    ("panes", "oficina_origem"), ("panes", "oficina_resolveu"), ("pane_oficinas", "oficina"),
    ("modelos_equipamento", "oficina"), ("tarefas_catalogo", "oficina"),
    ("inspecao_tarefas", "oficina"), ("inspecao_oficinas", "oficina"), ("pedidos", "oficina"),
)


def _renomear(de: str, para: str) -> None:
    # A sigla é a chave, com RESTRICT: cria a nova, passa os registros e só então apaga a
    # antiga. O nome é único, daí o provisório.
    op.execute(
        "INSERT INTO oficinas (sigla, nome, ativa, ordem, created_at) "
        f"SELECT '{para}', '{para} provisório', ativa, ordem, created_at FROM oficinas WHERE sigla = '{de}'"
    )
    for tabela, coluna in COLUNAS:
        op.execute(f"UPDATE {tabela} SET {coluna} = '{para}' WHERE {coluna} = '{de}'")
    op.execute(f"UPDATE panes SET codigo = replace(codigo, '/{de}/', '/{para}/')")
    op.execute(f"UPDATE pane_mudancas SET de = replace(de, '{de}', '{para}'), para = replace(para, '{de}', '{para}')")
    # O nome sai da linha antiga antes de ela ser apagada.
    op.execute(f"UPDATE oficinas SET nome = nome || ' (antiga)' WHERE sigla = '{de}'")
    op.execute(
        f"UPDATE oficinas SET nome = (SELECT replace(nome, ' (antiga)', '') FROM oficinas WHERE sigla = '{de}') "
        f"WHERE sigla = '{para}'"
    )
    op.execute(f"DELETE FROM oficinas WHERE sigla = '{de}'")


def upgrade() -> None:
    _renomear("BET", "ELT")
    _renomear("BEI", "ELE")


def downgrade() -> None:
    _renomear("ELT", "BET")
    _renomear("ELE", "BEI")
