"""
app/modules/encarregado/schemas.py
Schemas Pydantic v2 do módulo Encarregado — Ciência de Alterações.
"""

import uuid
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from app.shared.core.enums import CategoriaCiencia, EventoCiencia, MotivoMovimentacao
from app.shared.core.tempo import DataHoraLocal


class AlteracaoPendenteItem(BaseModel):
    """Um item pendente de ciência, já formatado para exibição em card."""

    categoria: CategoriaCiencia
    evento: EventoCiencia
    registro_id: str
    aeronave_matricula: str | None
    titulo: str
    detalhe: str | None
    responsavel_trigrama: str | None
    oficina: str
    data_evento: DataHoraLocal


class ListaPendentesResponse(BaseModel):
    """Resposta de `GET /pendentes` — itens agrupados por categoria.

    Os totais contam tudo o que está pendente; `itens_por_categoria` traz só os
    mais recentes de cada uma. `consultado_em` volta em `POST /ciencia/lote`.
    """

    total: int
    totais_por_categoria: dict[CategoriaCiencia, int]
    consultado_em: DataHoraLocal
    itens_por_categoria: dict[CategoriaCiencia, list[AlteracaoPendenteItem]]


def _motivo_so_no_inventario(categoria: CategoriaCiencia, motivo: MotivoMovimentacao | None) -> None:
    if motivo and categoria != CategoriaCiencia.INVENTARIO:
        raise ValueError("O motivo só existe nas alterações do inventário.")


class AlteracaoAnotada(BaseModel):
    """Uma alteração e o que o Encarregado escreveu nela. Nada além da chave é obrigatório."""

    evento: EventoCiencia
    registro_id: str
    motivo: MotivoMovimentacao | None = None
    observacao: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None

    @field_validator("observacao")
    @classmethod
    def _em_branco_e_sem_observacao(cls, valor: str | None) -> str | None:
        return valor or None

    @field_validator("registro_id")
    @classmethod
    def _normalizar_registro_id(cls, valor: str) -> str:
        """Remove hífens: o hex sem hífens é o formato de armazenamento real
        de `Uuid` no SQLite (ver `service._sem_ciencia`) — normalizar aqui
        torna o endpoint tolerante a um cliente que envie `str(uuid.UUID)`
        com hífens em vez do `registro_id` opaco devolvido por `/pendentes`.

        `uuid.UUID(hex=...)` também valida o formato: sem isso, um
        `registro_id` malformado (bug de cliente, ex.: id não inicializado)
        seria aceito e persistiria como linha órfã em `encarregado_ciencias`
        com 200 OK em vez de 422 — o anti-join nunca a encontraria (não
        casa com nenhum `cast(<pk>, String)` real), mas o dado ficaria
        acumulado sem que ninguém percebesse o bug de origem."""
        normalizado = valor.replace("-", "").strip().lower()
        uuid.UUID(hex=normalizado)
        return normalizado


class DarCienciaRequest(AlteracaoAnotada):
    """Payload de `POST /ciencia` — identifica o item de origem pela mesma
    chave usada no anti-join (categoria, evento, registro_id)."""

    categoria: CategoriaCiencia

    @model_validator(mode="after")
    def _conferir_motivo(self):
        _motivo_so_no_inventario(self.categoria, self.motivo)
        return self


class DarCienciaEmLoteRequest(BaseModel):
    """Payload de `POST /ciencia/lote`. `ate` é o `consultado_em` da lista que
    o usuário tinha na tela: o que chegou depois não recebe ciência sem ser visto."""

    categoria: CategoriaCiencia
    oficina: str | None = Field(None, description="Dispensável para quem atua em uma só.")
    ate: AwareDatetime
    anotacoes: list[AlteracaoAnotada] = Field([], description="Só as que têm motivo ou observação.")

    @model_validator(mode="after")
    def _conferir_motivos(self):
        for anotada in self.anotacoes:
            _motivo_so_no_inventario(self.categoria, anotada.motivo)
        return self


class CienciaEmLoteOut(BaseModel):
    """Ciências criadas, para o botão Desfazer. `itens` conta cartões: a troca é um só e
    tem duas ciências."""

    ids: list[uuid.UUID]
    itens: int


class DesfazerCienciasRequest(BaseModel):
    ids: list[uuid.UUID] = Field(..., min_length=1)


class CienciaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    categoria: CategoriaCiencia
    evento: EventoCiencia
    registro_id: str
    usuario_trigrama: str | None
    dado_em: DataHoraLocal
    motivo: MotivoMovimentacao | None
    observacao: str | None
    ids: list[uuid.UUID] = Field(description="Para desfazer. Na troca são duas: a peça que saiu e a que entrou.")
