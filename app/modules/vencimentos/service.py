"""
app/modules/vencimentos/service.py
Camada de serviço para a inteligência temporal de manutenções e vencimentos.
"""

import logging
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
from sqlalchemy import select, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, selectinload

from app.modules.aeronaves.models import Aeronave
from app.modules.equipamentos.models import ModeloEquipamento, ItemEquipamento, Instalacao, SlotInventario
from app.modules.equipamentos.oficina import modelos_de
from app.modules.vencimentos.models import (
    TipoControle,
    EquipamentoControle,
    ControleVencimento,
    ProrrogacaoVencimento,
    ExecucaoVencimentoHistorico,
)
from app.modules.vencimentos.schemas import (
    TipoControleCreate, TipoControleUpdate,
    ProrrogacaoVencimentoCreate,
)
from app.shared.core import exceptions as domain_exc
from app.shared.core.enums import Janela, StatusVencimento, StatusAeronave
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import hoje_local

logger = logging.getLogger(__name__)


# Antecedência do aviso "a vencer". A do controle vem de `TipoControle.dias_aviso`. A
# prorrogação costuma ser de 30 dias; uma semana é o prazo para pedir outra (decisão
# do responsável, LC-02).
DIAS_AVISO_PRORROGACAO = 7

NAO_ENCONTRADO = "Vencimento não encontrado."


def calcular_status_vencimento(
    data_vencimento: date | None, hoje: date | None = None, *, dias_aviso: int, prorrogado_ate: date | None = None
) -> str:
    """Deriva o status do controle a partir das datas.

    A coluna `ControleVencimento.status` persiste apenas o último valor
    conhecido e não acompanha a passagem do tempo. Todo ponto de leitura
    (matriz, Dashboard, PDFs, Calendário) deve usar esta função, em vez de
    confiar no valor gravado.

    Args:
        dias_aviso: Antecedência do tipo de controle, em dias.
        prorrogado_ate: Prazo da prorrogação ativa, que substitui o original.
    """
    if hoje is None:
        hoje = hoje_local()
    if prorrogado_ate is not None:
        if prorrogado_ate < hoje:
            return StatusVencimento.VENCIDO.value
        if (prorrogado_ate - hoje).days <= DIAS_AVISO_PRORROGACAO:
            return StatusVencimento.VENCENDO.value
        return StatusVencimento.PRORROGADO.value
    if data_vencimento is None:
        return StatusVencimento.VENCIDO.value
    if data_vencimento < hoje:
        return StatusVencimento.VENCIDO.value
    if (data_vencimento - hoje).days <= dias_aviso:
        return StatusVencimento.VENCENDO.value
    return StatusVencimento.OK.value


def prazo_prorrogado(controle: ControleVencimento) -> date | None:
    """Prazo da prorrogação ativa do controle. Exige `prorrogacoes` carregadas."""
    return next((p.data_nova_vencimento for p in controle.prorrogacoes if p.ativo), None)


@dataclass(frozen=True)
class SituacaoVencimento:
    """Um controle exigido em uma posição ocupada, com o prazo que está valendo."""
    aeronave_id: uuid.UUID
    matricula: str
    posicao: str
    controle: str
    prazo: date | None
    prorrogado: bool
    status: str
    oficina: str


async def listar_situacoes(db: AsyncSession, oficinas: Iterable[str] | None) -> list[SituacaoVencimento]:
    """Situação dos controles instalados das oficinas, com o mesmo recorte da matriz:
    aeronaves não inativas, posições ativas e os controles que o P/N da posição
    exige. Controle exigido que o item não tem conta como vencido.
    """
    consulta = (
        select(
            Aeronave.id, Aeronave.matricula, SlotInventario.nome_posicao, TipoControle.nome,
            TipoControle.dias_aviso, ModeloEquipamento.oficina,
            ControleVencimento.data_vencimento, ProrrogacaoVencimento.data_nova_vencimento,
        )
        .select_from(Instalacao)
        .join(Aeronave, Aeronave.id == Instalacao.aeronave_id)
        .join(SlotInventario, SlotInventario.id == Instalacao.slot_id)
        .join(ModeloEquipamento, ModeloEquipamento.id == SlotInventario.modelo_id)
        .join(EquipamentoControle, EquipamentoControle.modelo_id == SlotInventario.modelo_id)
        .join(TipoControle, TipoControle.id == EquipamentoControle.tipo_controle_id)
        .outerjoin(ControleVencimento, and_(
            ControleVencimento.item_id == Instalacao.item_id,
            ControleVencimento.tipo_controle_id == TipoControle.id,
        ))
        .outerjoin(ProrrogacaoVencimento, and_(
            ProrrogacaoVencimento.controle_id == ControleVencimento.id,
            ProrrogacaoVencimento.ativo.is_(True),
        ))
        .where(
            Instalacao.data_remocao.is_(None),
            SlotInventario.ativo.is_(True),
            Aeronave.status != StatusAeronave.INATIVA,
        )
        .order_by(Aeronave.matricula, SlotInventario.nome_posicao, TipoControle.nome)
    )
    if oficinas is not None:
        consulta = consulta.where(ModeloEquipamento.oficina.in_(tuple(oficinas)))
    hoje = hoje_local()
    return [
        SituacaoVencimento(
            aeronave_id=aeronave_id, matricula=matricula, posicao=posicao, controle=controle,
            prazo=prorrogado_ate or data_vencimento,
            prorrogado=prorrogado_ate is not None,
            status=calcular_status_vencimento(
                data_vencimento, hoje, dias_aviso=dias_aviso, prorrogado_ate=prorrogado_ate
            ),
            oficina=oficina,
        )
        for aeronave_id, matricula, posicao, controle, dias_aviso, oficina, data_vencimento, prorrogado_ate
        in await db.execute(consulta)
    ]


async def listar_tipos_controle(db: AsyncSession) -> list[TipoControle]:
    result = await db.execute(select(TipoControle).order_by(TipoControle.nome))
    return list(result.scalars().all())

async def criar_tipo_controle(db: AsyncSession, dados: TipoControleCreate) -> TipoControle:
    existing = await db.execute(select(TipoControle).where(TipoControle.nome == dados.nome))
    if existing.scalar_one_or_none():
        raise domain_exc.ConflitoNegocioError(f"Tipo de controle '{dados.nome}' já existe.")
    tipo = TipoControle(nome=dados.nome, descricao=dados.descricao, dias_aviso=dados.dias_aviso)
    try:
        # SAVEPOINT: em caso de criação concorrente com o mesmo nome, desfaz
        # apenas este insert e mantém a transação da requisição utilizável.
        async with db.begin_nested():
            db.add(tipo)
            await db.flush()
    except IntegrityError as exc:
        logger.warning("Conflito de UNIQUE ao criar tipo de controle %s: %s", dados.nome, exc.orig)
        raise domain_exc.ConflitoNegocioError(f"Tipo de controle '{dados.nome}' já existe.") from exc
    return tipo

async def atualizar_tipo_controle(db: AsyncSession, tipo_id: uuid.UUID, dados: TipoControleUpdate) -> TipoControle:
    result = await db.execute(select(TipoControle).where(TipoControle.id == tipo_id))
    tipo = result.scalar_one_or_none()
    if not tipo:
        raise domain_exc.EntidadeNaoEncontradaError("Tipo de controle não encontrado.")
    if dados.nome is not None:
        novo_nome = dados.nome
        dup = await db.execute(
            select(TipoControle).where(TipoControle.nome == novo_nome, TipoControle.id != tipo_id)
        )
        if dup.scalar_one_or_none():
            raise domain_exc.ConflitoNegocioError(f"Já existe um tipo de controle com o código '{novo_nome}'.")
        tipo.nome = novo_nome
    if dados.descricao is not None:
        tipo.descricao = dados.descricao
    if dados.dias_aviso is not None:
        tipo.dias_aviso = dados.dias_aviso
    try:
        async with db.begin_nested():
            await db.flush()
    except IntegrityError as exc:
        logger.warning("Conflito de UNIQUE ao atualizar tipo de controle %s: %s", tipo_id, exc.orig)
        raise domain_exc.ConflitoNegocioError(f"Já existe um tipo de controle com o código '{dados.nome}'.") from exc
    return tipo

async def associar_controle_a_equipamento(
    db: AsyncSession, modelo_id: uuid.UUID, tipo_controle_id: uuid.UUID, periodicidade: int,
    usuario_id: uuid.UUID | None = None,
) -> EquipamentoControle:
    if not await db.get(ModeloEquipamento, modelo_id):
        raise domain_exc.EntidadeNaoEncontradaError(f"Modelo de equipamento {modelo_id} não encontrado.")
    if not await db.get(TipoControle, tipo_controle_id):
        raise domain_exc.EntidadeNaoEncontradaError(f"Tipo de controle {tipo_controle_id} não encontrado.")

    res = await db.execute(
        select(EquipamentoControle).where(
            EquipamentoControle.modelo_id == modelo_id,
            EquipamentoControle.tipo_controle_id == tipo_controle_id
        )
    )
    existing = res.scalar_one_or_none()
    if existing:
        old_periodicidade = existing.periodicidade_meses
        existing.periodicidade_meses = periodicidade
        existing.alterado_por_id = usuario_id

        # Se a periodicidade mudou, recalcular vencimentos dos itens que já tenham sido executados
        if old_periodicidade != periodicidade:
            res_vencs = await db.execute(
                select(ControleVencimento)
                .where(
                    ControleVencimento.tipo_controle_id == tipo_controle_id,
                    ControleVencimento.item_id.in_(
                        select(ItemEquipamento.id).where(ItemEquipamento.modelo_id == modelo_id)
                    ),
                    ControleVencimento.data_ultima_exec.is_not(None)
                )
            )
            vencs_to_fix = res_vencs.scalars().all()
            for v in vencs_to_fix:
                v.data_vencimento = v.data_ultima_exec + relativedelta(months=periodicidade)
                # status é derivado em tempo de leitura por calcular_status_vencimento()

        await db.flush()
        return existing

    assoc = EquipamentoControle(
        id=uuid.uuid4(),
        modelo_id=modelo_id,
        tipo_controle_id=tipo_controle_id,
        periodicidade_meses=periodicidade,
        alterado_por_id=usuario_id,
    )
    try:
        async with db.begin_nested():
            db.add(assoc)
            await db.flush()
    except IntegrityError as exc:
        logger.warning(
            "Conflito de UNIQUE ao associar controle %s ao modelo %s: %s",
            tipo_controle_id, modelo_id, exc.orig,
        )
        raise domain_exc.ConflitoNegocioError(
            "Este tipo de controle já está associado a este equipamento."
        ) from exc

    res_itens = await db.execute(select(ItemEquipamento.id).where(ItemEquipamento.modelo_id == modelo_id))
    item_ids = set(res_itens.scalars().all())

    res_existentes = await db.execute(
        select(ControleVencimento.item_id).where(
            ControleVencimento.tipo_controle_id == tipo_controle_id,
            ControleVencimento.item_id.in_(item_ids),
        )
    )
    item_ids_com_controle = set(res_existentes.scalars().all())

    for item_id in item_ids - item_ids_com_controle:
        db.add(
            ControleVencimento(
                id=uuid.uuid4(),
                item_id=item_id,
                tipo_controle_id=tipo_controle_id,
                status=StatusVencimento.VENCIDO.value,
            )
        )

    await db.flush()
    return assoc

async def criar_controles_para_item(
    db: AsyncSession, item_id: uuid.UUID, modelo_id: uuid.UUID
) -> int:
    """Cria os controles de vencimento herdados do template do PN.

    Ponto de entrada público para outros módulos (ex.: equipamentos) — evita que
    eles conheçam regras internas deste domínio, como o status inicial dos
    controles. Todo controle nasce VENCIDO: não há execução registrada para um
    item recém-cadastrado.

    Args:
        item_id: Item físico (S/N) recém-criado.
        modelo_id: PN cujos `EquipamentoControle` servem de template.

    Returns:
        Quantidade de controles criados.
    """
    res = await db.execute(
        select(EquipamentoControle.tipo_controle_id).where(
            EquipamentoControle.modelo_id == modelo_id
        )
    )
    tipos_controle = list(res.scalars().all())

    for tipo_controle_id in tipos_controle:
        db.add(
            ControleVencimento(
                id=uuid.uuid4(),
                item_id=item_id,
                tipo_controle_id=tipo_controle_id,
                status=StatusVencimento.VENCIDO.value,
            )
        )

    if tipos_controle:
        await db.flush()
    return len(tipos_controle)


async def listar_equipamento_controles(db: AsyncSession, escopo: Escopo) -> list[EquipamentoControle]:
    result = await db.execute(
        select(EquipamentoControle)
        .join(EquipamentoControle.modelo)
        .join(EquipamentoControle.tipo_controle)
        .where(ModeloEquipamento.oficina.in_(escopo.visiveis(Janela.VENCIMENTOS)))
        .options(contains_eager(EquipamentoControle.modelo), contains_eager(EquipamentoControle.tipo_controle))
        .order_by(ModeloEquipamento.part_number, TipoControle.nome)
    )
    return list(result.scalars().all())

async def remover_controle_de_equipamento(
    db: AsyncSession, modelo_id: uuid.UUID, tipo_controle_id: uuid.UUID
) -> None:
    result = await db.execute(
        select(EquipamentoControle).where(
            EquipamentoControle.modelo_id == modelo_id,
            EquipamentoControle.tipo_controle_id == tipo_controle_id
        )
    )
    assoc = result.scalar_one_or_none()
    if not assoc:
        raise domain_exc.EntidadeNaoEncontradaError("Regra de periodicidade não encontrada.")

    # Bloqueia a remoção da regra enquanto existirem ControleVencimento
    # dependentes: como não há CASCADE entre ControleVencimento e
    # EquipamentoControle, apagar a regra deixaria esses vencimentos "zumbis"
    # — visíveis na matriz, marchando para VENCIDO, e sem como dar baixa
    # (registrar_execucao passaria a falhar sempre, pois a regra de
    # periodicidade não existiria mais). Achado adicional (ALTA) de
    # docs/backlog/revisor/achados_vencimentos.md.
    res_vencs = await db.execute(
        select(ControleVencimento.id).where(
            ControleVencimento.tipo_controle_id == tipo_controle_id,
            ControleVencimento.item_id.in_(
                select(ItemEquipamento.id).where(ItemEquipamento.modelo_id == modelo_id)
            ),
        ).limit(1)
    )
    if res_vencs.first():
        raise domain_exc.ConflitoNegocioError(
            "Não é possível remover: existem vencimentos registrados para este controle "
            "neste equipamento. Remova ou migre os vencimentos antes de excluir a regra."
        )

    await db.delete(assoc)
    await db.flush()

async def _abrir_para_alterar(db: AsyncSession, vencimento_id: uuid.UUID, escopo: Escopo) -> ControleVencimento:
    """Controle com item, P/N e tipo. A oficina é a do P/N.

    Raises:
        EntidadeNaoEncontradaError: controle inexistente ou de oficina que a pessoa não vê.
        PermissaoNegadaError: a pessoa só consulta a oficina do controle.
    """
    vencimento = await db.scalar(
        select(ControleVencimento)
        .where(ControleVencimento.id == vencimento_id)
        .options(
            selectinload(ControleVencimento.item).selectinload(ItemEquipamento.modelo),
            selectinload(ControleVencimento.tipo_controle),
        )
    )
    escopo.exigir_atuacao(
        Janela.VENCIMENTOS, [vencimento and vencimento.item.modelo.oficina], NAO_ENCONTRADO
    )
    return vencimento


async def _desativar_prorrogacoes_ativas(db: AsyncSession, vencimento: ControleVencimento) -> None:
    """Desativa toda prorrogação ativa do controle e sincroniza o cache da sessão.

    Usado por `registrar_execucao`, `prorrogar_vencimento` e `cancelar_prorrogacao`
    (Bug 147: sem o `db.expire`, a coleção `vencimento.prorrogacoes` em memória
    fica desatualizada após o UPDATE via SQL puro).
    """
    await db.execute(
        ProrrogacaoVencimento.__table__.update()
        .where(
            and_(
                ProrrogacaoVencimento.controle_id == vencimento.id,
                ProrrogacaoVencimento.ativo.is_(True)
            )
        )
        .values(ativo=False)
    )
    db.expire(vencimento, ["prorrogacoes"])

async def registrar_execucao(
    db: AsyncSession, vencimento_id: uuid.UUID, data_exec: date, usuario_id: uuid.UUID, escopo: Escopo,
    observacao: str | None = None, *, confirmar_retroativa: bool = False,
) -> ControleVencimento:
    """Dá baixa no controle e recalcula o vencimento a partir da data informada.

    Data anterior à última execução é aceita com `confirmar_retroativa` e o
    motivo em `observacao` (LC-111): o prazo da bateria do ELT, por exemplo,
    conta da fabricação, e não da instalação.
    """
    vencimento = await _abrir_para_alterar(db, vencimento_id, escopo)

    if vencimento.data_ultima_exec and data_exec < vencimento.data_ultima_exec:
        if not (confirmar_retroativa and observacao):
            raise domain_exc.ConflitoNegocioError(
                f"A data informada ({data_exec:%d/%m/%Y}) é anterior à última execução "
                f"({vencimento.data_ultima_exec:%d/%m/%Y}). Para usá-la, confirme e informe o "
                "motivo na tela Vencimentos."
            )

    res_regra = await db.execute(
        select(EquipamentoControle).where(
            EquipamentoControle.modelo_id == vencimento.item.modelo_id,
            EquipamentoControle.tipo_controle_id == vencimento.tipo_controle_id
        )
    )
    regra = res_regra.scalar_one_or_none()

    if not regra:
        raise domain_exc.EntidadeNaoEncontradaError(
            f"Regra de periodicidade não encontrada para o modelo {vencimento.item.modelo_id}. "
            "Configure o controle para este equipamento antes de registrar a execução."
        )

    periodicidade = regra.periodicidade_meses
    nova_data_vencimento = data_exec + relativedelta(months=periodicidade)

    vencimento.data_ultima_exec = data_exec
    vencimento.data_vencimento = nova_data_vencimento
    vencimento.executado_por_id = usuario_id

    await _desativar_prorrogacoes_ativas(db, vencimento)

    # Status exibido na leitura é sempre derivado por calcular_status_vencimento
    # (matriz, listagem por item); a coluna persistida é só o último valor
    # conhecido no momento desta execução.
    vencimento.status = calcular_status_vencimento(
        nova_data_vencimento, dias_aviso=vencimento.tipo_controle.dias_aviso
    )

    # Registro imutável da execução (achado adicional de achados_vencimentos.md:
    # sem isto, cada execução sobrescreve a anterior sem deixar rastro de quem
    # fez o quê e quando — inaceitável para manutenção de aeronave).
    db.add(ExecucaoVencimentoHistorico(
        id=uuid.uuid4(),
        controle_id=vencimento.id,
        data_execucao=data_exec,
        data_vencimento_calculada=nova_data_vencimento,
        periodicidade_meses=periodicidade,
        executado_por_id=usuario_id,
        observacao=observacao,
    ))

    await db.flush()
    return vencimento

def _controles_permitidos(escopo: Escopo):
    """Subconsulta com os controles que a pessoa pode ver, com o seletor em qualquer posição."""
    return (
        select(ControleVencimento.id)
        .join(ItemEquipamento, ItemEquipamento.id == ControleVencimento.item_id)
        .where(ItemEquipamento.modelo_id.in_(modelos_de(escopo.permitidas(Janela.VENCIMENTOS))))
    )

async def listar_historico_execucao(
    db: AsyncSession, vencimento_id: uuid.UUID, escopo: Escopo
) -> list[ExecucaoVencimentoHistorico]:
    """Execuções do controle. Controle de outra oficina responde como o que não existe: lista vazia."""
    result = await db.execute(
        select(ExecucaoVencimentoHistorico)
        .where(
            ExecucaoVencimentoHistorico.controle_id == vencimento_id,
            ExecucaoVencimentoHistorico.controle_id.in_(_controles_permitidos(escopo)),
        )
        .order_by(ExecucaoVencimentoHistorico.registrado_em.desc())
    )
    return list(result.scalars().all())

async def listar_vencimentos_por_item(
    db: AsyncSession, item_id: uuid.UUID, escopo: Escopo
) -> list[ControleVencimento]:
    """Controles do item. Item de outra oficina responde como o que não existe: lista vazia."""
    result = await db.execute(
        select(ControleVencimento)
        .where(ControleVencimento.item_id == item_id, ControleVencimento.id.in_(_controles_permitidos(escopo)))
        .options(
            selectinload(ControleVencimento.tipo_controle),
            selectinload(ControleVencimento.prorrogacoes),
        )
    )
    return list(result.scalars().all())

async def montar_matriz_vencimentos(
    db: AsyncSession, escopo: Escopo, aeronave_id: uuid.UUID | None = None
) -> dict:
    """Matriz das oficinas que a pessoa vê, incluindo a situação de cada aeronave."""
    res_modelos = await db.execute(
        select(ModeloEquipamento)
        .join(EquipamentoControle, EquipamentoControle.modelo_id == ModeloEquipamento.id)
        .where(ModeloEquipamento.oficina.in_(escopo.visiveis(Janela.VENCIMENTOS)))
        .options(
            selectinload(ModeloEquipamento.controles_template)
            .selectinload(EquipamentoControle.tipo_controle)
        )
        .order_by(ModeloEquipamento.nome_generico)
        .distinct()
    )
    modelos = list(res_modelos.scalars().unique().all())

    if not modelos:
        return {"cabecalho": {}, "aeronaves": []}

    cabecalho: dict[str, list[str]] = {}
    modelo_map: dict[uuid.UUID, ModeloEquipamento] = {}
    for modelo in modelos:
        # P/Ns diferentes podem ter o mesmo nome genérico: soma os controles.
        colunas = cabecalho.setdefault(modelo.nome_generico, [])
        colunas += [
            c.tipo_controle.nome for c in modelo.controles_template if c.tipo_controle.nome not in colunas
        ]
        modelo_map[modelo.id] = modelo

    # Slots físicos (não PNs): cada posição (ex.: CMFD1..CMFD4) vira sua
    # própria linha na matriz, mesmo quando compartilha PN com outro slot da
    # mesma aeronave — ver BUG-01 em docs/backlog/revisor/achados_vencimentos.md.
    # Restrito a slots cujo PN tem ao menos uma regra de periodicidade
    # cadastrada: `SlotInventario` não é vinculado a tipo de aeronave, então
    # remover esse filtro faria toda aeronave da frota mostrar todo slot já
    # configurado no sistema, independente de compatibilidade — mudança de
    # comportamento maior do que o escopo deste achado, avaliada e não adotada
    # (ver nota em achados_vencimentos.md).
    res_slots = await db.execute(
        select(SlotInventario)
        .where(SlotInventario.modelo_id.in_(modelo_map.keys()), SlotInventario.ativo.is_(True))
        .order_by(SlotInventario.sistema, SlotInventario.nome_posicao)
    )
    slots = list(res_slots.scalars().all())

    if not slots:
        return {"cabecalho": cabecalho, "aeronaves": []}

    q_acft = select(Aeronave).where(Aeronave.status != StatusAeronave.INATIVA)
    if aeronave_id is not None:
        q_acft = q_acft.where(Aeronave.id == aeronave_id)
    q_acft = q_acft.order_by(Aeronave.matricula)
    res_acft = await db.execute(q_acft)
    aeronaves = res_acft.scalars().all()

    if not aeronaves:
        return {"cabecalho": cabecalho, "aeronaves": []}

    aeronave_ids = [a.id for a in aeronaves]
    slot_ids = [s.id for s in slots]
    res_inst = await db.execute(
        select(Instalacao)
        .options(
            selectinload(Instalacao.item)
            .selectinload(ItemEquipamento.controles_vencimento).options(
                selectinload(ControleVencimento.tipo_controle),
                selectinload(ControleVencimento.prorrogacoes),
                selectinload(ControleVencimento.executado_por)
            ),
        )
        .where(
            Instalacao.aeronave_id.in_(aeronave_ids),
            Instalacao.slot_id.in_(slot_ids),
            Instalacao.data_remocao.is_(None),
        )
        # Determinístico mesmo se a invariante "uma instalação ativa por
        # slot" for violada por uma corrida (RISCO-05 de achados_equipamentos.md,
        # ainda sem constraint no banco): ASC + last-write-wins no dict abaixo
        # faz a mais recente prevalecer, em vez de depender da ordem
        # arbitrária de retorno do banco.
        .order_by(Instalacao.data_instalacao.asc())
    )
    instalacoes = res_inst.scalars().all()

    # Chave (aeronave_id, slot_id): um slot só pode ter uma instalação ativa
    # por vez (RISCO-05 de achados_equipamentos.md cobre a corrida disso).
    inst_map: dict[uuid.UUID, dict[uuid.UUID, Instalacao]] = {}
    for inst in instalacoes:
        if inst.aeronave_id not in inst_map:
            inst_map[inst.aeronave_id] = {}
        inst_map[inst.aeronave_id][inst.slot_id] = inst

    hoje = hoje_local()
    aeronaves_out = []
    for aeronave in aeronaves:
        acft_inst = inst_map.get(aeronave.id, {})
        slots_out = []

        has_desinstalado = False
        has_vencido = False
        has_vencendo = False

        for slot in slots:
            modelo = modelo_map[slot.modelo_id]
            inst = acft_inst.get(slot.id)
            item = inst.item if inst else None

            venc_map: dict[str, ControleVencimento] = {}
            if item:
                for venc in item.controles_vencimento:
                    venc_map[venc.tipo_controle.nome] = venc

            controles_out = []
            for ctrl in modelo.controles_template:
                tipo_nome = ctrl.tipo_controle.nome
                venc = venc_map.get(tipo_nome)
                
                prorrogacao = next((p for p in venc.prorrogacoes if p.ativo), None) if venc else None
                data_nova = prorrogacao.data_nova_vencimento if prorrogacao else None

                if not item:
                    status_final = "DESINSTALADO"
                else:
                    status_final = calcular_status_vencimento(
                        venc.data_vencimento if venc else None, hoje,
                        dias_aviso=ctrl.tipo_controle.dias_aviso, prorrogado_ate=data_nova,
                    )

                if status_final == "VENCIDO":
                    has_vencido = True
                elif status_final == "DESINSTALADO":
                    has_desinstalado = True
                elif status_final == "VENCENDO":
                    has_vencendo = True

                controles_out.append({
                    "vencimento_id": str(venc.id) if venc else None,
                    "tipo_controle_nome": tipo_nome,
                    "periodicidade_meses": ctrl.periodicidade_meses,
                    "data_ultima_exec": venc.data_ultima_exec.isoformat() if venc and venc.data_ultima_exec else None,
                    "executado_por_trigrama": venc.executado_por.trigrama if venc and venc.executado_por else None,
                    "data_vencimento": venc.data_vencimento.isoformat() if venc and venc.data_vencimento else None,
                    "status": status_final,
                    "prorrogado": prorrogacao is not None,
                    "data_nova_vencimento": data_nova.isoformat() if data_nova else None,
                    "numero_documento_prorrogacao": prorrogacao.numero_documento if prorrogacao else None,
                })

            slots_out.append({
                "slot_id": str(slot.id),
                "nome_posicao": slot.nome_posicao,
                "sistema": modelo.nome_generico,
                "part_number": modelo.part_number,
                "oficina": modelo.oficina,
                "numero_serie": item.numero_serie if item else None,
                "controles": controles_out,
            })

        if has_vencido:
            status_venc = "VENCIDO"
        elif has_desinstalado:
            status_venc = "INCOMPLETA"
        elif has_vencendo:
            status_venc = "VENCENDO"
        else:
            status_venc = "OK"

        aeronaves_out.append({
            "aeronave_id": str(aeronave.id),
            "matricula": aeronave.matricula,
            "status_aeronave": aeronave.status,
            "status_vencimento": status_venc,
            "slots": slots_out,
        })

    return {"cabecalho": cabecalho, "aeronaves": aeronaves_out}

async def prorrogar_vencimento(
    db: AsyncSession, 
    vencimento_id: uuid.UUID, 
    dados_prorrogacao: ProrrogacaoVencimentoCreate,
    escopo: Escopo,
    usuario_id: uuid.UUID | None = None
) -> ProrrogacaoVencimento:
    """Concede dias a mais sobre o prazo que está valendo: o da prorrogação ativa
    ou, sem ela, o vencimento original. Sem nenhum dos dois, conta da concessão.
    """
    vencimento = await _abrir_para_alterar(db, vencimento_id, escopo)

    prazo_atual = await db.scalar(
        select(ProrrogacaoVencimento.data_nova_vencimento).where(
            ProrrogacaoVencimento.controle_id == vencimento_id,
            ProrrogacaoVencimento.ativo.is_(True),
        )
    )
    await _desativar_prorrogacoes_ativas(db, vencimento)

    data_base = prazo_atual or vencimento.data_vencimento or dados_prorrogacao.data_concessao
    data_nova_vencimento = data_base + timedelta(days=dados_prorrogacao.dias_adicionais)

    nova_prorrogacao = ProrrogacaoVencimento(
        controle_id=vencimento_id,
        numero_documento=dados_prorrogacao.numero_documento,
        data_concessao=dados_prorrogacao.data_concessao,
        data_nova_vencimento=data_nova_vencimento,
        dias_adicionais=dados_prorrogacao.dias_adicionais,
        motivo=dados_prorrogacao.motivo,
        observacao=dados_prorrogacao.observacao,
        registrado_por_id=usuario_id,
        ativo=True
    )

    try:
        # SAVEPOINT: rede de segurança contra duas prorrogações concorrentes
        # para o mesmo controle (RISCO-03) — o índice único parcial
        # uq_prorrogacao_ativa_por_controle é quem garante a invariante.
        async with db.begin_nested():
            db.add(nova_prorrogacao)
            await db.flush()
    except IntegrityError as exc:
        logger.warning(
            "Conflito de prorrogação ativa concorrente para o controle %s: %s",
            vencimento_id, exc.orig,
        )
        raise domain_exc.ConflitoNegocioError(
            "Já existe uma prorrogação ativa para este vencimento. Tente novamente."
        ) from exc

    await db.refresh(nova_prorrogacao)
    return nova_prorrogacao

async def cancelar_prorrogacao(db: AsyncSession, vencimento_id: uuid.UUID, escopo: Escopo) -> date | None:
    """Cancela a prorrogação ativa. Se ela foi somada a outra, a anterior volta a valer.

    Returns:
        O prazo da prorrogação que voltou a valer, ou `None` se vale o
        vencimento original.
    """
    vencimento = await _abrir_para_alterar(db, vencimento_id, escopo)

    prorrogacoes = list(await db.scalars(
        select(ProrrogacaoVencimento)
        .where(ProrrogacaoVencimento.controle_id == vencimento_id)
        .order_by(ProrrogacaoVencimento.created_at.desc())
    ))
    atual = next((p for p in prorrogacoes if p.ativo), None)
    if not atual:
        raise domain_exc.ConflitoNegocioError("Nenhuma prorrogação ativa para este vencimento.")

    # A data de onde a atual partiu diz se havia outra valendo antes dela.
    base = atual.data_nova_vencimento - timedelta(days=atual.dias_adicionais)
    anterior = None
    if vencimento.data_vencimento is None or base != vencimento.data_vencimento:
        anterior = next(
            (p for p in prorrogacoes if p is not atual and p.data_nova_vencimento == base), None
        )

    # Dois passos: o banco só admite uma prorrogação ativa por controle.
    atual.ativo = False
    await db.flush()
    if anterior:
        anterior.ativo = True
        await db.flush()

    db.expire(vencimento, ["prorrogacoes"])
    return anterior.data_nova_vencimento if anterior else None
