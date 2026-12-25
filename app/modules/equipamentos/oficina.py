"""
app/modules/equipamentos/oficina.py
A oficina vem do P/N (ADR-007): posições, itens, instalações e vencimentos herdam a dele.
Este é o filtro único do Inventário e dos Vencimentos.
"""

from collections.abc import Iterable

from sqlalchemy import Select, select

from app.modules.equipamentos.models import ModeloEquipamento


def modelos_de(oficinas: Iterable[str]) -> Select:
    """Subconsulta com os P/N das oficinas, para usar em `modelo_id.in_(...)`."""
    return select(ModeloEquipamento.id).where(ModeloEquipamento.oficina.in_(tuple(oficinas)))
