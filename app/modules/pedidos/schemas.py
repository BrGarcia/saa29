"""
app/modules/pedidos/schemas.py
Schemas Pydantic v2 para o módulo Central de Pedidos.
"""

import uuid
from datetime import date
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.shared.core.enums import StatusPedido, TipoPedido
from app.shared.core.tempo import DataHoraLocal
from app.shared.core.texto import Texto

# Usar em modelos com `str_strip_whitespace=True`: só espaços conta como vazio.
TextoOpcional = Annotated[str | None, AfterValidator(lambda valor: valor or None)]


class FiltroPedido(BaseModel):
    """Parâmetros de filtro para listagem/resumo de pedidos."""
    texto: str | None = None
    status: StatusPedido | None = None
    tipo_pedido: TipoPedido | None = None
    aeronave_id: uuid.UUID | None = None
    excluidos: bool = Field(default=False, description="Exibir apenas pedidos excluídos (soft delete)")
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=1000)


class PedidoCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    numero_pedido: Texto = Field(..., max_length=50)
    aeronave_id: uuid.UUID
    part_number: Texto = Field(..., max_length=50)
    nomenclatura: Texto = Field(..., max_length=100)
    oficina: TextoOpcional = Field(None, description="Só para P/N fora do cadastro. Em branco, o pedido é das duas.")
    tipo_pedido: TipoPedido = TipoPedido.NORMAL
    numero_emergencia: TextoOpcional = Field(None, max_length=50)
    quantidade: int = Field(default=1, ge=1, le=999)
    observacao: TextoOpcional = Field(None, max_length=1000)

    @model_validator(mode="after")
    def _validar_regras(self):
        # RN-03 / RN-04. Reforçado também no service (defesa em profundidade).
        if self.tipo_pedido == TipoPedido.EMERGENCIA and not self.numero_emergencia:
            raise ValueError("numero_emergencia é obrigatório para pedidos de EMERGENCIA")
        if self.tipo_pedido == TipoPedido.NORMAL:
            self.numero_emergencia = None
        return self


class PedidoUpdate(BaseModel):
    """RN-09: só é aceito quando o pedido está PENDENTE (checado no service).

    `extra="forbid"`: mesma proteção usada em PaneUpdate contra campos
    desconhecidos silenciosamente ignorados.

    Campo ausente não muda. `observacao`, `numero_emergencia` e `oficina` enviados
    vazios ou nulos são apagados; nos demais, nulo equivale a ausente.
    """
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    numero_pedido: Texto | None = Field(None, max_length=50)
    part_number: Texto | None = Field(None, max_length=50)
    nomenclatura: Texto | None = Field(None, max_length=100)
    oficina: TextoOpcional = None
    tipo_pedido: TipoPedido | None = None
    numero_emergencia: TextoOpcional = Field(None, max_length=50)
    quantidade: int | None = Field(None, ge=1, le=999)
    observacao: TextoOpcional = Field(None, max_length=1000)


class PedidoCancelar(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    motivo: Texto = Field(..., max_length=500)


class PedidoOut(BaseModel):
    """Representação plana do pedido.

    ATENÇÃO: aeronave_matricula e os campos `*_trigrama` NÃO são atributos do
    ORM `Pedido` — não usar
    `PedidoOut.model_validate(pedido)` diretamente. Montar via
    `service._to_out(pedido)`, que já garante que as relações necessárias
    foram carregadas (selectinload) antes de acessá-las.
    """
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    numero_pedido: str
    aeronave_id: uuid.UUID
    aeronave_matricula: str
    part_number: str
    nomenclatura: str
    oficina: str | None
    tipo_pedido: str
    numero_emergencia: str | None
    status: str
    quantidade: int
    observacao: str | None
    data_pedido: date
    data_atendimento: DataHoraLocal | None
    data_cancelamento: DataHoraLocal | None
    motivo_cancelamento: str | None
    solicitante_trigrama: str | None
    atendido_por_trigrama: str | None
    cancelado_por_trigrama: str | None
    excluido_por_trigrama: str | None
    data_exclusao: DataHoraLocal | None
    restaurado_por_trigrama: str | None
    data_restauracao: DataHoraLocal | None
    ativo: bool
    created_at: DataHoraLocal


class PedidoResumo(BaseModel):
    """Contadores para os cards de resumo da tela — GET /pedidos/resumo.
    Respeita os mesmos filtros (exceto paginação) da listagem."""
    total: int
    pendentes: int
    atendidos: int
    cancelados: int
    emergencias: int
