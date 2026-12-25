"""
app/aeronaves/schemas.py
Schemas Pydantic v2 para aeronaves.
"""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.shared.core.enums import StatusAeronave
from app.shared.core.tempo import DataHoraLocal, hoje_local


class AeronaveCreate(BaseModel):
    """Payload para cadastro de nova aeronave."""
    model_config = ConfigDict(str_strip_whitespace=True)

    part_number: str | None = Field(default=None, max_length=50)
    serial_number: str = Field(..., min_length=1, max_length=50)
    matricula: str = Field(..., min_length=1, max_length=20, examples=["5916"])
    modelo: str = Field(default="A-29", min_length=1, max_length=50)
    status: StatusAeronave = StatusAeronave.DISPONIVEL
    data_inicio_operacao: date | None = None


class AeronaveUpdate(BaseModel):
    """Payload para atualização parcial de aeronave. As horas de voo têm lançamento próprio, com histórico."""
    model_config = ConfigDict(str_strip_whitespace=True)

    part_number: str | None = Field(default=None, max_length=50)
    serial_number: str | None = Field(default=None, min_length=1, max_length=50)
    matricula: str | None = Field(default=None, min_length=1, max_length=20, examples=["5916"])
    modelo: str | None = Field(default=None, min_length=1, max_length=50)
    status: StatusAeronave | None = None
    data_inicio_operacao: date | None = None

    # `None` só serve para "campo não enviado"; enviado explicitamente, violaria
    # o NOT NULL do banco (LC-41).
    @field_validator("serial_number", "matricula", "modelo", "status")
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


# ============================================================
# Horas de voo
# ============================================================

class HorasLancamento(BaseModel):
    """Total acumulado de uma aeronave, lido na data do pedido."""
    aeronave_id: uuid.UUID
    horas: float = Field(..., ge=0, le=100_000)


class HorasLancamentos(BaseModel):
    """Leituras do mesmo dia, de uma ou mais aeronaves. Grava todas ou nenhuma."""
    data: date
    lancamentos: list[HorasLancamento] = Field(..., min_length=1)
    # Número menor que o anterior só entra com confirmação.
    confirmar_menor: bool = False

    @field_validator("data")
    @classmethod
    def _nao_futura(cls, valor: date) -> date:
        if valor > hoje_local():
            raise ValueError("não pode estar no futuro")
        return valor

    @field_validator("lancamentos")
    @classmethod
    def _sem_repeticao(cls, valor: list[HorasLancamento]) -> list[HorasLancamento]:
        if len({x.aeronave_id for x in valor}) != len(valor):
            raise ValueError("cada aeronave entra uma vez só")
        return valor


class HorasFrotaOut(BaseModel):
    """Última leitura de uma aeronave. Sem lançamento, `data` é nula e `horas` é o total do cadastro, se houver."""
    aeronave_id: uuid.UUID
    matricula: str
    horas: float | None
    data: date | None
    trigrama: str | None


class HorasHistoricoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    horas: float
    data: date
    trigrama: str | None
    created_at: DataHoraLocal
