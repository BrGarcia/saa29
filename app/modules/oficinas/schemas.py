"""
app/modules/oficinas/schemas.py
"""

from pydantic import BaseModel, ConfigDict


class OficinaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sigla: str
    nome: str
    ativa: bool


class OficinaUpdate(BaseModel):
    """Ativar ou desativar. Sigla e nome entram por migration, junto com o código que os usa."""
    model_config = ConfigDict(extra="forbid")

    ativa: bool
