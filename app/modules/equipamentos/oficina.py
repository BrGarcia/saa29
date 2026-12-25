"""
app/modules/equipamentos/oficina.py
A oficina vem do P/N (ADR-007): posições, itens, instalações e vencimentos herdam a dele.
Este é o filtro único do Inventário e dos Vencimentos.
"""

from collections.abc import Iterable

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.equipamentos.models import ModeloEquipamento
from app.modules.equipamentos.part_number import pn_equivalente


def modelos_de(oficinas: Iterable[str]) -> Select:
    """Subconsulta com os P/N das oficinas, para usar em `modelo_id.in_(...)`."""
    return select(ModeloEquipamento.id).where(ModeloEquipamento.oficina.in_(tuple(oficinas)))


async def oficina_do_pn(db: AsyncSession, part_number: str) -> str | None:
    """
    Oficina que controla o P/N. Outra versão do mesmo equipamento, que só muda depois do
    último hífen, também serve. None se ele não está no cadastro.
    """
    modelos = (await db.execute(select(ModeloEquipamento.part_number, ModeloEquipamento.oficina))).all()
    procurado = part_number.strip().upper()
    iguais = {oficina for pn, oficina in modelos if pn.strip().upper() == procurado}
    achadas = iguais or {oficina for pn, oficina in modelos if pn_equivalente(pn, part_number)}
    return achadas.pop() if len(achadas) == 1 else None
