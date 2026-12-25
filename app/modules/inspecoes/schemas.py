"""
Schemas Pydantic do modulo isolado de inspecoes.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.shared.core.enums import StatusInspecao, StatusTarefaInspecao
from app.shared.core.tempo import DataHoraLocal
from app.shared.core.texto import Texto


class AeronaveResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    matricula: str
    serial_number: str | None = None
    status: str | None = None


class UsuarioResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str
    posto: str | None = None
    trigrama: str | None = None
    username: str | None = None


class TipoInspecaoCreate(BaseModel):
    codigo: Texto = Field(max_length=30)
    nome: Texto = Field(max_length=150)
    descricao: str | None = None
    duracao_dias: int = Field(default=0, ge=0, le=180)


class TipoInspecaoUpdate(BaseModel):
    codigo: Texto | None = Field(default=None, max_length=30)
    nome: Texto | None = Field(default=None, max_length=150)
    descricao: str | None = None
    duracao_dias: int | None = Field(default=None, ge=0, le=180)
    ativo: bool | None = None


class TipoInspecaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str
    nome: str
    descricao: str | None
    duracao_dias: int
    ativo: bool
    created_at: DataHoraLocal
    updated_at: DataHoraLocal | None


class TipoInspecaoListItem(TipoInspecaoOut):
    """Tipo com a quantidade de tarefas que uma inspeção nova receberia (LC-62)."""

    total_tarefas: int = 0
    # Só as oficinas que a pessoa vê.
    tarefas_por_oficina: dict[str, int] = {}


class TarefaCatalogoCreate(BaseModel):
    titulo: Texto = Field(max_length=200)
    oficina: str | None = Field(default=None, max_length=10, description="Obrigatória para quem atua em mais de uma")
    descricao: str | None = None
    sistema: str | None = Field(default=None, max_length=100)
    manual: str | None = Field(default=None, max_length=100)
    codigo_tarefa: str | None = Field(default=None, max_length=60)
    ativa: bool = True


class TarefaCatalogoUpdate(BaseModel):
    titulo: Texto | None = Field(default=None, max_length=200)
    oficina: str | None = Field(default=None, max_length=10)
    descricao: str | None = None
    sistema: str | None = Field(default=None, max_length=100)
    manual: str | None = Field(default=None, max_length=100)
    codigo_tarefa: str | None = Field(default=None, max_length=60)
    ativa: bool | None = None


class TarefaCatalogoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    titulo: str
    oficina: str
    descricao: str | None
    sistema: str | None
    manual: str | None
    codigo_tarefa: str | None
    ativa: bool
    created_at: DataHoraLocal
    updated_at: DataHoraLocal | None


class TarefaTemplateCreate(BaseModel):
    tarefa_catalogo_id: uuid.UUID
    ordem: int | None = Field(default=None, ge=1, description="Sem ela, a tarefa entra no fim")
    obrigatoria: bool = True


class TarefaTemplateUpdate(BaseModel):
    ordem: int | None = Field(default=None, ge=1)
    obrigatoria: bool | None = None


class TarefaTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tipo_inspecao_id: uuid.UUID
    tarefa_catalogo_id: uuid.UUID
    ordem: int
    obrigatoria: bool
    created_at: DataHoraLocal
    tarefa_catalogo: TarefaCatalogoOut | None = None


class ReordenarTarefaItem(BaseModel):
    id: uuid.UUID
    ordem: int = Field(ge=1)


class ReordenarTarefas(BaseModel):
    tarefas: list[ReordenarTarefaItem] = Field(min_length=1)


class InspecaoCreate(BaseModel):
    aeronave_id: uuid.UUID
    tipos_inspecao_ids: list[uuid.UUID] = Field(min_length=1)
    oficinas: list[str] = Field(default=[], max_length=10, description="Vazia: a única em que a pessoa atua")
    data_inicio: datetime | None = None
    data_fim_prevista: datetime | None = None
    observacoes: str | None = None


class InspecaoUpdate(BaseModel):
    observacoes: str | None = None


class InspecaoFinalizar(BaseModel):
    oficina: str | None = Field(default=None, max_length=10, description="Obrigatória para quem atua em mais de uma")


class InspecaoIncluirOficina(BaseModel):
    oficina: str = Field(max_length=10)


class FiltroInspecao(BaseModel):
    aeronave_id: uuid.UUID | None = None
    tipo_inspecao_id: uuid.UUID | None = None
    status: StatusInspecao | None = None
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=1000)


class InspecaoTarefaCreate(BaseModel):
    oficina: str | None = Field(default=None, max_length=10, description="Obrigatória para quem atua em mais de uma")
    ordem: int | None = Field(default=None, ge=1)
    titulo: Texto = Field(max_length=200)
    descricao: str | None = None
    sistema: str | None = Field(default=None, max_length=100)
    manual: str | None = Field(default=None, max_length=100)
    codigo_tarefa: str | None = Field(default=None, max_length=60)
    obrigatoria: bool = True


class InspecaoTarefaUpdate(BaseModel):
    status: StatusTarefaInspecao
    observacao_execucao: str | None = None
    executado_por_id: uuid.UUID | None = None
    pane_id: uuid.UUID | None = None


class InspecaoTarefaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    inspecao_id: uuid.UUID
    oficina: str
    tarefa_catalogo_id: uuid.UUID | None
    ordem: int
    titulo: str
    descricao: str | None
    sistema: str | None
    manual: str | None
    codigo_tarefa: str | None
    obrigatoria: bool
    status: StatusTarefaInspecao
    observacao_execucao: str | None
    executado_por_id: uuid.UUID | None
    executado_por: UsuarioResumo | None = None
    data_execucao: DataHoraLocal | None
    lancado_por_id: uuid.UUID | None = None
    lancado_por: UsuarioResumo | None = None
    pane_id: uuid.UUID | None = None
    created_at: DataHoraLocal
    updated_at: DataHoraLocal | None


class InspecaoOficinaOut(BaseModel):
    """Parte de uma oficina na inspeção. Os totais só vêm para quem vê os cartões dela."""

    model_config = ConfigDict(from_attributes=True)

    oficina: str
    finalizada_em: DataHoraLocal | None
    finalizada_por: UsuarioResumo | None = None
    total_tarefas: int | None = None
    tarefas_concluidas: int | None = None
    tem_checklist: bool = False


class InspecaoDados(BaseModel):
    """Inspeção sem os cartões, que são de cada oficina e vêm de uma consulta própria."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    aeronave_id: uuid.UUID
    aeronave: AeronaveResumo | None = None
    tipos_aplicados: list[TipoInspecaoOut] = []
    status: StatusInspecao
    data_abertura: DataHoraLocal
    data_inicio: DataHoraLocal
    data_fim_prevista: DataHoraLocal | None
    data_conclusao: DataHoraLocal | None
    data_cancelamento: DataHoraLocal | None = None
    observacoes: str | None
    aberto_por_id: uuid.UUID
    aberto_por_trigrama: str | None = None
    aberto_por: UsuarioResumo | None = None
    concluido_por_id: uuid.UUID | None
    concluido_por_trigrama: str | None = None
    concluido_por: UsuarioResumo | None = None
    cancelado_por_id: uuid.UUID | None = None
    cancelado_por_trigrama: str | None = None
    cancelado_por: UsuarioResumo | None = None
    created_at: DataHoraLocal
    updated_at: DataHoraLocal | None


class InspecaoOut(InspecaoDados):
    partes: list[InspecaoOficinaOut] = []
    tarefas: list[InspecaoTarefaOut] = []


class InspecaoListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    aeronave_id: uuid.UUID
    aeronave: AeronaveResumo | None = None
    tipos_aplicados: list[TipoInspecaoOut] = []
    status: StatusInspecao
    data_abertura: DataHoraLocal
    data_inicio: DataHoraLocal
    data_fim_prevista: DataHoraLocal | None
    data_conclusao: DataHoraLocal | None
    observacoes: str | None
    aberto_por_trigrama: str | None = None
    concluido_por_trigrama: str | None = None
    partes: list[InspecaoOficinaOut] = []
    total_tarefas: int = 0
    tarefas_concluidas: int = 0
    progresso_percentual: int = 0
