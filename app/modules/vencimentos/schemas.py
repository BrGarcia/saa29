"""
app/modules/vencimentos/schemas.py
Schemas Pydantic v2 para Inteligência Temporal e Vencimentos.
"""

import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.shared.core.enums import OrigemControle, StatusVencimento
from app.shared.core.tempo import DataHoraLocal, hoje_local

CodigoControle = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=10)
]
TextoOpcional = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None


# ============================================================
# Tipos de Controle
# ============================================================

class TipoControleCreate(BaseModel):
    """Catálogo de códigos de controle. Periodicidade definida em EquipamentoControle."""
    nome: CodigoControle
    descricao: str | None = None
    dias_aviso: int = Field(30, ge=0, le=365, description="Dias antes do prazo para avisar")

class TipoControleUpdate(BaseModel):
    """Atualização de tipo de controle existente."""
    nome: CodigoControle | None = None
    descricao: str | None = None
    dias_aviso: int | None = Field(None, ge=0, le=365)

class TipoControleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    nome: str
    descricao: str | None
    dias_aviso: int
    created_at: DataHoraLocal


# ============================================================
# EquipamentoControle (Regras por PN)
# ============================================================

class EquipamentoControleCreate(BaseModel):
    modelo_id: uuid.UUID
    tipo_controle_id: uuid.UUID
    periodicidade_meses: int = Field(..., gt=0)

class EquipamentoControleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    modelo_id: uuid.UUID
    tipo_controle_id: uuid.UUID
    periodicidade_meses: int
    created_at: DataHoraLocal
    updated_at: DataHoraLocal | None = None
    alterado_por_id: uuid.UUID | None = None

    # Campos auxiliares para o frontend
    pn: str | None = None
    tipo_nome: str | None = None
    oficina: str | None = None


# ============================================================
# ControleVencimento
# ============================================================

class ControleVencimentoUpdate(BaseModel):
    data_ultima_exec: date
    observacao: TextoOpcional = None
    # Data anterior à última execução: só com confirmação e motivo em `observacao`.
    confirmar_retroativa: bool = False

    @field_validator("data_ultima_exec")
    @classmethod
    def data_nao_pode_ser_futura(cls, v: date) -> date:
        if v > hoje_local():
            raise ValueError("Data de execução não pode estar no futuro.")
        return v

class ControleVencimentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    item_id: uuid.UUID
    tipo_controle_id: uuid.UUID
    data_ultima_exec: date | None
    data_vencimento: date | None
    status: StatusVencimento
    origem: OrigemControle
    executado_por_id: uuid.UUID | None = None
    prorrogado: bool = False
    data_nova_vencimento: date | None = None
    created_at: DataHoraLocal


class ExecucaoVencimentoHistoricoOut(BaseModel):
    """Um registro imutável de execução passada (auditoria)."""
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    controle_id: uuid.UUID
    data_execucao: date
    data_vencimento_calculada: date
    periodicidade_meses: int
    executado_por_id: uuid.UUID | None
    observacao: str | None
    registrado_em: DataHoraLocal


# ============================================================
# Visão Matricial de Vencimentos (Matriz Frota x Slot x Controle)
# ============================================================

class VencimentoCelulaOut(BaseModel):
    """Uma célula da matrix: dados de um controle de um item instalado."""
    vencimento_id: uuid.UUID | None = None
    tipo_controle_nome: str
    data_ultima_exec: date | None = None
    executado_por_trigrama: str | None = None
    data_vencimento: date | None = None
    periodicidade_meses: int
    status: str  # OK, VENCENDO, VENCIDO, PRORROGADO ou DESINSTALADO (posição vazia)
    prorrogado: bool = False
    data_nova_vencimento: date | None = None
    numero_documento_prorrogacao: str | None = None

class SlotMatrizOut(BaseModel):
    """Um slot/sistema da aeronave com o SN instalado e seus controles."""
    slot_id: uuid.UUID | None = None
    sistema: str          # Ex: EGIR, ELT, V/UHF2
    nome_posicao: str | None = None
    part_number: str
    oficina: str
    numero_serie: str | None = None   # SN instalado (None se slot vazio)
    controles: list[VencimentoCelulaOut] = []

class AeronaveMatrizOut(BaseModel):
    """Uma linha da matriz: dados de uma aeronave e todos os seus slots."""
    aeronave_id: uuid.UUID
    matricula: str
    status_aeronave: str
    status_vencimento: str  # OK, VENCENDO, VENCIDO, INCOMPLETA
    slots: list[SlotMatrizOut] = []

class MatrizVencimentosOut(BaseModel):
    """Resposta completa da visão matricial."""
    # Colunas de cabeçalho: sistema -> lista de tipos de controle (nomes)
    cabecalho: dict[str, list[str]]   # Ex: {"EGIR": ["TBO"], "ELT": ["CRI","TBV"]}
    aeronaves: list[AeronaveMatrizOut]


# ============================================================
# Prorrogação de Vencimentos
# ============================================================

class ProrrogacaoVencimentoCreate(BaseModel):
    numero_documento: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
    ]
    data_concessao: date
    dias_adicionais: int = Field(..., ge=1, le=365)
    motivo: TextoOpcional = None
    observacao: TextoOpcional = None

class ProrrogacaoVencimentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    controle_id: uuid.UUID
    numero_documento: str
    data_concessao: date
    data_nova_vencimento: date
    dias_adicionais: int
    motivo: str | None
    observacao: str | None
    registrado_por_id: uuid.UUID | None
    ativo: bool
    created_at: DataHoraLocal
