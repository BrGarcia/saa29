"""
app/modules/equipamentos/schemas.py
Schemas Pydantic v2 para Modelos, Slots, Itens e Inventário.
"""

import enum
import uuid
from datetime import datetime, date
from typing import Annotated
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)
from app.shared.core.enums import StatusItem
from app.shared.core.tempo import DataHoraLocal, hoje_local
from app.shared.core.texto import Texto

# Até dez/2026 a carga por planilha gravava S/N com este prefixo nas posições
# ausentes do arquivo (LC-04). Não é número de peça e não pode voltar ao banco.
PREFIXO_SN_FICTICIO = "XXXXXXX"


def _normalizar_identificador(valor: str) -> str:
    """Normaliza PN/SN para a forma canônica (sem espaços nas pontas, maiúsculas)."""
    return valor.strip().upper()


def _exigir_conteudo(valor: str) -> str:
    if not valor:
        raise ValueError("não pode ficar vazio")
    return valor


def _recusar_sn_ficticio(valor: str) -> str:
    if valor.startswith(PREFIXO_SN_FICTICIO):
        raise ValueError("não é um número de série real")
    return valor


# Fonte única de verdade da normalização de PN/SN: evita duplicatas lógicas
# ("abc123" vs "ABC123") sem espalhar `.strip().upper()` pelos services.
Identificador = Annotated[
    str, AfterValidator(_normalizar_identificador), AfterValidator(_exigir_conteudo)
]
NumeroSerie = Annotated[Identificador, AfterValidator(_recusar_sn_ficticio)]
# No ajuste e na carga por planilha, vazio significa "posição sem equipamento".
NumeroSerieOuVazio = Annotated[
    str, AfterValidator(_normalizar_identificador), AfterValidator(_recusar_sn_ficticio)
]


class _AtualizacaoParcial(BaseModel):
    """Base dos PATCH: campo ausente não muda; nulo só limpa campo opcional."""

    @field_validator("*")
    @classmethod
    def _recusar_nulo(cls, valor: object, info: ValidationInfo) -> object:
        if valor is None and info.field_name not in ("descricao", "ordem_exibicao"):
            raise ValueError("não pode ficar vazio")
        return valor


# ============================================================
# ModeloEquipamento (Part Number)
# ============================================================

class ModeloEquipamentoCreate(BaseModel):
    part_number: Identificador = Field(..., max_length=50)
    nome_generico: Texto = Field(..., max_length=100)
    descricao: str | None = None
    # Sem ela, vale a única em que a pessoa atua; com mais de uma, é obrigatória.
    oficina: str | None = None

class ModeloEquipamentoUpdate(_AtualizacaoParcial):
    part_number: Identificador | None = Field(None, max_length=50)
    nome_generico: Texto | None = Field(None, max_length=100)
    descricao: str | None = None
    oficina: str | None = Field(None, description="Leva junto posições, itens e vencimentos do P/N")

class ModeloEquipamentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    part_number: str
    nome_generico: str
    descricao: str | None
    oficina: str
    created_at: datetime


class ModeloEquipamentoAtualizado(ModeloEquipamentoOut):
    equivalentes_movidos: list[str] = Field(
        default_factory=list, description="P/N equivalentes que mudaram de oficina junto."
    )

# ============================================================
# SlotInventario (Posição na ANV)
# ============================================================

class SlotInventarioCreate(BaseModel):
    """Criação de slot.

    `sistema` e `posicao_xlsx` passam a ser OBRIGATÓRIOS aqui — e é esta
    mudança, não a nulabilidade da coluna, que corrige o bug de integração
    com o XLSX: um slot criado sem `posicao_xlsx` nascia com NULL e nunca
    casava na importação (o casamento é por `(part_number, posicao_xlsx)`
    em xlsx_service).
    """
    nome_posicao: Texto = Field(..., max_length=100)
    sistema: Texto = Field(..., max_length=50)
    posicao_xlsx: Identificador = Field(..., max_length=20)
    modelo_id: uuid.UUID
    descricao: str | None = Field(default=None, max_length=200)
    ordem_exibicao: int | None = None


class SlotInventarioUpdate(_AtualizacaoParcial):
    """Atualização parcial de slot.

    `ativo` não é exposto de propósito: ativar/inativar são endpoints
    dedicados, para que cada transição gere um registro de auditoria
    explícito em vez de se esconder num PATCH genérico.
    """
    nome_posicao: Texto | None = Field(default=None, max_length=100)
    sistema: Texto | None = Field(default=None, max_length=50)
    posicao_xlsx: Identificador | None = Field(default=None, max_length=20)
    modelo_id: uuid.UUID | None = None
    descricao: str | None = Field(default=None, max_length=200)
    ordem_exibicao: int | None = None


class SlotInventarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    nome_posicao: str
    sistema: str | None
    posicao_xlsx: str | None
    modelo_id: uuid.UUID
    descricao: str | None = None
    ordem_exibicao: int | None = None
    ativo: bool = True

# ============================================================
# ItemEquipamento (Instância Física)
# ============================================================

class ItemEquipamentoCreate(BaseModel):
    modelo_id: uuid.UUID
    numero_serie: NumeroSerie = Field(..., max_length=100)
    status: StatusItem = StatusItem.ATIVO

class ItemEquipamentoUpdate(_AtualizacaoParcial):
    """Correção de S/N ou status de um item físico."""
    numero_serie: NumeroSerie | None = Field(default=None, max_length=100)
    status: StatusItem | None = None


class ItemEquipamentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    modelo_id: uuid.UUID
    numero_serie: str
    status: StatusItem
    created_at: datetime


# ============================================================
# Auditoria de dados mestres
# ============================================================

class RemocaoJustificada(BaseModel):
    """Corpo exigido nas exclusões de dados mestres (RF-10).

    Vai em `POST /{id}/remover`, não em `DELETE` com corpo: nenhum dos
    endpoints DELETE do projeto recebe body, e corpo em DELETE é descartado
    por vários proxies — a aplicação roda atrás do nginx da VPS. O padrão
    seguido é o de `pedidos` (`POST /{id}/cancelar`).
    """
    justificativa: Texto = Field(..., min_length=5, max_length=500)


class AuditoriaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    entidade: str
    entidade_id: uuid.UUID
    acao: str
    valores_anteriores: dict | None
    valores_novos: dict | None
    justificativa: str | None
    usuario_id: uuid.UUID | None
    criado_em: DataHoraLocal

# ============================================================
# Instalações
# ============================================================

class InstalacaoCreate(BaseModel):
    aeronave_id: uuid.UUID
    slot_id: uuid.UUID
    data_instalacao: date = Field(default_factory=hoje_local)

class InstalacaoRemocao(BaseModel):
    data_remocao: date = Field(default_factory=hoje_local)

class InstalacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    item_id: uuid.UUID
    aeronave_id: uuid.UUID
    slot_id: uuid.UUID | None = None
    data_instalacao: date
    data_remocao: date | None

# ============================================================
# Inventário e Ajuste
# ============================================================

class InventarioItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slot_id: uuid.UUID
    modelo_id: uuid.UUID
    nome_posicao: str
    sistema: str | None = None
    # Necessário para a ordenação da grade: o sort acontece em Python
    # (service.listar_inventario_aeronave), então o campo precisa chegar até aqui.
    ordem_exibicao: int | None = None
    part_number: str
    nome_generico: str
    oficina: str

    # Compatibilidade Frontend (V1)
    equipamento_nome: str | None = None
    equipamento_id: uuid.UUID | None = None

    # Dados do item instalado (podem ser nulos se slot vazio)
    item_id: uuid.UUID | None = None
    numero_serie: str | None = None
    status_item: StatusItem | None = None
    instalacao_id: uuid.UUID | None = None
    data_instalacao: date | None = None
    data_atualizacao: DataHoraLocal | None = None
    usuario_trigrama: str | None = None
    aeronave_anterior: str | None = None

class AjusteInventarioCreate(BaseModel):
    aeronave_id: uuid.UUID
    slot_id: uuid.UUID | None = None
    equipamento_id: uuid.UUID | None = None  # DEPRECATED: compatibilidade Frontend (V1)
    numero_serie_real: NumeroSerieOuVazio = Field(..., max_length=100)
    forcar_transferencia: bool = False

    @model_validator(mode="after")
    def _resolver_slot_id(self) -> "AjusteInventarioCreate":
        """Garante `slot_id` preenchido, aceitando o alias legado `equipamento_id`.

        Resolver aqui (e não no service) elimina a repetição de
        `slot_id or equipamento_id` e dá ao service a garantia de valor.

        Raises:
            ValueError: nenhum dos dois identificadores foi informado (→ HTTP 422).
        """
        if self.slot_id is None:
            if self.equipamento_id is None:
                raise ValueError("Informe 'slot_id' (ou o campo legado 'equipamento_id').")
            self.slot_id = self.equipamento_id
        return self

class InventarioHistoricoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: DataHoraLocal
    item_sn: str
    aeronave_matricula: str
    slot_nome: str
    usuario_trigrama: str | None
    tipo_acao: str # "INSTALAÇÃO" ou "REMOÇÃO"
    oficina: str

class AjusteInventarioResponse(BaseModel):
    sucesso: bool
    mensagem: str
    requer_confirmacao: bool = False
    aeronave_conflito: str | None = None

# ============================================================
# XLSX Upload / Preview
# ============================================================

class XlsxPreviewItemOut(BaseModel):
    slot_id: uuid.UUID
    nome_posicao: str
    pn: str
    posicao_xlsx: str
    sn_encontrado: str | None
    # OK, REMOVED (na planilha sem S/N) ou NOT_FOUND (fora da planilha: não é
    # enviado na confirmação e a posição não muda).
    status: str
    status_msg: str

class XlsxPreviewOut(BaseModel):
    matricula: str
    aeronave_id: uuid.UUID | None
    total_linhas: int
    pns_encontrados: int
    pns_ignorados: int
    itens: list[XlsxPreviewItemOut]
    erros: list[str]
    # RISCO-02 (achados_equipamentos.md): vincula esta prévia à confirmação —
    # o cliente deve reenviar este valor em XlsxProcessRequest.preview_token.
    preview_token: str | None = None

class ResultadoConferencia(str, enum.Enum):
    """Resultado de uma posição na conferência com a planilha do SILOMS."""
    SN_DIFERENTE = "SN_DIFERENTE"      # inclui S/N ausente em um dos lados
    NAO_LOCALIZADO = "NAO_LOCALIZADO"  # P/N + posição ausentes da planilha
    NAO_COMPARADO = "NAO_COMPARADO"    # controle próprio, fora da planilha
    IGUAL = "IGUAL"

class ConferenciaSilomsItem(BaseModel):
    sistema: str | None
    nome_posicao: str
    part_number: str
    oficina: str
    sn_saa29: str | None
    sn_siloms: str | None
    resultado: ResultadoConferencia
    detalhe: str

class ConferenciaSilomsOut(BaseModel):
    matricula: str
    conferido_por: str
    total: int
    sn_diferentes: int
    nao_localizados: int
    iguais: int
    itens: list[ConferenciaSilomsItem]

class XlsxProcessConfirmItem(BaseModel):
    slot_id: uuid.UUID
    sn_final: NumeroSerieOuVazio

class XlsxProcessRequest(BaseModel):
    aeronave_id: uuid.UUID
    itens: list[XlsxProcessConfirmItem]
    preview_token: str
