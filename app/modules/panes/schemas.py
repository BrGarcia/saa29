"""
app/panes/schemas.py
Schemas Pydantic v2 para panes, anexos e responsáveis.
"""

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.shared.core.enums import StatusPane, TipoPapel, TipoAnexo
from app.shared.core.tempo import DataHoraLocal
from app.modules.aeronaves.schemas import AeronaveListItem
from app.modules.auth.schemas import UsuarioOut


class SistemaAtaOut(BaseModel):
    """Representação de um sistema ATA."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    descricao: str
    ativo: bool


# ============================================================
# Filtros
# ============================================================

class FiltroPane(BaseModel):
    """Parâmetros de filtro para listagem de panes (RF-06)."""
    texto: str | None = None
    status: StatusPane | None = None
    aeronave_id: uuid.UUID | None = None
    data_inicio: date | None = Field(default=None, description="Primeiro dia, no calendário da unidade")
    data_fim: date | None = Field(default=None, description="Último dia, incluído por inteiro")
    excluidas: bool | None = Field(default=False, description="Exibir apenas panes excluídas")
    skip: int = Field(default=0, ge=0, description="Paginação: saltar N registros")
    limit: int = Field(default=100, ge=1, le=1000, description="Paginação: limite de registros retornados")


# ============================================================
# Pane
# ============================================================

class PaneCreate(BaseModel):
    """Payload para abertura de nova pane (RF-07, RF-08)."""
    aeronave_id: uuid.UUID
    sistema_ata_id: uuid.UUID | None = Field(default=None)
    descricao: str = Field(
        default="AGUARDANDO EDICAO",
        description="Descrição da pane. Se vazio, definir como 'AGUARDANDO EDICAO' (RN-05)",
    )
    mantenedor_responsavel_id: uuid.UUID | None = Field(
        default=None,
        description="Responsável inicial opcional pela pane.",
    )
    # status inicial = ABERTA (definido no service, não pelo cliente)


class PaneUpdate(BaseModel):
    """Payload para edição de pane aberta (RF-10). RN-03: apenas panes abertas.
    Status não pode ser alterado via PUT — use POST /{pane_id}/concluir para finalizar a pane.
    `sistema_ata_id: null` retira o sistema da pane; campo ausente não muda nada (LC-39).
    """
    model_config = ConfigDict(extra="forbid")

    sistema_ata_id: uuid.UUID | None = Field(default=None)
    descricao: str | None = None
    comentarios: str | None = None


class PaneConcluir(BaseModel):
    """Payload para conclusão de pane (RF-12)."""
    observacao_conclusao: str | None = None


class AnexoOut(BaseModel):
    """Representação pública de um anexo."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pane_id: uuid.UUID
    caminho_arquivo: str
    tipo: TipoAnexo
    created_at: DataHoraLocal


class ResponsavelOut(BaseModel):
    """Representação de um responsável vinculado a uma pane."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    usuario_id: uuid.UUID
    trigrama: str | None = None
    papel: TipoPapel
    created_at: DataHoraLocal


class PaneOut(BaseModel):
    """Representação detalhada de uma pane (RF-09)."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str | None = None
    aeronave_id: uuid.UUID
    aeronave: AeronaveListItem | None = None
    status: StatusPane
    sistema_ata_id: uuid.UUID | None = None
    sistema_ata: SistemaAtaOut | None = None
    descricao: str
    data_abertura: DataHoraLocal
    data_conclusao: DataHoraLocal | None
    observacao_conclusao: str | None
    comentarios: str | None
    criado_por_id: uuid.UUID
    criador: UsuarioOut | None = None
    concluido_por_id: uuid.UUID | None
    concluido_por: UsuarioOut | None = Field(default=None, validation_alias="responsavel_conclusao")
    ativo: bool
    created_at: DataHoraLocal
    anexos: list[AnexoOut] = []
    responsaveis: list[ResponsavelOut] = []


class PaneListItem(BaseModel):
    """Representação resumida para cards do dashboard (RF-04, RF-05)."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str | None = None
    aeronave_id: uuid.UUID
    aeronave: AeronaveListItem | None = None
    status: StatusPane
    sistema_ata_id: uuid.UUID | None = None
    sistema_ata: SistemaAtaOut | None = None
    descricao: str
    data_abertura: DataHoraLocal
    data_conclusao: DataHoraLocal | None
    observacao_conclusao: str | None
    comentarios: str | None
    criado_por_id: uuid.UUID
    criador: UsuarioOut | None = None
    ativo: bool
    responsaveis: list[ResponsavelOut] = []


# ============================================================
# Responsável
# ============================================================

class AdicionarResponsavel(BaseModel):
    """Payload para vincular responsável a uma pane. O papel gravado é a função
    do militar no cadastro, e não um dado enviado pela tela (LC-40)."""
    usuario_id: uuid.UUID
