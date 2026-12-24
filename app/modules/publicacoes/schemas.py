"""
app/modules/publicacoes/schemas.py
Schemas Pydantic das publicações avulsas.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.shared.core.enums import StatusPublicacaoAvulsa, TipoPublicacao
from app.shared.core.texto import Texto


class PublicacaoAvulsaCreate(BaseModel):
    tipo: TipoPublicacao
    numero: Texto = Field(..., max_length=60)
    ano: int = Field(..., ge=1990, le=2100)
    data_emissao: date
    data_recebimento: date
    emissor: Texto = Field(..., max_length=100)
    titulo: Texto = Field(..., max_length=300)
    ementa: Texto = Field(
        ...,
        min_length=20,
        description="Campo mais valioso — mínimo de caracteres por ser o principal insumo de busca (R15)",
    )
    sistema_ata_id: uuid.UUID | None = None
    aplicabilidade: list[uuid.UUID] = Field(
        default_factory=list,
        description="IDs de aeronave. Vazio = aplicável à frota inteira (§9.2)",
    )


class PublicacaoAvulsaUpdate(BaseModel):
    """Só muda o que vier. `sistema_ata_id: null` tira o ATA; `aplicabilidade: []` volta a
    valer para a frota inteira."""

    tipo: TipoPublicacao | None = None
    numero: Texto | None = Field(default=None, max_length=60)
    ano: int | None = Field(default=None, ge=1990, le=2100)
    data_emissao: date | None = None
    data_recebimento: date | None = None
    aplicabilidade: list[uuid.UUID] | None = None
    titulo: Texto | None = Field(default=None, max_length=300)
    ementa: Texto | None = Field(default=None, min_length=20)
    emissor: Texto | None = Field(default=None, max_length=100)
    sistema_ata_id: uuid.UUID | None = None
    status_novo: StatusPublicacaoAvulsa | None = Field(
        default=None,
        alias="status",
        description="VIGENTE|CANCELADO|SUBSTITUIDO — usar junto com substituida_por_id ao substituir",
    )
    substituida_por_id: uuid.UUID | None = None


class AnexoAvulsaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome_original: str
    tamanho_bytes: int
    principal: bool
    created_at: datetime


class AeronaveDaAvulsa(BaseModel):
    id: uuid.UUID
    matricula: str


class PublicacaoAvulsaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tipo: TipoPublicacao
    numero: str
    ano: int
    data_emissao: date
    data_recebimento: date
    emissor: str
    titulo: str
    ementa: str
    status: StatusPublicacaoAvulsa
    sistema_ata_id: uuid.UUID | None
    substituida_por_id: uuid.UUID | None
    ativo: bool
    created_at: datetime
    anexos: list[AnexoAvulsaOut] = Field(default_factory=list)
    aplicabilidade: list[AeronaveDaAvulsa] = Field(
        default_factory=list, description="Vazio = frota inteira"
    )
    substituida_por: str | None = Field(default=None, description="Ex.: BS 314-24-0022/2026")


class PublicacaoAvulsaListItem(BaseModel):
    id: uuid.UUID
    tipo: TipoPublicacao
    numero: str
    ano: int
    titulo: str
    status: StatusPublicacaoAvulsa
    data_recebimento: date
    snippet: str | None = None
    """
    Trecho da ementa ao redor do termo buscado, com sentinelas `\\x02`/`\\x03`
    — NUNCA `<mark>` cru (achado B8). Só preenchido quando a busca tem
    `texto`; None quando a listagem é sem filtro de texto.
    """


class RespostaListaAvulsas(BaseModel):
    total: int
    results: list[PublicacaoAvulsaListItem]
