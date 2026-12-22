"""
app/auth/schemas.py
Schemas Pydantic v2 para autenticação e gestão de usuários.
"""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.shared.core.enums import TipoPapel


# Exatamente 3 letras, gravadas em maiúsculas (LC-31).
Trigrama = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{3}$")
]


# ============================================================
# Schemas de Entrada (Requests)
# ============================================================

class UsuarioCreate(BaseModel):
    """Payload para criação de novo usuário (efetivo)."""
    nome: str = Field(..., min_length=3, max_length=150)
    posto: str = Field(..., max_length=30)
    especialidade: str | None = Field(default=None, max_length=50)
    funcao: TipoPapel = Field(..., description="ADMINISTRADOR | ENCARREGADO | MANTENEDOR")
    ramal: str | None = Field(default=None, max_length=20)
    trigrama: Trigrama | None = None
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)


class UsuarioUpdate(BaseModel):
    """Payload para atualização parcial de usuário."""
    nome: str | None = Field(default=None, max_length=150)
    posto: str | None = Field(default=None, max_length=30)
    especialidade: str | None = Field(default=None, max_length=50)
    funcao: TipoPapel | None = None
    ramal: str | None = Field(default=None, max_length=20)
    trigrama: Trigrama | None = None


class SenhaUpdate(BaseModel):
    """Payload para troca de senha do usuário autenticado."""
    senha_atual: str
    nova_senha: str = Field(..., min_length=6)


class AdminSenhaUpdate(BaseModel):
    """Payload para troca de senha de outro usuário por um Administrador."""
    nova_senha: str = Field(..., min_length=6)


# ============================================================
# Schemas de Saída (Responses)
# ============================================================

class UsuarioOut(BaseModel):
    """Representação pública de um usuário (sem senha)."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str
    posto: str
    especialidade: str | None
    funcao: str
    ramal: str | None
    trigrama: str | None
    username: str
    ativo: bool
    created_at: datetime


class Token(BaseModel):
    """Resposta do endpoint de login."""
    access_token: str
    refresh_token: str | None = None  # Novo: refresh token retornado no login
    # noqa S105: "bearer" e o tipo de token definido pelo OAuth2, nao um segredo.
    token_type: str = "bearer"  # noqa: S105
    usuario: UsuarioOut
