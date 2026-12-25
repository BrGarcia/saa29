"""
app/aeronaves/schemas.py
Schemas Pydantic v2 para aeronaves.
"""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.shared.core.enums import StatusAeronave


class AeronaveCreate(BaseModel):
    """Payload para cadastro de nova aeronave."""
    model_config = ConfigDict(str_strip_whitespace=True)

    part_number: str | None = Field(default=None, max_length=50)
    serial_number: str = Field(..., min_length=1, max_length=50)
    matricula: str = Field(..., min_length=1, max_length=20, examples=["5916"])
    modelo: str = Field(default="A-29", min_length=1, max_length=50)
    status: StatusAeronave = StatusAeronave.DISPONIVEL
    horas_voo_total: float = Field(default=0.0, ge=0)
    data_inicio_operacao: date | None = None
    horas_atualizadas_em: datetime | None = None


class AeronaveUpdate(BaseModel):
    """Payload para atualização parcial de aeronave."""
    model_config = ConfigDict(str_strip_whitespace=True)

    part_number: str | None = Field(default=None, max_length=50)
    serial_number: str | None = Field(default=None, min_length=1, max_length=50)
    matricula: str | None = Field(default=None, min_length=1, max_length=20, examples=["5916"])
    modelo: str | None = Field(default=None, min_length=1, max_length=50)
    status: StatusAeronave | None = None
    horas_voo_total: float | None = Field(default=None, ge=0)
    data_inicio_operacao: date | None = None
    horas_atualizadas_em: datetime | None = None

    # `None` só serve para "campo não enviado"; enviado explicitamente, violaria
    # o NOT NULL do banco (LC-41).
    @field_validator("serial_number", "matricula", "modelo", "status", "horas_voo_total")
    @classmethod
    def _recusar_nulo(cls, valor: object, info: ValidationInfo) -> object:
        if valor is None:
            raise ValueError("não pode ficar vazio")
        return valor


class AeronaveStatusUpdate(BaseModel):
    """Payload para mudar só a situação da aeronave."""
    status: StatusAeronave


class AeronaveOut(BaseModel):
    """Representação pública de uma aeronave."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    part_number: str | None
    serial_number: str
    matricula: str
    modelo: str
    status: StatusAeronave
    horas_voo_total: float
    data_inicio_operacao: date | None
    horas_atualizadas_em: datetime | None
    created_at: datetime


class AeronaveListItem(BaseModel):
    """Representação resumida para listagem (cards do dashboard)."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    serial_number: str
    matricula: str
    modelo: str
    status: StatusAeronave


class AeronaveFrota(AeronaveListItem):
    """Aeronave na lista da frota, com as oficinas que têm pane aberta nela."""
    oficinas_com_pane: list[str] = []
    # Há pane aberta só com oficina que a pessoa não vê. Sem dizer qual nem quantas.
    pendencia_em_outra_oficina: bool = False
