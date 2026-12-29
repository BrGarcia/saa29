"""
app/modules/encarregado/service.py
Camada de serviço do módulo Encarregado — Ciência de Alterações
(feature_encarregado_ciencia.md v2.0).

Este módulo é EXCLUSIVAMENTE DE LEITURA sobre panes/inspecao_tarefas/
instalacoes/controle_vencimentos (RN-ENC-05): nenhuma função aqui escreve,
atualiza ou apaga uma linha dessas tabelas. A única escrita é em
`encarregado_ciencias`, via `dar_ciencia`/`desfazer_ciencia`.
"""

import uuid
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from typing import NamedTuple

from sqlalchemy import ColumnElement, String, and_, cast, delete, exists, func, literal, or_, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, selectinload

from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.encarregado.models import EncarregadoCiencia
from app.modules.encarregado.schemas import (
    AlteracaoPendenteItem,
    CienciaOut,
    CienciaEmLoteOut,
    DarCienciaEmLoteRequest,
    DarCienciaRequest,
    ListaPendentesResponse,
)
from app.modules.equipamentos.models import REMOVIDO_POR, Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.inspecoes.models import Inspecao, InspecaoTarefa
from app.modules.panes.models import Pane
from app.modules.vencimentos.models import (
    ControleVencimento,
    ExecucaoVencimentoHistorico,
    ProrrogacaoVencimento,
    TipoControle,
)
from app.shared.core import exceptions as domain_exc
from app.shared.core.enums import CategoriaCiencia, EventoCiencia, Janela, StatusPane, StatusTarefaInspecao
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import agora_utc

# RN-ENC-02: quantos itens a tela mostra por categoria. O total é sempre informado.
LIMITE_POR_CATEGORIA = 100

# Linhas por comando nas gravações em lote, abaixo do limite de parâmetros do SQLite.
TAMANHO_LOTE = 500

ESTOQUE_LABEL = "ESTOQUE"

FORA_DA_LISTA = "Esta alteração não está mais na lista. Atualize a página."
CIENCIA_NAO_ENCONTRADA = "Registro de ciência não encontrado."
JA_TEM_CIENCIA = "Outra pessoa já deu ciência nesta alteração. O que você escreveu não foi gravado."

# (categoria, evento, registro_id) e (motivo, observação)
Chave = tuple[CategoriaCiencia, EventoCiencia, str]
Anotacao = tuple[str | None, str | None]


def _sem_ciencia(categoria: CategoriaCiencia, evento: EventoCiencia, registro_id_col):
    """Anti-join (RN-ENC-01): verdadeiro quando o registro de origem ainda
    não tem uma linha correspondente em `encarregado_ciencias`. Aplicado no
    WHERE da própria query de origem — antes do LIMIT — para não truncar a
    lista descartando itens que na verdade já foram vistados.

    `cast(registro_id_col, String)` no SQLite devolve o hex sem hífens (o
    formato de armazenamento real de `Uuid`, não `str(uuid.UUID)`) — por
    isso `AlteracaoPendenteItem.registro_id` é sempre construído com
    `.hex`, nunca `str(...)`. Divergir os dois quebra o anti-join
    silenciosamente (a ciência é gravada, mas nunca é encontrada aqui)."""
    return ~exists().where(
        EncarregadoCiencia.categoria == categoria.value,
        EncarregadoCiencia.evento == evento.value,
        EncarregadoCiencia.registro_id == cast(registro_id_col, String),
    )


class _Origem(NamedTuple):
    """De onde vem um evento: chave, momento em que foi registrado, a oficina
    que dá ciência (ADR-007) e quais linhas contam como alteração."""

    id: ColumnElement
    data: ColumnElement
    oficina: ColumnElement
    condicoes: tuple[ColumnElement[bool], ...]


def _oficina_do_item(item_id: ColumnElement, origem: type) -> ColumnElement:
    """A oficina do P/N do item. `correlate` prende a subconsulta à linha de origem,
    mesmo quando a consulta de fora também usa itens e P/N."""
    return (
        select(ModeloEquipamento.oficina)
        .join(ItemEquipamento, ItemEquipamento.modelo_id == ModeloEquipamento.id)
        .where(ItemEquipamento.id == item_id)
        .correlate(origem)
        .scalar_subquery()
    )


def _oficina_do_controle(controle_id: ColumnElement, origem: type) -> ColumnElement:
    return (
        select(ModeloEquipamento.oficina)
        .join(ItemEquipamento, ItemEquipamento.modelo_id == ModeloEquipamento.id)
        .join(ControleVencimento, ControleVencimento.item_id == ItemEquipamento.id)
        .where(ControleVencimento.id == controle_id)
        .correlate(origem)
        .scalar_subquery()
    )


# Todos os pares (categoria, evento) que existem. O que não está aqui não
# pode receber ciência (LC-74).
_ORIGENS: dict[tuple[CategoriaCiencia, EventoCiencia], _Origem] = {
    (CategoriaCiencia.PANES, EventoCiencia.CONCLUSAO): _Origem(
        Pane.id, Pane.data_conclusao, Pane.oficina_resolveu,
        (Pane.status == StatusPane.RESOLVIDA.value, Pane.ativo.is_(True)),  # RN-ENC-06
    ),
    (CategoriaCiencia.INSPECAO, EventoCiencia.EXECUCAO): _Origem(
        InspecaoTarefa.id, InspecaoTarefa.data_execucao, InspecaoTarefa.oficina,
        (InspecaoTarefa.status == StatusTarefaInspecao.CONCLUIDA.value,),
    ),
    # Instalação sem autor é da carga inicial, feita com dados do próprio
    # SILOMS: não há o que transcrever.
    (CategoriaCiencia.INVENTARIO, EventoCiencia.INSTALACAO): _Origem(
        Instalacao.id, Instalacao.created_at, _oficina_do_item(Instalacao.item_id, Instalacao),
        (Instalacao.usuario_id.is_not(None),),
    ),
    (CategoriaCiencia.INVENTARIO, EventoCiencia.REMOCAO): _Origem(
        Instalacao.id, Instalacao.removido_em, _oficina_do_item(Instalacao.item_id, Instalacao),
        (Instalacao.data_remocao.is_not(None),),
    ),
    (CategoriaCiencia.VENCIMENTOS, EventoCiencia.EXECUCAO): _Origem(
        ExecucaoVencimentoHistorico.id, ExecucaoVencimentoHistorico.registrado_em,
        _oficina_do_controle(ExecucaoVencimentoHistorico.controle_id, ExecucaoVencimentoHistorico), (),
    ),
    (CategoriaCiencia.VENCIMENTOS, EventoCiencia.PRORROGACAO): _Origem(
        ProrrogacaoVencimento.id, ProrrogacaoVencimento.created_at,
        _oficina_do_controle(ProrrogacaoVencimento.controle_id, ProrrogacaoVencimento),
        (ProrrogacaoVencimento.ativo.is_(True),),
    ),
}


def _pendente(
    categoria: CategoriaCiencia, evento: EventoCiencia, oficinas: tuple[str, ...]
) -> ColumnElement[bool]:
    """Condição única de "ainda sem ciência", usada na lista, na contagem e no
    lote. Não há prazo: o item só sai quando alguém dá ciência (LC-73)."""
    origem = _ORIGENS[categoria, evento]
    return and_(
        origem.data.is_not(None),
        origem.oficina.in_(oficinas),
        *origem.condicoes,
        _sem_ciencia(categoria, evento, origem.id),
    )


def _mesma_troca(saiu, entrou) -> ColumnElement[bool]:
    """A peça que saiu e a que entrou no lugar dela, gravadas pelo Inventário no mesmo instante.
    Remover e instalar depois, em dois passos, não é troca: são dois cartões."""
    return and_(
        saiu.aeronave_id == entrou.aeronave_id,
        saiu.slot_id == entrou.slot_id,
        saiu.id != entrou.id,
        saiu.removido_em == entrou.created_at,
        _oficina_do_item(saiu.item_id, saiu) == _oficina_do_item(entrou.item_id, entrou),
    )


def _tem_cartao(
    categoria: CategoriaCiencia, evento: EventoCiencia, oficinas: tuple[str, ...]
) -> ColumnElement[bool]:
    """Pendente e com cartão próprio. A peça que saiu em uma troca aparece no cartão da que
    entrou, enquanto ele estiver na lista."""
    pendente = _pendente(categoria, evento, oficinas)
    if evento != EventoCiencia.REMOCAO:
        return pendente
    Entrou = aliased(Instalacao)
    no_cartao_da_troca = exists().where(
        _mesma_troca(Instalacao, Entrou),
        Entrou.usuario_id.is_not(None),
        _sem_ciencia(CategoriaCiencia.INVENTARIO, EventoCiencia.INSTALACAO, Entrou.id),
    )
    return and_(pendente, ~no_cartao_da_troca)


async def _remocoes_das_trocas(db: AsyncSession, chaves: Iterable[Chave]) -> dict[Chave, Chave]:
    """Para cada instalação feita em uma troca, a remoção da peça que ela substituiu."""
    instalacoes = [uuid.UUID(hex=r) for _, evento, r in chaves if evento == EventoCiencia.INSTALACAO]
    Saiu, Entrou = aliased(Instalacao), aliased(Instalacao)
    pares: dict[Chave, Chave] = {}
    for i in range(0, len(instalacoes), TAMANHO_LOTE):
        linhas = await db.execute(
            select(Entrou.id, Saiu.id)
            .join(Saiu, _mesma_troca(Saiu, Entrou))
            .where(Entrou.id.in_(instalacoes[i:i + TAMANHO_LOTE]))
        )
        for entrou, saiu in linhas:
            pares[CategoriaCiencia.INVENTARIO, EventoCiencia.INSTALACAO, entrou.hex] = (
                CategoriaCiencia.INVENTARIO, EventoCiencia.REMOCAO, saiu.hex,
            )
    return pares


async def _oficina_do_registro(
    db: AsyncSession, categoria: CategoriaCiencia, evento: EventoCiencia, registro_id: str
) -> str | None:
    origem = _ORIGENS[categoria, evento]
    return await db.scalar(select(origem.oficina).where(origem.id == uuid.UUID(hex=registro_id)))


# --------------------------------------------------------------------- #
# PANES — pane resolvida
# --------------------------------------------------------------------- #

async def _pendentes_panes(
    db: AsyncSession, limite: int, oficinas: tuple[str, ...]
) -> list[AlteracaoPendenteItem]:
    """Card: `[AERONAVE] [DESCRICAO] [OBSERVACAO_CONCLUSAO] [TRIGRAMA]`."""
    stmt = (
        select(
            Pane.id,
            Pane.descricao,
            Pane.observacao_conclusao,
            Pane.data_conclusao,
            Aeronave.matricula,
            Usuario.trigrama,
            _ORIGENS[CategoriaCiencia.PANES, EventoCiencia.CONCLUSAO].oficina,
        )
        .join(Aeronave, Pane.aeronave_id == Aeronave.id)
        .outerjoin(Usuario, Pane.concluido_por_id == Usuario.id)
        .where(
            _pendente(CategoriaCiencia.PANES, EventoCiencia.CONCLUSAO, oficinas),
        )
        .order_by(Pane.data_conclusao.desc())
        .limit(limite)
    )
    rows = (await db.execute(stmt)).all()
    return [
        AlteracaoPendenteItem(
            categoria=CategoriaCiencia.PANES,
            evento=EventoCiencia.CONCLUSAO,
            registro_id=pane_id.hex,
            aeronave_matricula=matricula,
            titulo=descricao,
            detalhe=observacao_conclusao,
            responsavel_trigrama=trigrama,
            oficina=oficina,
            data_evento=data_conclusao,
        )
        for pane_id, descricao, observacao_conclusao, data_conclusao, matricula, trigrama, oficina in rows
    ]


# --------------------------------------------------------------------- #
# INSPECAO — tarefa concluída
# --------------------------------------------------------------------- #

async def _pendentes_inspecao(
    db: AsyncSession, limite: int, oficinas: tuple[str, ...]
) -> list[AlteracaoPendenteItem]:
    """Card: `[AERONAVE] [TITULO] [TRIGRAMA]`."""
    stmt = (
        select(
            InspecaoTarefa.id,
            InspecaoTarefa.titulo,
            InspecaoTarefa.data_execucao,
            Aeronave.matricula,
            Usuario.trigrama,
            _ORIGENS[CategoriaCiencia.INSPECAO, EventoCiencia.EXECUCAO].oficina,
        )
        .join(Inspecao, InspecaoTarefa.inspecao_id == Inspecao.id)
        .join(Aeronave, Inspecao.aeronave_id == Aeronave.id)
        .outerjoin(Usuario, InspecaoTarefa.executado_por_id == Usuario.id)
        .where(
            _pendente(CategoriaCiencia.INSPECAO, EventoCiencia.EXECUCAO, oficinas),
        )
        .order_by(InspecaoTarefa.data_execucao.desc())
        .limit(limite)
    )
    rows = (await db.execute(stmt)).all()
    return [
        AlteracaoPendenteItem(
            categoria=CategoriaCiencia.INSPECAO,
            evento=EventoCiencia.EXECUCAO,
            registro_id=tarefa_id.hex,
            aeronave_matricula=matricula,
            titulo=titulo,
            detalhe=None,
            responsavel_trigrama=trigrama,
            oficina=oficina,
            data_evento=data_execucao,
        )
        for tarefa_id, titulo, data_execucao, matricula, trigrama, oficina in rows
    ]


# --------------------------------------------------------------------- #
# INVENTARIO — instalação e remoção (2 eventos por linha, esclarecimento §2.2).
# A troca gera os dois eventos e um cartão só.
# --------------------------------------------------------------------- #

async def _pendentes_inventario(
    db: AsyncSession, limite: int, oficinas: tuple[str, ...]
) -> list[AlteracaoPendenteItem]:
    """Card: `[AERONAVE] [SLOT] [SN SAIU] [SN ENTROU] [TRIGRAMA]`."""
    def descrever(saiu: str | None, entrou: str | None) -> str:
        # A mesma peça que saiu e voltou só "entrou".
        partes = [f"Saiu: S/N {saiu}"] if saiu and saiu != entrou else []
        return " → ".join(partes + ([f"Entrou: S/N {entrou}"] if entrou else []))

    InstalacaoAnterior = aliased(Instalacao)
    ItemAnterior = aliased(ItemEquipamento)

    # "SN que saiu": o último item removido desta posição até o momento em que
    # o novo foi registrado. Compara-se o momento do registro, e não o dia,
    # porque a troca grava a remoção e a instalação na mesma data (LC-72).
    # Remoções antigas podem não ter o momento: nelas vale o dia. Ausente =>
    # a posição estava vaga. `datetime()` iguala os formatos com e sem
    # frações de segundo.
    sn_saiu_subq = (
        select(ItemAnterior.numero_serie)
        .join(InstalacaoAnterior, InstalacaoAnterior.item_id == ItemAnterior.id)
        .where(
            InstalacaoAnterior.aeronave_id == Instalacao.aeronave_id,
            InstalacaoAnterior.slot_id == Instalacao.slot_id,
            InstalacaoAnterior.id != Instalacao.id,
            InstalacaoAnterior.data_remocao.is_not(None),
            or_(
                func.datetime(InstalacaoAnterior.removido_em) <= func.datetime(Instalacao.created_at),
                and_(
                    InstalacaoAnterior.removido_em.is_(None),
                    InstalacaoAnterior.data_remocao <= Instalacao.data_instalacao,
                ),
            ),
        )
        .order_by(
            func.coalesce(
                func.datetime(InstalacaoAnterior.removido_em), func.datetime(InstalacaoAnterior.data_remocao)
            ).desc(),
            InstalacaoAnterior.created_at.desc(),
        )
        .limit(1)
        .correlate(Instalacao)
        .scalar_subquery()
    )

    stmt_instalacao = (
        select(
            Instalacao.id,
            Instalacao.created_at,
            Aeronave.matricula,
            SlotInventario.nome_posicao,
            ItemEquipamento.numero_serie,
            sn_saiu_subq,
            Usuario.trigrama,
            _ORIGENS[CategoriaCiencia.INVENTARIO, EventoCiencia.INSTALACAO].oficina,
        )
        .join(ItemEquipamento, Instalacao.item_id == ItemEquipamento.id)
        .join(Aeronave, Instalacao.aeronave_id == Aeronave.id)
        .join(SlotInventario, Instalacao.slot_id == SlotInventario.id)
        .outerjoin(Usuario, Instalacao.usuario_id == Usuario.id)
        .where(
            _pendente(CategoriaCiencia.INVENTARIO, EventoCiencia.INSTALACAO, oficinas),
        )
        .order_by(Instalacao.created_at.desc())
        .limit(limite)
    )
    stmt_remocao = (
        select(
            Instalacao.id,
            Instalacao.removido_em,
            Aeronave.matricula,
            SlotInventario.nome_posicao,
            ItemEquipamento.numero_serie,
            Usuario.trigrama,
            _ORIGENS[CategoriaCiencia.INVENTARIO, EventoCiencia.REMOCAO].oficina,
        )
        .join(ItemEquipamento, Instalacao.item_id == ItemEquipamento.id)
        .join(Aeronave, Instalacao.aeronave_id == Aeronave.id)
        .join(SlotInventario, Instalacao.slot_id == SlotInventario.id)
        .outerjoin(Usuario, REMOVIDO_POR == Usuario.id)
        .where(
            _tem_cartao(CategoriaCiencia.INVENTARIO, EventoCiencia.REMOCAO, oficinas),
        )
        .order_by(Instalacao.removido_em.desc())
        .limit(limite)
    )

    linhas_instalacao = (await db.execute(stmt_instalacao)).all()
    linhas_remocao = (await db.execute(stmt_remocao)).all()

    itens: list[AlteracaoPendenteItem] = []
    for inst_id, data_evento, matricula, slot_nome, sn_entrou, sn_saiu, trigrama, oficina in linhas_instalacao:
        itens.append(
            AlteracaoPendenteItem(
                categoria=CategoriaCiencia.INVENTARIO,
                evento=EventoCiencia.INSTALACAO,
                registro_id=inst_id.hex,
                aeronave_matricula=matricula,
                titulo=slot_nome,
                detalhe=descrever(sn_saiu, sn_entrou),
                responsavel_trigrama=trigrama,
                oficina=oficina,
                data_evento=data_evento,
            )
        )
    for inst_id, data_evento, matricula, slot_nome, sn_saiu, trigrama, oficina in linhas_remocao:
        itens.append(
            AlteracaoPendenteItem(
                categoria=CategoriaCiencia.INVENTARIO,
                evento=EventoCiencia.REMOCAO,
                registro_id=inst_id.hex,
                aeronave_matricula=matricula,
                titulo=slot_nome,
                detalhe=descrever(sn_saiu, None),
                responsavel_trigrama=trigrama,
                oficina=oficina,
                data_evento=data_evento,
            )
        )

    itens.sort(key=lambda item: item.data_evento, reverse=True)
    return itens[:limite]


# --------------------------------------------------------------------- #
# VENCIMENTOS — execução e prorrogação
# --------------------------------------------------------------------- #

async def _pendentes_vencimentos(
    db: AsyncSession, limite: int, oficinas: tuple[str, ...]
) -> list[AlteracaoPendenteItem]:
    """Card: `[AERONAVE] [EQUIPAMENTO] [TIPO CONTROLE] [NOVO VENCIMENTO] [TRIGRAMA]`."""
    # Aeronave é indireta (esclarecimento §4): item -> instalação ativa
    # (data_remocao IS NULL) -> aeronave. Sem instalação ativa => ESTOQUE.
    aeronave_atual_subq = (
        select(Aeronave.matricula)
        .join(Instalacao, Instalacao.aeronave_id == Aeronave.id)
        .where(
            Instalacao.item_id == ItemEquipamento.id,
            Instalacao.data_remocao.is_(None),
        )
        .order_by(Instalacao.data_instalacao.desc())
        .limit(1)
        .correlate(ItemEquipamento)
        .scalar_subquery()
    )
    aeronave_ou_estoque = func.coalesce(aeronave_atual_subq, literal(ESTOQUE_LABEL))

    stmt_execucao = (
        select(
            ExecucaoVencimentoHistorico.id,
            ExecucaoVencimentoHistorico.registrado_em,
            ExecucaoVencimentoHistorico.data_vencimento_calculada,
            ExecucaoVencimentoHistorico.data_execucao,
            ExecucaoVencimentoHistorico.observacao,
            ModeloEquipamento.nome_generico,
            TipoControle.nome,
            aeronave_ou_estoque,
            Usuario.trigrama,
            _ORIGENS[CategoriaCiencia.VENCIMENTOS, EventoCiencia.EXECUCAO].oficina,
        )
        .join(ControleVencimento, ExecucaoVencimentoHistorico.controle_id == ControleVencimento.id)
        .join(ItemEquipamento, ControleVencimento.item_id == ItemEquipamento.id)
        .join(ModeloEquipamento, ItemEquipamento.modelo_id == ModeloEquipamento.id)
        .join(TipoControle, ControleVencimento.tipo_controle_id == TipoControle.id)
        .outerjoin(Usuario, ExecucaoVencimentoHistorico.executado_por_id == Usuario.id)
        .where(
            _pendente(CategoriaCiencia.VENCIMENTOS, EventoCiencia.EXECUCAO, oficinas),
        )
        .order_by(ExecucaoVencimentoHistorico.registrado_em.desc())
        .limit(limite)
    )
    stmt_prorrogacao = (
        select(
            ProrrogacaoVencimento.id,
            ProrrogacaoVencimento.created_at,
            ProrrogacaoVencimento.data_nova_vencimento,
            ModeloEquipamento.nome_generico,
            TipoControle.nome,
            aeronave_ou_estoque,
            Usuario.trigrama,
            _ORIGENS[CategoriaCiencia.VENCIMENTOS, EventoCiencia.PRORROGACAO].oficina,
        )
        .join(ControleVencimento, ProrrogacaoVencimento.controle_id == ControleVencimento.id)
        .join(ItemEquipamento, ControleVencimento.item_id == ItemEquipamento.id)
        .join(ModeloEquipamento, ItemEquipamento.modelo_id == ModeloEquipamento.id)
        .join(TipoControle, ControleVencimento.tipo_controle_id == TipoControle.id)
        .outerjoin(Usuario, ProrrogacaoVencimento.registrado_por_id == Usuario.id)
        .where(
            _pendente(CategoriaCiencia.VENCIMENTOS, EventoCiencia.PRORROGACAO, oficinas),
        )
        .order_by(ProrrogacaoVencimento.created_at.desc())
        .limit(limite)
    )

    linhas_execucao = (await db.execute(stmt_execucao)).all()
    linhas_prorrogacao = (await db.execute(stmt_prorrogacao)).all()

    itens: list[AlteracaoPendenteItem] = []
    for reg_id, data_evento, nova_data, executado_em, motivo, equipamento, tipo_controle, matricula, trigrama, oficina in linhas_execucao:
        detalhe = f"Novo vencimento: {nova_data:%d/%m/%Y}"
        if motivo:
            detalhe += f". Executado em {executado_em:%d/%m/%Y}: {motivo}"
        itens.append(
            AlteracaoPendenteItem(
                categoria=CategoriaCiencia.VENCIMENTOS,
                evento=EventoCiencia.EXECUCAO,
                registro_id=reg_id.hex,
                aeronave_matricula=matricula,
                titulo=f"{equipamento} ({tipo_controle})",
                detalhe=detalhe,
                responsavel_trigrama=trigrama,
                oficina=oficina,
                data_evento=data_evento,
            )
        )
    for reg_id, data_evento, nova_data, equipamento, tipo_controle, matricula, trigrama, oficina in linhas_prorrogacao:
        itens.append(
            AlteracaoPendenteItem(
                categoria=CategoriaCiencia.VENCIMENTOS,
                evento=EventoCiencia.PRORROGACAO,
                registro_id=reg_id.hex,
                aeronave_matricula=matricula,
                titulo=f"{equipamento} ({tipo_controle})",
                detalhe=f"Prorrogado até: {nova_data:%d/%m/%Y}",
                responsavel_trigrama=trigrama,
                oficina=oficina,
                data_evento=data_evento,
            )
        )

    itens.sort(key=lambda item: item.data_evento, reverse=True)
    return itens[:limite]


# --------------------------------------------------------------------- #
# Agregador
# --------------------------------------------------------------------- #

async def _contar_pendentes(
    db: AsyncSession, categoria: CategoriaCiencia, oficinas: tuple[str, ...], ate: datetime | None = None
) -> int:
    """Quantos cartões a categoria tem, contando os que não cabem na tela."""
    total = 0
    for (cat, evento), origem in _ORIGENS.items():
        if cat == categoria:
            stmt = select(func.count(origem.id)).where(_tem_cartao(cat, evento, oficinas))
            if ate:
                stmt = stmt.where(origem.data <= ate)
            total += (await db.execute(stmt)).scalar_one()
    return total


async def listar_pendentes(db: AsyncSession, escopo: Escopo) -> ListaPendentesResponse:
    """RN-ENC-01/02: agrega as 4 categorias, só das oficinas visíveis. A tela pede uma oficina por vez. Mostra até 100 itens de cada uma e
    informa sempre o total real. As consultas usam a mesma `AsyncSession`:
    rodam em sequência (uma `AsyncSession` não é segura para uso concorrente)."""
    consultado_em = agora_utc()
    oficinas = escopo.visiveis(Janela.CIENCIA)
    buscas = {
        CategoriaCiencia.PANES: _pendentes_panes,
        CategoriaCiencia.INSPECAO: _pendentes_inspecao,
        CategoriaCiencia.INVENTARIO: _pendentes_inventario,
        CategoriaCiencia.VENCIMENTOS: _pendentes_vencimentos,
    }
    itens = {cat: await buscar(db, LIMITE_POR_CATEGORIA, oficinas) for cat, buscar in buscas.items()}
    totais = {
        cat: len(lista) if len(lista) < LIMITE_POR_CATEGORIA else await _contar_pendentes(db, cat, oficinas)
        for cat, lista in itens.items()
    }
    return ListaPendentesResponse(
        total=sum(totais.values()),
        totais_por_categoria=totais,
        itens_por_categoria=itens,
        consultado_em=consultado_em,
    )


# --------------------------------------------------------------------- #
# Ciência — única escrita do módulo
# --------------------------------------------------------------------- #

async def registrar_ciencias(
    db: AsyncSession, chaves: Iterable[Chave], usuario_id: uuid.UUID,
    anotacoes: Mapping[Chave, Anotacao] | None = None,
) -> list[uuid.UUID]:
    """Grava uma ciência por chave, sem conferir de quem é o registro: isso fica com quem
    chama (a rota ou a carga inicial). Quem já tem ciência fica como está, mesmo
    que outra pessoa a registre no mesmo instante."""
    agora = agora_utc()
    linhas = []
    for chave in chaves:
        categoria, evento, registro_id = chave
        motivo, observacao = (anotacoes or {}).get(chave, (None, None))
        linhas.append({
            "id": uuid.uuid4(), "categoria": categoria.value, "evento": evento.value,
            "registro_id": registro_id, "usuario_id": usuario_id, "dado_em": agora,
            "motivo": motivo, "observacao": observacao,
        })
    tabela = EncarregadoCiencia.__table__
    for i in range(0, len(linhas), TAMANHO_LOTE):
        await db.execute(sqlite_insert(tabela).on_conflict_do_nothing(), linhas[i:i + TAMANHO_LOTE])
    return [linha["id"] for linha in linhas]


async def dar_ciencia(
    db: AsyncSession, dados: DarCienciaRequest, usuario_id: uuid.UUID, escopo: Escopo
) -> CienciaOut:
    """RN-ENC-03: idempotente — repetir para o mesmo (categoria, evento,
    registro_id) devolve o registro já existente em vez de 409. Na instalação feita em
    uma troca, vale também para a peça que saiu, com o mesmo motivo e observação.

    Raises:
        ConflitoNegocioError: o evento não existe nessa categoria, ou a alteração já tinha
            ciência e o motivo ou a observação enviados se perderiam.
        EntidadeNaoEncontradaError: a alteração não existe ou deixou de valer
            (por exemplo, a pane foi excluída), ou é de oficina que a pessoa não vê.
        PermissaoNegadaError: a pessoa só consulta a Ciência da oficina.
    """
    origem = _ORIGENS.get((dados.categoria, dados.evento))
    if origem is None:
        raise domain_exc.ConflitoNegocioError("Este tipo de alteração não existe nessa categoria.")

    oficina = await _oficina_do_registro(db, dados.categoria, dados.evento, dados.registro_id)
    escopo.exigir_atuacao(Janela.CIENCIA, [oficina], FORA_DA_LISTA)

    stmt = (
        select(EncarregadoCiencia)
        .where(
            EncarregadoCiencia.categoria == dados.categoria.value,
            EncarregadoCiencia.evento == dados.evento.value,
            EncarregadoCiencia.registro_id == dados.registro_id,
        )
        .options(selectinload(EncarregadoCiencia.usuario))
    )
    chave = (dados.categoria, dados.evento, dados.registro_id)
    chaves = [chave, *(await _remocoes_das_trocas(db, [chave])).values()]
    anotacao = (dados.motivo.value if dados.motivo else None, dados.observacao)
    ciencia = (await db.execute(stmt)).scalar_one_or_none()
    if ciencia is None:
        existe = select(origem.id).where(
            origem.id == uuid.UUID(hex=dados.registro_id), _pendente(dados.categoria, dados.evento, (oficina,))
        )
        if (await db.execute(existe)).first() is None:
            raise domain_exc.EntidadeNaoEncontradaError(FORA_DA_LISTA)
        await registrar_ciencias(db, chaves, usuario_id, dict.fromkeys(chaves, anotacao))
        ciencia = (await db.execute(stmt)).scalar_one()
    if any(anotacao) and anotacao != (ciencia.motivo, ciencia.observacao):
        raise domain_exc.ConflitoNegocioError(JA_TEM_CIENCIA)

    # `dado_em` igual: a peça que saiu pode ter recebido ciência antes, de outra pessoa.
    ids = await db.scalars(
        select(EncarregadoCiencia.id).where(
            EncarregadoCiencia.categoria == dados.categoria.value,
            or_(*(
                and_(EncarregadoCiencia.evento == evento.value, EncarregadoCiencia.registro_id == registro_id)
                for _, evento, registro_id in chaves
            )),
            EncarregadoCiencia.dado_em == ciencia.dado_em,
        )
    )
    return CienciaOut(
        id=ciencia.id,
        categoria=CategoriaCiencia(ciencia.categoria),
        evento=EventoCiencia(ciencia.evento),
        registro_id=ciencia.registro_id,
        usuario_trigrama=ciencia.usuario.trigrama if ciencia.usuario else None,
        dado_em=ciencia.dado_em,
        motivo=ciencia.motivo,
        observacao=ciencia.observacao,
        ids=list(ids),
    )


async def dar_ciencia_em_lote(
    db: AsyncSession, dados: DarCienciaEmLoteRequest, usuario_id: uuid.UUID, escopo: Escopo
) -> CienciaEmLoteOut:
    """Dá ciência em tudo o que está pendente numa categoria de uma oficina, inclusive no
    que passa dos 100 itens exibidos. Nunca em duas oficinas de uma vez. O que foi registrado depois de `ate`, o
    momento em que a tela foi carregada, continua na lista. O que já estava escrito nos cartões vai junto.

    Raises:
        ConflitoNegocioError: uma das alterações escritas já saiu da lista. Nada é gravado.
    """
    oficina = escopo.oficina_do_registro(dados.oficina)
    ate = dados.ate.astimezone(timezone.utc)
    chaves = []
    for (categoria, evento), origem in _ORIGENS.items():
        if categoria == dados.categoria:
            ids = await db.execute(select(origem.id).where(_pendente(categoria, evento, (oficina,)), origem.data <= ate))
            chaves += [(categoria, evento, registro_id.hex) for registro_id in ids.scalars()]

    anotacoes = {
        (dados.categoria, a.evento, a.registro_id): (a.motivo.value if a.motivo else None, a.observacao)
        for a in dados.anotacoes
    }
    if not anotacoes.keys() <= set(chaves):
        raise domain_exc.ConflitoNegocioError(JA_TEM_CIENCIA)
    for entrou, saiu in (await _remocoes_das_trocas(db, anotacoes)).items():
        anotacoes[saiu] = anotacoes[entrou]

    itens = await _contar_pendentes(db, dados.categoria, (oficina,), ate)
    return CienciaEmLoteOut(ids=await registrar_ciencias(db, chaves, usuario_id, anotacoes), itens=itens)


async def desfazer_ciencia(db: AsyncSession, ciencia_id: uuid.UUID, escopo: Escopo) -> None:
    """RN-ENC-04: o item volta a aparecer como pendente."""
    ciencia = await db.get(EncarregadoCiencia, ciencia_id)
    if not ciencia:
        raise domain_exc.EntidadeNaoEncontradaError(CIENCIA_NAO_ENCONTRADA)
    oficina = await _oficina_do_registro(
        db, CategoriaCiencia(ciencia.categoria), EventoCiencia(ciencia.evento), ciencia.registro_id
    )
    escopo.exigir_atuacao(Janela.CIENCIA, [oficina], CIENCIA_NAO_ENCONTRADA)
    await db.delete(ciencia)
    await db.flush()


async def desfazer_ciencias(db: AsyncSession, ids: list[uuid.UUID], escopo: Escopo) -> None:
    """Desfaz um lote. A que já foi desfeita e a de oficina em que a pessoa não atua são ignoradas."""
    das_oficinas = or_(*(
        and_(
            EncarregadoCiencia.categoria == categoria.value,
            EncarregadoCiencia.evento == evento.value,
            EncarregadoCiencia.registro_id.in_(
                select(cast(origem.id, String)).where(origem.oficina.in_(escopo.atua))
            ),
        )
        for (categoria, evento), origem in _ORIGENS.items()
    ))
    for i in range(0, len(ids), TAMANHO_LOTE):
        await db.execute(
            delete(EncarregadoCiencia)
            .where(EncarregadoCiencia.id.in_(ids[i:i + TAMANHO_LOTE]), das_oficinas)
            .execution_options(synchronize_session=False)
        )
