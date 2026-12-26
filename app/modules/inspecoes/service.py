"""
Regras de negocio do modulo isolado de inspecoes.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Iterable
from datetime import datetime, timezone, timedelta

from sqlalchemy import Select, and_, case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.inspecoes import schemas
from app.modules.inspecoes.models import (
    Inspecao, InspecaoEventoTipo, InspecaoOficina, InspecaoTarefa, TarefaCatalogo, TarefaTemplate, TipoInspecao,
)
from app.modules.oficinas.models import Oficina
from app.shared.core import exceptions as domain_exc
from app.shared.core.enums import Janela, StatusAeronave, StatusInspecao, StatusTarefaInspecao
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import agora_utc

logger = logging.getLogger(__name__)


STATUS_FINAIS = {
    StatusInspecao.CONCLUIDA.value,
    StatusInspecao.CANCELADA.value,
}
STATUS_ATIVOS = {
    StatusInspecao.ABERTA.value,
    StatusInspecao.EM_ANDAMENTO.value,
}
_STATUS_TAREFA_CONCLUIDA = {StatusTarefaInspecao.CONCLUIDA.value, StatusTarefaInspecao.NA.value}

NAO_ENCONTRADA = "Inspeção não encontrada."
CATALOGO_NAO_ENCONTRADO = "Tarefa do catálogo não encontrada."
TEMPLATE_NAO_ENCONTRADO = "Tarefa template não encontrada."

# Teto de segurança para listagens paginadas (mesmo padrão de equipamentos.service.LIMITE_MAXIMO_LISTAGEM)
LIMITE_MAXIMO_LISTAGEM = 200


def _em_utc(valor: datetime | None) -> datetime | None:
    """O SQLite guarda a hora sem o fuso: grava-se sempre em UTC (ADR-005)."""
    return valor.astimezone(timezone.utc) if valor and valor.tzinfo else valor


def _normalizar_codigo(codigo: str) -> str:
    return codigo.strip().upper()


def _garantir_inspecao_editavel(inspecao: Inspecao) -> None:
    if inspecao.status in STATUS_FINAIS:
        raise domain_exc.ConflitoNegocioError("Inspeções concluídas ou canceladas não podem ser editadas.")


def _aplicar_mudancas(
    entidade,
    changes: dict,
    campos: set[str] = frozenset(),
    campos_nulaveis: set[str] = frozenset(),
    campos_strip: set[str] = frozenset(),
) -> None:
    """Aplica um dict de mudanças (`model_dump(exclude_unset=True)`) a uma
    entidade, campo a campo — reduz a duplicação do padrão repetido em
    atualizar_tipo_inspecao/atualizar_tarefa_catalogo/atualizar_tarefa_template
    (MELHORIA-13, achados_inspecoes.md).

    Args:
        campos: só aplicados se presentes E não-None (ex.: `ativo`, `titulo`).
        campos_nulaveis: aplicados sempre que presentes, mesmo com valor
            None (ex.: `descricao`, que o cliente pode querer limpar).
        campos_strip: valores de texto que recebem `.strip()` antes de gravar.
    """
    for campo in campos:
        if campo in changes and changes[campo] is not None:
            valor = changes[campo]
            if campo in campos_strip:
                valor = valor.strip()
            setattr(entidade, campo, valor)
    for campo in campos_nulaveis:
        if campo in changes:
            setattr(entidade, campo, changes[campo])


async def _buscar_aeronave(db: AsyncSession, aeronave_id: uuid.UUID) -> Aeronave | None:
    result = await db.execute(select(Aeronave).where(Aeronave.id == aeronave_id))
    return result.scalar_one_or_none()


async def _buscar_usuario(db: AsyncSession, usuario_id: uuid.UUID) -> Usuario | None:
    result = await db.execute(select(Usuario).where(Usuario.id == usuario_id, Usuario.ativo.is_(True)))
    return result.scalar_one_or_none()


async def _sincronizar_status_aeronave(db: AsyncSession, aeronave_id: uuid.UUID) -> None:
    """Delega a sincronização de status ao ponto único de verdade da regra
    (panes e inspeções decidem juntos o status da aeronave). Import local
    para evitar ciclo de import em tempo de carregamento do módulo — o
    mesmo padrão usado por `panes.service.sincronizar_status_aeronave`.
    """
    from app.modules.panes.service import sincronizar_status_aeronave
    await sincronizar_status_aeronave(db, aeronave_id)


async def criar_tipo_inspecao(db: AsyncSession, dados: schemas.TipoInspecaoCreate) -> TipoInspecao:
    codigo = _normalizar_codigo(dados.codigo)
    existente = await db.execute(select(TipoInspecao).where(TipoInspecao.codigo == codigo))
    if existente.scalar_one_or_none():
        raise domain_exc.ConflitoNegocioError(f"Tipo de inspeção '{codigo}' já cadastrado.")

    tipo = TipoInspecao(
        codigo=codigo,
        nome=dados.nome.strip(),
        descricao=dados.descricao,
        duracao_dias=dados.duracao_dias,
    )
    try:
        # SAVEPOINT: em caso de criação concorrente com o mesmo código, desfaz
        # apenas este insert e mantém a transação da requisição utilizável.
        async with db.begin_nested():
            db.add(tipo)
            await db.flush()
    except IntegrityError as exc:
        logger.warning("Conflito de UNIQUE ao criar tipo de inspeção %s: %s", codigo, exc.orig)
        raise domain_exc.ConflitoNegocioError(f"Tipo de inspeção '{codigo}' já cadastrado.") from exc
    await db.refresh(tipo)
    return tipo


async def listar_tipos_inspecao(db: AsyncSession, incluir_inativos: bool = False) -> list[TipoInspecao]:
    query = select(TipoInspecao).order_by(TipoInspecao.codigo)
    if not incluir_inativos:
        query = query.where(TipoInspecao.ativo.is_(True))
    result = await db.execute(query)
    return list(result.scalars().all())


async def contar_tarefas_por_tipo(db: AsyncSession, escopo: Escopo) -> dict[uuid.UUID, dict[str, int]]:
    """Quantas tarefas ativas cada tipo tem em cada oficina que a pessoa vê (LC-62)."""
    oficinas = escopo.permitidas(Janela.INSPECOES)
    result = await db.execute(
        select(TarefaTemplate.tipo_inspecao_id, TarefaCatalogo.oficina, func.count())
        .join(TarefaTemplate.tarefa_catalogo)
        .where(TarefaCatalogo.ativa.is_(True), TarefaCatalogo.oficina.in_(oficinas))
        .group_by(TarefaTemplate.tipo_inspecao_id, TarefaCatalogo.oficina)
    )
    totais: dict[uuid.UUID, dict[str, int]] = {}
    for tipo_id, oficina, total in result.all():
        totais.setdefault(tipo_id, dict.fromkeys(oficinas, 0))[oficina] = total
    return totais


async def buscar_tipo_inspecao(
    db: AsyncSession,
    tipo_id: uuid.UUID,
    incluir_inativos: bool = False,
) -> TipoInspecao | None:
    query = select(TipoInspecao).where(TipoInspecao.id == tipo_id)
    if not incluir_inativos:
        query = query.where(TipoInspecao.ativo.is_(True))
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def atualizar_tipo_inspecao(
    db: AsyncSession,
    tipo_id: uuid.UUID,
    dados: schemas.TipoInspecaoUpdate,
) -> TipoInspecao:
    tipo = await buscar_tipo_inspecao(db, tipo_id, incluir_inativos=True)
    if not tipo:
        raise domain_exc.EntidadeNaoEncontradaError("Tipo de inspeção não encontrado.")

    changes = dados.model_dump(exclude_unset=True)
    if "codigo" in changes and changes["codigo"] is not None:
        codigo = _normalizar_codigo(changes["codigo"])
        if codigo != tipo.codigo:
            result = await db.execute(select(TipoInspecao).where(TipoInspecao.codigo == codigo))
            if result.scalar_one_or_none():
                raise domain_exc.ConflitoNegocioError(f"Tipo de inspeção '{codigo}' já cadastrado.")
        tipo.codigo = codigo

    _aplicar_mudancas(
        tipo, changes,
        campos={"nome", "duracao_dias", "ativo"},
        campos_nulaveis={"descricao"},
        campos_strip={"nome"},
    )

    try:
        # SAVEPOINT: mesmo padrão de criar_tipo_inspecao — em caso de corrida
        # com outra requisição trocando o código para o mesmo valor, desfaz
        # apenas este flush em vez de vazar um IntegrityError cru (500).
        async with db.begin_nested():
            await db.flush()
    except IntegrityError as exc:
        logger.warning("Conflito de UNIQUE ao atualizar tipo de inspeção %s: %s", tipo_id, exc.orig)
        raise domain_exc.ConflitoNegocioError(f"Tipo de inspeção '{tipo.codigo}' já cadastrado.") from exc
    await db.refresh(tipo)
    return tipo


async def desativar_tipo_inspecao(db: AsyncSession, tipo_id: uuid.UUID) -> None:
    tipo = await buscar_tipo_inspecao(db, tipo_id, incluir_inativos=True)
    if not tipo:
        raise domain_exc.EntidadeNaoEncontradaError("Tipo de inspeção não encontrado.")
    tipo.ativo = False
    await db.flush()


async def criar_tarefa_catalogo(
    db: AsyncSession, dados: schemas.TarefaCatalogoCreate, escopo: Escopo
) -> TarefaCatalogo:
    tarefa = TarefaCatalogo(
        oficina=escopo.oficina_do_registro(dados.oficina),
        titulo=dados.titulo.strip(),
        descricao=dados.descricao,
        sistema=dados.sistema,
        manual=dados.manual,
        codigo_tarefa=dados.codigo_tarefa,
        ativa=dados.ativa,
    )
    db.add(tarefa)
    await db.flush()
    await db.refresh(tarefa)
    return tarefa


async def listar_tarefas_catalogo(
    db: AsyncSession, escopo: Escopo, incluir_inativos: bool = False
) -> list[TarefaCatalogo]:
    query = (
        select(TarefaCatalogo)
        .where(TarefaCatalogo.oficina.in_(escopo.visiveis(Janela.INSPECOES)))
        .order_by(TarefaCatalogo.titulo)
    )
    if not incluir_inativos:
        query = query.where(TarefaCatalogo.ativa.is_(True))
    result = await db.execute(query)
    return list(result.scalars().all())


async def _abrir_tarefa_catalogo(db: AsyncSession, tarefa_id: uuid.UUID, escopo: Escopo) -> TarefaCatalogo:
    """Tarefa do catálogo, inclusive a desativada, para quem atua na oficina dela."""
    tarefa = await db.get(TarefaCatalogo, tarefa_id)
    escopo.exigir_atuacao(Janela.INSPECOES, [tarefa and tarefa.oficina], CATALOGO_NAO_ENCONTRADO)
    return tarefa


async def atualizar_tarefa_catalogo(
    db: AsyncSession, tarefa_id: uuid.UUID, dados: schemas.TarefaCatalogoUpdate, escopo: Escopo
) -> TarefaCatalogo:
    """Trocar a oficina vale para as próximas inspeções. As já abertas guardam a de quando abriram."""
    tarefa = await _abrir_tarefa_catalogo(db, tarefa_id, escopo)

    changes = dados.model_dump(exclude_unset=True)
    if changes.get("oficina"):
        tarefa.oficina = escopo.oficina_do_registro(changes["oficina"])
    _aplicar_mudancas(
        tarefa, changes,
        campos={"titulo", "ativa"},
        campos_nulaveis={"descricao", "sistema", "manual", "codigo_tarefa"},
        campos_strip={"titulo"},
    )

    await db.flush()
    await db.refresh(tarefa)
    return tarefa


async def desativar_tarefa_catalogo(db: AsyncSession, tarefa_id: uuid.UUID, escopo: Escopo) -> None:
    tarefa = await _abrir_tarefa_catalogo(db, tarefa_id, escopo)
    tarefa.ativa = False
    await db.flush()


async def _tarefas_do_tipo(db: AsyncSession, tipo_id: uuid.UUID, oficinas: Iterable[str]) -> list[TarefaTemplate]:
    result = await db.execute(
        select(TarefaTemplate)
        .options(selectinload(TarefaTemplate.tarefa_catalogo))
        .where(
            TarefaTemplate.tipo_inspecao_id == tipo_id,
            TarefaTemplate.tarefa_catalogo.has(TarefaCatalogo.oficina.in_(oficinas)),
        )
        .order_by(TarefaTemplate.ordem)
    )
    return list(result.scalars().all())


async def listar_tarefas_template(db: AsyncSession, tipo_id: uuid.UUID, escopo: Escopo) -> list[TarefaTemplate]:
    return await _tarefas_do_tipo(db, tipo_id, escopo.visiveis(Janela.INSPECOES))


async def criar_tarefa_template(
    db: AsyncSession,
    tipo_id: uuid.UUID,
    dados: schemas.TarefaTemplateCreate,
    escopo: Escopo,
) -> TarefaTemplate:
    """Sem `ordem`, a tarefa entra no fim do tipo: a posição é única entre todas as oficinas."""
    tipo = await buscar_tipo_inspecao(db, tipo_id)
    if not tipo:
        raise domain_exc.EntidadeNaoEncontradaError("Tipo de inspeção não encontrado ou inativo.")

    catalogo = await db.get(TarefaCatalogo, dados.tarefa_catalogo_id)
    escopo.exigir_atuacao(
        Janela.INSPECOES, [catalogo.oficina if catalogo and catalogo.ativa else None],
        "Tarefa do catálogo não encontrada ou inativa.",
    )

    ordem = dados.ordem
    if ordem is None:
        ultima = await db.scalar(select(func.max(TarefaTemplate.ordem)).where(TarefaTemplate.tipo_inspecao_id == tipo_id))
        ordem = (ultima or 0) + 1

    existente = await db.execute(
        select(TarefaTemplate).where(
            TarefaTemplate.tipo_inspecao_id == tipo_id,
            TarefaTemplate.ordem == ordem,
        )
    )
    if existente.scalar_one_or_none():
        raise domain_exc.ConflitoNegocioError("Já existe uma tarefa template com esta ordem para o tipo selecionado.")

    existente_tarefa = await db.execute(
        select(TarefaTemplate).where(
            TarefaTemplate.tipo_inspecao_id == tipo_id,
            TarefaTemplate.tarefa_catalogo_id == dados.tarefa_catalogo_id,
        )
    )
    if existente_tarefa.scalar_one_or_none():
        raise domain_exc.ConflitoNegocioError("Esta tarefa já está vinculada a este tipo de inspeção.")

    tarefa = TarefaTemplate(
        tipo_inspecao_id=tipo_id,
        tarefa_catalogo_id=dados.tarefa_catalogo_id,
        ordem=ordem,
        obrigatoria=dados.obrigatoria,
    )
    try:
        async with db.begin_nested():
            db.add(tarefa)
            await db.flush()
    except IntegrityError as exc:
        logger.warning(
            "Conflito de UNIQUE ao criar tarefa template (tipo=%s, ordem=%s): %s",
            tipo_id, ordem, exc.orig,
        )
        raise domain_exc.ConflitoNegocioError(
            "Já existe uma tarefa template com esta ordem ou esta tarefa já está vinculada a este tipo."
        ) from exc
    await db.refresh(tarefa, ["tarefa_catalogo"])
    return tarefa


async def _abrir_tarefa_template(db: AsyncSession, tarefa_id: uuid.UUID, escopo: Escopo) -> TarefaTemplate:
    result = await db.execute(
        select(TarefaTemplate).options(selectinload(TarefaTemplate.tarefa_catalogo)).where(TarefaTemplate.id == tarefa_id)
    )
    tarefa = result.scalar_one_or_none()
    escopo.exigir_atuacao(Janela.INSPECOES, [tarefa and tarefa.tarefa_catalogo.oficina], TEMPLATE_NAO_ENCONTRADO)
    return tarefa


async def atualizar_tarefa_template(
    db: AsyncSession,
    tarefa_id: uuid.UUID,
    dados: schemas.TarefaTemplateUpdate,
    escopo: Escopo,
) -> TarefaTemplate:
    tarefa = await _abrir_tarefa_template(db, tarefa_id, escopo)

    changes = dados.model_dump(exclude_unset=True)
    if "ordem" in changes and changes["ordem"] is not None and changes["ordem"] != tarefa.ordem:
        existente = await db.execute(
            select(TarefaTemplate).where(
                TarefaTemplate.tipo_inspecao_id == tarefa.tipo_inspecao_id,
                TarefaTemplate.ordem == changes["ordem"],
                TarefaTemplate.id != tarefa.id,
            )
        )
        if existente.scalar_one_or_none():
            raise domain_exc.ConflitoNegocioError("Já existe uma tarefa template com esta ordem para o tipo selecionado.")
        tarefa.ordem = changes["ordem"]

    _aplicar_mudancas(tarefa, changes, campos={"obrigatoria"})

    await db.flush()
    return tarefa


async def remover_tarefa_template(db: AsyncSession, tarefa_id: uuid.UUID, escopo: Escopo) -> None:
    tarefa = await _abrir_tarefa_template(db, tarefa_id, escopo)
    await db.delete(tarefa)
    await db.flush()


async def reordenar_tarefas_template(
    db: AsyncSession,
    tipo_id: uuid.UUID,
    dados: schemas.ReordenarTarefas,
    escopo: Escopo,
) -> list[TarefaTemplate]:
    """
    Põe as tarefas na sequência pedida, trocando entre si só as posições que elas já
    ocupam. A posição é única por tipo no banco, e assim as da outra oficina não mudam.
    """
    novas_ordens = {item.id: item.ordem for item in dados.tarefas}
    escolhidas = [t for t in await _tarefas_do_tipo(db, tipo_id, escopo.atua) if t.id in novas_ordens]
    oficinas = {t.tarefa_catalogo.oficina for t in escolhidas}
    tarefas = await _tarefas_do_tipo(db, tipo_id, oficinas)
    tarefas_por_id = {tarefa.id: tarefa for tarefa in tarefas}

    if set(novas_ordens) != set(tarefas_por_id):
        raise domain_exc.ConflitoNegocioError("A reordenação deve conter exatamente todas as tarefas da oficina no tipo.")
    if len(set(novas_ordens.values())) != len(novas_ordens):
        raise domain_exc.ConflitoNegocioError("A nova ordem não pode conter posições duplicadas.")

    posicoes = sorted(tarefa.ordem for tarefa in tarefas)

    # Evita colisao temporaria com a constraint unica durante a troca de ordens.
    for index, tarefa in enumerate(tarefas, start=1):
        tarefa.ordem = -index
    await db.flush()

    for posicao, tarefa_id in zip(posicoes, sorted(novas_ordens, key=novas_ordens.__getitem__), strict=True):
        tarefas_por_id[tarefa_id].ordem = posicao
    await db.flush()
    return await listar_tarefas_template(db, tipo_id, escopo)


def _filtrar_inspecoes(query: Select, filtros: schemas.FiltroInspecao) -> Select:
    """Aplica os filtros da lista, sem ordem nem página."""
    if filtros.aeronave_id:
        query = query.where(Inspecao.aeronave_id == filtros.aeronave_id)
    if filtros.tipo_inspecao_id:
        # `any` em vez de join: uma inspeção com o vínculo repetido (BUG-04)
        # não aparece nem é contada duas vezes (MELHORIA-11).
        query = query.where(Inspecao.tipos_aplicados.any(TipoInspecao.id == filtros.tipo_inspecao_id))
    if filtros.status:
        query = query.where(Inspecao.status == filtros.status.value)
    return query


async def contar_inspecoes(db: AsyncSession, filtros: schemas.FiltroInspecao) -> int:
    """Total de inspeções do filtro, para a paginação da lista (LC-37)."""
    query = _filtrar_inspecoes(select(func.count(Inspecao.id)), filtros)
    return (await db.execute(query)).scalar_one()


async def listar_inspecoes(
    db: AsyncSession,
    filtros: schemas.FiltroInspecao | None = None,
    *,
    todas: bool = False,
) -> list[Inspecao]:
    """Inspeções do filtro, da mais nova para a mais antiga.

    `todas` ignora a página: é a exportação, que não pode sair cortada (LC-61).
    """
    filtros = filtros or schemas.FiltroInspecao()
    # RISCO-07: sem `Inspecao.tarefas` no eager-load — o único consumidor
    # (o progresso, no router) só precisa de duas contagens por
    # inspeção, não das linhas completas de tarefa (título, descrição,
    # observação, executor). Use `contar_tarefas_por_inspecao` para isso.
    query = select(Inspecao).options(
        selectinload(Inspecao.aeronave),
        selectinload(Inspecao.tipos_aplicados),
        selectinload(Inspecao.vinculos_oficina).selectinload(InspecaoOficina.finalizada_por),
    )
    query = _filtrar_inspecoes(query, filtros)
    if not todas:
        query = query.offset(filtros.skip).limit(min(filtros.limit, LIMITE_MAXIMO_LISTAGEM))

    # MELHORIA-11: desempate por `id` — sem isso, duas inspeções abertas no
    # mesmo instante podem ter ordem instável entre páginas.
    result = await db.execute(query.order_by(Inspecao.data_abertura.desc(), Inspecao.id))
    return list(result.scalars().all())


async def contar_tarefas_por_inspecao(
    db: AsyncSession, inspecao_ids: list[uuid.UUID], escopo: Escopo, *, com_seletor: bool = True
) -> dict[uuid.UUID, dict[str, tuple[int, int]]]:
    """Mapa inspecao_id -> oficina -> (total_tarefas, tarefas_concluidas), só das
    oficinas que a pessoa vê, via agregação no banco — usado por `listar_inspecoes`/`exportar_inspecoes` em vez de
    carregar as linhas completas de `InspecaoTarefa` só para contar (RISCO-07).
    """
    if not inspecao_ids:
        return {}
    oficinas = (escopo.visiveis if com_seletor else escopo.permitidas)(Janela.INSPECOES)
    result = await db.execute(
        select(
            InspecaoTarefa.inspecao_id,
            InspecaoTarefa.oficina,
            func.count().label("total"),
            func.sum(
                case((InspecaoTarefa.status.in_(_STATUS_TAREFA_CONCLUIDA), 1), else_=0)
            ).label("concluidas"),
        )
        .where(InspecaoTarefa.inspecao_id.in_(inspecao_ids), InspecaoTarefa.oficina.in_(oficinas))
        .group_by(InspecaoTarefa.inspecao_id, InspecaoTarefa.oficina)
    )
    contagens = {id_: dict.fromkeys(oficinas, (0, 0)) for id_ in inspecao_ids}
    for linha in result.all():
        contagens[linha.inspecao_id][linha.oficina] = (linha.total, int(linha.concluidas or 0))
    return contagens


async def listar_cartoes(db: AsyncSession, inspecao_id: uuid.UUID, escopo: Escopo) -> list[InspecaoTarefa]:
    """Cartões da inspeção que a pessoa vê, na ordem das oficinas e de cada uma.

    É a única porta para os cartões: `Inspecao.tarefas` traz os de todas as oficinas, e
    filtrar essa relação apagaria do banco os que saíssem dela.
    """
    result = await db.execute(
        select(InspecaoTarefa)
        .join(Oficina, Oficina.sigla == InspecaoTarefa.oficina)
        .where(
            InspecaoTarefa.inspecao_id == inspecao_id,
            InspecaoTarefa.oficina.in_(escopo.permitidas(Janela.INSPECOES)),
        )
        .options(selectinload(InspecaoTarefa.executado_por), selectinload(InspecaoTarefa.lancado_por))
        .order_by(Oficina.ordem, InspecaoTarefa.ordem)
    )
    return list(result.scalars().all())


async def buscar_inspecao(db: AsyncSession, inspecao_id: uuid.UUID) -> Inspecao | None:
    """A inspeção é de todas as oficinas. Os cartões, não: veja `listar_cartoes`."""
    result = await db.execute(
        select(Inspecao)
        .where(Inspecao.id == inspecao_id)
        .options(
            selectinload(Inspecao.aeronave),
            selectinload(Inspecao.tipos_aplicados),
            selectinload(Inspecao.aberto_por),
            selectinload(Inspecao.concluido_por),
            selectinload(Inspecao.cancelado_por),
            selectinload(Inspecao.vinculos_oficina).selectinload(InspecaoOficina.finalizada_por),
        )
    )
    return result.scalar_one_or_none()


async def _abrir_para_alterar(db: AsyncSession, inspecao_id: uuid.UUID) -> Inspecao:
    inspecao = await buscar_inspecao(db, inspecao_id)
    if not inspecao:
        raise domain_exc.EntidadeNaoEncontradaError(NAO_ENCONTRADA)
    _garantir_inspecao_editavel(inspecao)
    return inspecao


async def _abrir_para_dar_trabalho(db: AsyncSession, inspecao_id: uuid.UUID) -> Inspecao:
    """
    Para quem devolve trabalho a uma oficina. Grava antes de ler: o SQLite deixa um gravar por
    vez, então ninguém encerra a inspeção entre a leitura e o resto desta operação.
    """
    await db.execute(
        update(Inspecao).where(Inspecao.id == inspecao_id).values(updated_at=func.now())
        .execution_options(synchronize_session=False)
    )
    return await _abrir_para_alterar(db, inspecao_id)


def _exigir_participacao(inspecao: Inspecao, escopo: Escopo, *outras: str) -> None:
    if not escopo.pode_atuar(*inspecao.oficinas, *outras):
        raise domain_exc.PermissaoNegadaError("Sua oficina não participa desta inspeção.")


def _parte_da_pessoa(inspecao: Inspecao, informada: str | None, escopo: Escopo) -> InspecaoOficina:
    """A parte da oficina informada ou da única da inspeção em que a pessoa atua."""
    if informada:
        escopo.oficina_do_registro(informada)
    partes = [v for v in inspecao.vinculos_oficina if escopo.pode_atuar(v.oficina)]
    if informada:
        partes = [v for v in partes if v.oficina == informada]
    if not partes:
        raise domain_exc.PermissaoNegadaError(f"{informada or 'Sua oficina'} não participa desta inspeção.")
    if len(partes) > 1:
        raise domain_exc.ConflitoNegocioError(f"Informe a oficina: {', '.join(v.oficina for v in partes)}.")
    return partes[0]


async def _criar_cartoes(
    db: AsyncSession, inspecao_id: uuid.UUID, tipos: list[TipoInspecao], oficinas: Iterable[str]
) -> None:
    """Cartões que cada oficina tem cadastrados nos tipos, numerados a partir de 1 em cada uma."""
    # Tarefa desativada no catálogo não entra em inspeção nova. Tipo sem tarefas
    # é permitido: a tela avisa, e as tarefas podem ser incluídas depois (LC-62).
    res_templates = await db.execute(
        select(TarefaTemplate)
        .options(selectinload(TarefaTemplate.tarefa_catalogo))
        .where(
            TarefaTemplate.tipo_inspecao_id.in_([t.id for t in tipos]),
            TarefaTemplate.tarefa_catalogo.has(
                and_(TarefaCatalogo.ativa.is_(True), TarefaCatalogo.oficina.in_(oficinas))
            ),
        )
        .order_by(TarefaTemplate.ordem)
    )
    templates_por_tipo: dict[uuid.UUID, list[TarefaTemplate]] = {}
    for tmpl in res_templates.scalars().all():
        templates_por_tipo.setdefault(tmpl.tipo_inspecao_id, []).append(tmpl)
    # Preserva a mesma ordem de iteração original: por tipo (na ordem informada
    # pelo cliente), depois por `ordem` dentro de cada tipo.
    templates = [tmpl for tipo in tipos for tmpl in templates_por_tipo.get(tipo.id, [])]

    # DÚVIDA-08 (achados_inspecoes.md), respondida pelo desenvolvedor: a
    # deduplicação é por TÍTULO (case-insensitive), não por
    # `tarefa_catalogo_id` — intencional e coberta por
    # test_rn01_abrir_inspecao_com_multiplos_tipos_e_deduplicar_tarefas.
    # Combinar dois tipos de inspeção que tenham, por coincidência, uma
    # tarefa de catálogo com o mesmo título produz UMA tarefa na inspeção
    # (obrigatória se qualquer um dos templates de origem for obrigatório),
    # em vez de duas entradas repetidas — o `tarefa_catalogo_id` gravado é o
    # do primeiro template visto na ordem de iteração (por tipo, depois por
    # `ordem`), não uma escolha aleatória. Vale dentro de cada oficina: o mesmo
    # título nas duas são dois cartões.
    vistos: dict[str, dict[str, dict]] = {}  # oficina -> título -> {'template': t, 'obrigatoria': bool}
    for t in templates:
        da_oficina = vistos.setdefault(t.tarefa_catalogo.oficina, {})
        cartao = da_oficina.setdefault(
            t.tarefa_catalogo.titulo.strip().lower(), {"template": t, "obrigatoria": t.obrigatoria}
        )
        cartao["obrigatoria"] = cartao["obrigatoria"] or t.obrigatoria

    for oficina, da_oficina in vistos.items():
        for i, item in enumerate(da_oficina.values(), start=1):
            catalogo = item["template"].tarefa_catalogo
            db.add(
                InspecaoTarefa(
                    inspecao_id=inspecao_id,
                    oficina=oficina,
                    tarefa_catalogo_id=catalogo.id,
                    ordem=i,
                    titulo=catalogo.titulo,
                    descricao=catalogo.descricao,
                    sistema=catalogo.sistema,
                    manual=catalogo.manual,
                    codigo_tarefa=catalogo.codigo_tarefa,
                    obrigatoria=item["obrigatoria"],
                    status=StatusTarefaInspecao.PENDENTE.value,
                )
            )
    await db.flush()


async def abrir_inspecao(
    db: AsyncSession,
    dados: schemas.InspecaoCreate,
    aberto_por_id: uuid.UUID,
    escopo: Escopo,
) -> Inspecao:
    """Abre para as oficinas escolhidas, desde que a pessoa atue em uma delas."""
    oficinas = list(dict.fromkeys(dados.oficinas)) or [escopo.oficina_do_registro(None)]
    escopo.exigir_ativas(oficinas)
    if not escopo.pode_atuar(*oficinas):
        raise domain_exc.PermissaoNegadaError(f"Você não atua em {' nem em '.join(oficinas)}.")

    aeronave = await _buscar_aeronave(db, dados.aeronave_id)
    if not aeronave:
        raise domain_exc.EntidadeNaoEncontradaError("Aeronave não encontrada.")
    if aeronave.status == StatusAeronave.INATIVA.value:
        raise domain_exc.ConflitoNegocioError("Aeronave inativa. Reative a aeronave antes de registrar uma inspeção.")

    # BUG-04: deduplica preservando a ordem de chegada — sem isso, um payload
    # com IDs repetidos ([A, A, B]) sobrevivia à checagem de "faltantes" (que
    # já deduplicava via dict) mas reconstruía a lista a partir do payload
    # original, inserindo duas linhas de vínculo (InspecaoEventoTipo) para o
    # mesmo par (inspecao, tipo).
    tipos_ids = list(dict.fromkeys(dados.tipos_inspecao_ids))

    res_tipos = await db.execute(
        select(TipoInspecao).where(
            TipoInspecao.id.in_(tipos_ids),
            TipoInspecao.ativo.is_(True),
        )
    )
    tipos_por_id = {t.id: t for t in res_tipos.scalars().all()}
    faltantes = [tid for tid in tipos_ids if tid not in tipos_por_id]
    if faltantes:
        raise domain_exc.EntidadeNaoEncontradaError(f"Tipo de inspeção {faltantes[0]} não encontrado ou inativo.")
    # Preserva a ordem de chegada (usada para calcular a duracao maxima abaixo).
    tipos = [tipos_por_id[tid] for tid in tipos_ids]

    usuario = await _buscar_usuario(db, aberto_por_id)
    if not usuario:
        raise domain_exc.EntidadeNaoEncontradaError("Usuário de abertura não encontrado ou inativo.")

    query_ativa = (
        select(Inspecao)
        .options(selectinload(Inspecao.vinculos_oficina))
        .join(InspecaoEventoTipo)
        .where(
            Inspecao.aeronave_id == dados.aeronave_id,
            Inspecao.status.in_(STATUS_ATIVOS),
            InspecaoEventoTipo.tipo_inspecao_id.in_(tipos_ids),
        )
    )
    ativa = (await db.execute(query_ativa)).scalars().first()
    if ativa:
        mensagem = "Já existe inspeção ativa com um dos tipos selecionados para esta aeronave."
        faltam = [o for o in oficinas if o not in ativa.oficinas]
        if faltam:
            mensagem += f' Para {" e ".join(faltam)} participar, abra essa inspeção e use "Incluir oficina".'
        raise domain_exc.ConflitoNegocioError(mensagem)

    inspecao = Inspecao(
        aeronave_id=dados.aeronave_id,
        status=StatusInspecao.ABERTA.value,
        data_inicio=_em_utc(dados.data_inicio) or agora_utc(),
        observacoes=dados.observacoes,
        aberto_por_id=aberto_por_id,
        aberto_por_trigrama=usuario.trigrama,
        vinculos_oficina=[InspecaoOficina(oficina=o) for o in oficinas],
    )

    # Calculo da DPE (Data Prevista de Encerramento)
    if dados.data_fim_prevista:
        inspecao.data_fim_prevista = _em_utc(dados.data_fim_prevista)
    else:
        duracao_maxima = max((t.duracao_dias for t in tipos), default=0)
        if duracao_maxima > 0:
            inspecao.data_fim_prevista = inspecao.data_inicio + timedelta(days=duracao_maxima)
    db.add(inspecao)
    await db.flush()

    for tipo in tipos:
        db.add(InspecaoEventoTipo(inspecao_id=inspecao.id, tipo_inspecao_id=tipo.id))

    if aeronave.status != StatusAeronave.INSPECAO:
        aeronave.status_anterior_inspecao = aeronave.status
    aeronave.status = StatusAeronave.INSPECAO.value

    await _criar_cartoes(db, inspecao.id, tipos, oficinas)
    inspecao_carregada = await buscar_inspecao(db, inspecao.id)
    if not inspecao_carregada:
        raise domain_exc.ConflitoNegocioError("Falha ao carregar inspeção criada.")
    return inspecao_carregada


async def incluir_oficina(db: AsyncSession, inspecao_id: uuid.UUID, oficina: str, escopo: Escopo) -> Inspecao:
    """Traz para a inspeção uma oficina que não entrou na abertura, com os cartões dela nos mesmos tipos."""
    inspecao = await _abrir_para_dar_trabalho(db, inspecao_id)
    escopo.exigir_ativas([oficina])
    _exigir_participacao(inspecao, escopo, oficina)
    ja_participa = f"{oficina} já participa desta inspeção."
    if oficina in inspecao.oficinas:
        raise domain_exc.ConflitoNegocioError(ja_participa)
    try:
        async with db.begin_nested():
            db.add(InspecaoOficina(inspecao_id=inspecao_id, oficina=oficina))
            await db.flush()
    except IntegrityError as exc:
        raise domain_exc.ConflitoNegocioError(ja_participa) from exc
    await _criar_cartoes(db, inspecao_id, inspecao.tipos_aplicados, [oficina])
    db.expire(inspecao, ["vinculos_oficina"])
    return await buscar_inspecao(db, inspecao_id)


async def atualizar_inspecao(
    db: AsyncSession,
    inspecao_id: uuid.UUID,
    dados: schemas.InspecaoUpdate,
    escopo: Escopo,
) -> Inspecao:
    """As observações são da inspeção: aparecem para todas as oficinas."""
    inspecao = await _abrir_para_alterar(db, inspecao_id)
    _exigir_participacao(inspecao, escopo)

    # BUG-03: exclude_unset — omitir `observacoes` no payload não deve mais
    # apagá-las (antes, `inspecao.observacoes = dados.observacoes` zerava o
    # campo sempre que o cliente não reenviava o texto completo de volta).
    changes = dados.model_dump(exclude_unset=True)
    if "observacoes" in changes:
        inspecao.observacoes = changes["observacoes"]

    await db.flush()
    # MELHORIA-12: esta função não cria/altera nenhuma relação (aeronave,
    # tipos_aplicados, aberto_por, concluido_por) — `inspecao` já
    # está carregado e atualizado na mesma sessão, refazer os selectinload
    # de buscar_inspecao() aqui seria uma consulta redundante. `updated_at`
    # (onupdate=func.now()) fica expirado após o flush — refresh pontual
    # evita MissingGreenlet num lazy-load implícito ao serializar a resposta.
    await db.refresh(inspecao, attribute_names=["updated_at"])
    return inspecao


async def adicionar_tarefa_avulsa(
    db: AsyncSession,
    inspecao_id: uuid.UUID,
    dados: schemas.InspecaoTarefaCreate,
    escopo: Escopo,
) -> InspecaoTarefa:
    """Cartão extra. Se a oficina já tinha finalizado, a finalização dela é desfeita."""
    inspecao = await _abrir_para_dar_trabalho(db, inspecao_id)
    parte = _parte_da_pessoa(inspecao, dados.oficina, escopo)

    ordem = dados.ordem
    if ordem is None:
        maior_ordem = await db.scalar(
            select(func.max(InspecaoTarefa.ordem)).where(
                InspecaoTarefa.inspecao_id == inspecao_id, InspecaoTarefa.oficina == parte.oficina
            )
        )
        ordem = (maior_ordem or 0) + 1

    parte.finalizada_em = None
    parte.finalizada_por = None
    tarefa = InspecaoTarefa(
        inspecao_id=inspecao_id,
        oficina=parte.oficina,
        ordem=ordem,
        titulo=dados.titulo.strip(),
        descricao=dados.descricao,
        sistema=dados.sistema,
        manual=dados.manual,
        codigo_tarefa=dados.codigo_tarefa,
        obrigatoria=dados.obrigatoria,
        status=StatusTarefaInspecao.PENDENTE.value,
    )
    db.add(tarefa)
    await db.flush()
    await db.refresh(tarefa)
    return tarefa


async def atualizar_tarefa_inspecao(
    db: AsyncSession,
    tarefa_id: uuid.UUID,
    dados: schemas.InspecaoTarefaUpdate,
    usuario_padrao_id: uuid.UUID | None,
    escopo: Escopo,
) -> InspecaoTarefa:
    """Atualiza a execução de uma tarefa da oficina em que a pessoa atua.

    Um militar pode lançar a tarefa feita por outro, informando
    `executado_por_id`. Sem ele, o executor é `usuario_padrao_id`, o usuário da
    sessão, que também fica gravado como quem lançou (LC-64).
    """
    result = await db.execute(
        select(InspecaoTarefa)
        .where(InspecaoTarefa.id == tarefa_id)
        .options(
            selectinload(InspecaoTarefa.inspecao).selectinload(Inspecao.vinculos_oficina),
            selectinload(InspecaoTarefa.executado_por),
        )
    )
    tarefa = result.scalar_one_or_none()
    escopo.exigir_atuacao(Janela.INSPECOES, [tarefa and tarefa.oficina], "Tarefa de inspeção não encontrada.")

    _garantir_inspecao_editavel(tarefa.inspecao)
    if any(v.oficina == tarefa.oficina and v.finalizada_em for v in tarefa.inspecao.vinculos_oficina):
        raise domain_exc.ConflitoNegocioError(
            f"{tarefa.oficina} já finalizou esta inspeção. Acrescente uma tarefa extra para reabrir a parte dela."
        )

    changes = dados.model_dump(exclude_unset=True)
    status_novo = dados.status
    # BUG-02 (achados_inspecoes.md): só carimbar executor/data na TRANSIÇÃO de
    # status — sem isso, reeditar uma tarefa já concluída (ex.: só para trocar
    # a observação, reenviando o mesmo status) apagava o registro original de
    # quem executou e quando, mesmo sem nenhuma execução nova ter ocorrido.
    transicionou = tarefa.status != status_novo.value

    if status_novo in {StatusTarefaInspecao.CONCLUIDA, StatusTarefaInspecao.NA}:
        executor_id = dados.executado_por_id or (usuario_padrao_id if transicionou else tarefa.executado_por_id)
        if not executor_id:
            raise domain_exc.ConflitoNegocioError("Executor obrigatório para atualizar tarefa.")
        if transicionou or executor_id != tarefa.executado_por_id:
            # Só na mudança: reeditar a observação continua possível depois que
            # o executor deixa o efetivo.
            executor = await _buscar_usuario(db, executor_id)
            if not executor:
                raise domain_exc.EntidadeNaoEncontradaError("Executor não encontrado ou inativo.")
            from app.modules.auth.service import quem_atua
            if not await quem_atua(db, [executor_id], [tarefa.oficina]):
                raise domain_exc.ConflitoNegocioError(
                    f"{executor.trigrama or executor.nome} não atua em {tarefa.oficina}. Escolha outro executor."
                )
            tarefa.executado_por_id = executor_id
            tarefa.lancado_por_id = usuario_padrao_id
        if transicionou:
            tarefa.data_execucao = agora_utc()
    elif status_novo == StatusTarefaInspecao.PENDENTE:
        tarefa.executado_por_id = None
        tarefa.lancado_por_id = None
        tarefa.data_execucao = None

    tarefa.status = status_novo.value

    # BUG-03: só grava campos opcionais realmente enviados pelo cliente
    # (exclude_unset) — antes, omitir `observacao_execucao` apagava a
    # observação já registrada em qualquer PATCH que só mudasse o status.
    if "observacao_execucao" in changes:
        tarefa.observacao_execucao = changes["observacao_execucao"]

    if "pane_id" in changes:
        novo_pane_id = changes["pane_id"]
        if novo_pane_id is not None:
            # BUG-05: valida a existência da Pane antes de gravar — sem isso,
            # um pane_id inexistente (mas UUID válido) só falhava no flush()
            # com IntegrityError cru, virando 500 em vez de 404. A pane de uma
            # oficina que a pessoa não vê responde do mesmo jeito.
            from app.modules.panes.service import buscar_pane
            await buscar_pane(db, novo_pane_id, escopo, incluir_inativos=True)
        # BUG-03: `if dados.pane_id:` (truthy) tornava impossível desvincular
        # uma pane já associada — enviar `pane_id: null` agora limpa o vínculo.
        tarefa.pane_id = novo_pane_id

    if tarefa.inspecao.status == StatusInspecao.ABERTA.value and status_novo != StatusTarefaInspecao.PENDENTE:
        tarefa.inspecao.status = StatusInspecao.EM_ANDAMENTO.value

    await db.flush()
    tarefa_carregada = await _buscar_tarefa_com_relacoes(db, tarefa.id)
    if not tarefa_carregada:
        raise domain_exc.ConflitoNegocioError("Falha ao carregar tarefa atualizada.")
    return tarefa_carregada


async def _buscar_tarefa_com_relacoes(db: AsyncSession, tarefa_id: uuid.UUID) -> InspecaoTarefa | None:
    result = await db.execute(
        select(InspecaoTarefa)
        .where(InspecaoTarefa.id == tarefa_id)
        .options(selectinload(InspecaoTarefa.executado_por), selectinload(InspecaoTarefa.lancado_por))
        # A tarefa já está na sessão: sem isto, o executor recém-trocado voltaria
        # com o nome antigo.
        .execution_options(populate_existing=True)
    )
    return result.scalar_one_or_none()


async def finalizar_inspecao(
    db: AsyncSession,
    inspecao_id: uuid.UUID,
    finalizada_por_id: uuid.UUID,
    escopo: Escopo,
    oficina: str | None = None,
) -> Inspecao:
    """Uma oficina encerra a parte dela. A última encerra a inspeção e libera a aeronave."""
    inspecao = await _abrir_para_alterar(db, inspecao_id)
    parte = _parte_da_pessoa(inspecao, oficina, escopo)
    if parte.finalizada_em:
        raise domain_exc.ConflitoNegocioError(f"{parte.oficina} já finalizou esta inspeção.")

    usuario = await _buscar_usuario(db, finalizada_por_id)
    if not usuario:
        raise domain_exc.EntidadeNaoEncontradaError("Usuário de conclusão não encontrado ou inativo.")

    pendentes = select(InspecaoTarefa.id).where(
        InspecaoTarefa.inspecao_id == inspecao_id,
        InspecaoTarefa.oficina == parte.oficina,
        InspecaoTarefa.obrigatoria.is_(True),
        InspecaoTarefa.status == StatusTarefaInspecao.PENDENTE.value,
    )
    if (await db.execute(pendentes.limit(1))).first():
        raise domain_exc.ConflitoNegocioError("Inspeção possui tarefas obrigatórias pendentes.")

    # Grava a própria antes de conferir a outra: o SQLite deixa um gravar por vez, então
    # quem chega depois já lê a de quem chegou antes, e a última sempre encerra. As
    # condições vão na mesma instrução porque a inspeção pode ter mudado desde a leitura.
    aberta = select(Inspecao.id).where(Inspecao.id == inspecao_id, Inspecao.status.in_(STATUS_ATIVOS))
    gravou = await db.execute(
        update(InspecaoOficina)
        .where(
            InspecaoOficina.inspecao_id == inspecao_id,
            InspecaoOficina.oficina == parte.oficina,
            InspecaoOficina.finalizada_em.is_(None),
            aberta.exists(),
            ~pendentes.exists(),
        )
        .values(finalizada_em=agora_utc(), finalizada_por_id=usuario.id)
        .execution_options(synchronize_session=False)
    )
    if not gravou.rowcount:
        raise domain_exc.ConflitoNegocioError("A inspeção mudou enquanto você finalizava. Atualize a página e confira.")
    partes = (await db.scalars(
        select(InspecaoOficina)
        .where(InspecaoOficina.inspecao_id == inspecao_id)
        .options(selectinload(InspecaoOficina.finalizada_por))
        .execution_options(populate_existing=True)
    )).all()
    if any(p.finalizada_em is None for p in partes if p.oficina in escopo.ativas):
        return inspecao

    inspecao.status = StatusInspecao.CONCLUIDA.value
    inspecao.data_conclusao = agora_utc()
    # Atribui o objeto (não só o FK cru): mantém `inspecao.concluido_por` já
    # populado em memória, sem precisar de um refetch só para essa relação —
    # `usuario` já foi carregado acima.
    inspecao.concluido_por = usuario
    inspecao.concluido_por_trigrama = usuario.trigrama

    await db.flush()
    if inspecao.aeronave_id:
        await _sincronizar_status_aeronave(db, inspecao.aeronave_id)

    # MELHORIA-12: nenhuma das relações eager-loaded por buscar_inspecao()
    # (aeronave, tipos_aplicados, aberto_por) muda aqui; `aeronave`
    # é o mesmo objeto do identity map, já refletindo o status sincronizado
    # acima; `concluido_por` foi atribuído diretamente. Refazer os
    # selectinload seria uma consulta redundante. `updated_at` é refrescado
    # à parte (onupdate=func.now() fica expirado após o flush).
    await db.refresh(inspecao, attribute_names=["updated_at"])
    return inspecao


async def cancelar_inspecao(
    db: AsyncSession, inspecao_id: uuid.UUID, cancelado_por_id: uuid.UUID, escopo: Escopo
) -> Inspecao:
    """Cancela para todas as oficinas: só quem atua em todas as que participam."""
    inspecao = await _abrir_para_alterar(db, inspecao_id)
    outras = [o for o in inspecao.oficinas if o in escopo.ativas and o not in escopo.atua]
    if outras:
        raise domain_exc.PermissaoNegadaError(
            f"Esta inspeção também é de {' e '.join(outras)}. Só cancela quem atua em todas as oficinas dela, "
            "ou o Administrador."
        )

    usuario = await _buscar_usuario(db, cancelado_por_id)
    if not usuario:
        raise domain_exc.EntidadeNaoEncontradaError("Usuário de cancelamento não encontrado ou inativo.")

    inspecao.status = StatusInspecao.CANCELADA.value
    inspecao.data_cancelamento = agora_utc()
    inspecao.cancelado_por = usuario
    inspecao.cancelado_por_trigrama = usuario.trigrama

    await db.flush()
    if inspecao.aeronave_id:
        await _sincronizar_status_aeronave(db, inspecao.aeronave_id)

    # MELHORIA-12: nenhuma relação eager-loaded muda aqui — ver nota em
    # finalizar_inspecao. `updated_at` refrescado pelo mesmo motivo.
    await db.refresh(inspecao, attribute_names=["updated_at"])
    return inspecao
