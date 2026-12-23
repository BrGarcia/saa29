"""
Schemas Pydantic do módulo de calendário.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.shared.core.tempo import DataHoraEntrada, DataHoraLocal

VisibilityType = Literal["public", "private"]


def _exigir_valor(valor):
    """Campo obrigatório na edição: pode faltar, mas não vir vazio."""
    if valor is None:
        raise ValueError("não pode ficar em branco")
    return valor


def _exigir_texto(valor: str | None) -> str:
    texto = _exigir_valor(valor).strip()
    return _exigir_valor(texto or None)


class EventTypeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    visibility_type: VisibilityType = "public"
    color: str = Field(min_length=1, max_length=20)
    private_color: str | None = Field(default=None, max_length=20)
    icon: str = Field(min_length=1, max_length=20)
    active: bool = True

    _name = field_validator("name")(_exigir_texto)


class EventTypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    visibility_type: VisibilityType | None = None
    color: str | None = Field(default=None, min_length=1, max_length=20)
    private_color: str | None = Field(default=None, max_length=20)
    icon: str | None = Field(default=None, min_length=1, max_length=20)
    active: bool | None = None

    _name = field_validator("name")(_exigir_texto)
    _obrigatorios = field_validator("visibility_type", "color", "icon", "active")(_exigir_valor)


class EventTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    visibility_type: VisibilityType
    color: str
    private_color: str | None
    icon: str
    active: bool
    created_at: DataHoraLocal
    updated_at: DataHoraLocal | None


class CalendarEventCreate(BaseModel):
    owner_user_id: uuid.UUID
    event_type_id: uuid.UUID
    start_date: DataHoraEntrada
    end_date: DataHoraEntrada
    notes: str | None = Field(default=None, max_length=2000, description="Observações do evento")

    @model_validator(mode="after")
    def validate_period(self) -> "CalendarEventCreate":
        if self.end_date < self.start_date:
            raise ValueError("A data de término não pode ser anterior à data de início.")
        return self


class CalendarEventUpdate(BaseModel):
    owner_user_id: uuid.UUID | None = None
    event_type_id: uuid.UUID | None = None
    start_date: DataHoraEntrada | None = None
    end_date: DataHoraEntrada | None = None
    notes: str | None = Field(default=None, max_length=2000, description="Observações do evento")

    _obrigatorios = field_validator("owner_user_id", "event_type_id", "start_date", "end_date")(_exigir_valor)

    @model_validator(mode="after")
    def validate_period(self) -> "CalendarEventUpdate":
        if self.start_date is not None and self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("A data de término não pode ser anterior à data de início.")
        return self


class CalendarEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_user_id: uuid.UUID
    created_by_user_id: uuid.UUID
    event_type_id: uuid.UUID
    start_date: DataHoraLocal
    end_date: DataHoraLocal
    notes: str | None
    created_at: DataHoraLocal
    updated_at: DataHoraLocal | None


class IndisponibilidadeOut(BaseModel):
    """Militar fora da manutenção hoje, segundo o Calendário."""
    usuario_id: uuid.UUID
    motivo: str
    ate: date


class CalendarEventPayload(BaseModel):
    id: uuid.UUID
    title: str
    start: DataHoraLocal
    end: DataHoraLocal
    backgroundColor: str
    icon: str
    owner_trigram: str | None
    notes: str | None = None
    source: str = "calendario"
    event_type_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    can_edit: bool = False
    can_delete: bool = False
