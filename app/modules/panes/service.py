"""
app/panes/service.py
Camada de serviço para gestão de panes aeronáuticas.
"""

import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from functools import partial

try:
    import magic
    _MAGIC_AVAILABLE = True
except Exception:
    _MAGIC_AVAILABLE = False
from sqlalchemy import Integer, Select, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.panes.models import Anexo, Pane, PaneMudanca, PaneOficina, PaneResponsavel, SistemaAta
from app.modules.auth.models import Usuario
from app.modules.aeronaves.models import Aeronave # Importar aqui para evitar InvalidRequestError
from app.modules.panes.schemas import (
    AdicionarResponsavel, FiltroPane, PaneCreate, PaneMudarOficina, PaneUpdate,
)
from app.shared.core.enums import Janela, StatusPane, StatusAeronave
from app.shared.core.escopo import Escopo
from app.shared.core.db_utils import contem_texto
from app.shared.core import exceptions as domain_exc
from app.shared.core import file_validators
from app.bootstrap.config import get_settings
from app.shared.core.storage import get_storage_service
from app.shared.core.tempo import agora_utc, inicio_do_dia_utc, para_local


# Extensões/MIMEs permitidos para upload — fonte única em
# app/shared/core/file_validators.py (item #3/Etapa 5). Antes, este módulo
# mantinha sua própria cópia com HEIC/HEIF, mas o router chama
# `file_validators.validate_file_upload` ANTES de qualquer código deste
# arquivo — como aquele validador não conhecia HEIC/HEIF, todo upload real
# desse formato já era rejeitado com 422 ali, tornando esta allowlist (e o
# pipeline de conversão HEIC em app/shared/services/image/) inalcançável.
_EXTENSOES_PERMITIDAS = file_validators.EXTENSOES_PERMITIDAS
_MIMES_PERMITIDOS = file_validators.MIMES_PERMITIDOS

# Item #31 (relatorio_panes_service.md): extensão e MIME eram validados
# separadamente, sem checar coerência entre eles — um "foto.pdf" com bytes de
# PNG passava (extensão .pdf permitida, MIME image/png permitido) e virava
# imagem com extensão de PDF.
_EXTENSAO_MIME_MAP = file_validators.EXTENSAO_MIME_MAP

logger = logging.getLogger(__name__)

# Uma foto por vez em cada processo: a de 12 MP usa cerca de 200 MB enquanto é comprimida (LC-119).
_FILA_DE_FOTOS = ThreadPoolExecutor(max_workers=1, thread_name_prefix="foto")


def _detectar_mime_real(conteudo: bytes) -> str | None:
    """Detecta o MIME real a partir dos bytes (magic bytes / assinatura),
    nunca do Content-Type declarado pelo cliente (RISCO-04: um arquivo
    poliglota — bytes válidos de imagem que também são HTML/JS válido —
    com Content-Type forjado não pode ser servido de volta com esse
    Content-Type, senão vira XSS armazenado quando o storage backend é R2).
    """
    if _MAGIC_AVAILABLE:
        try:
            return magic.from_buffer(conteudo[:2048], mime=True)
        except Exception as exc:
            logger.warning(
                "Falha ao detectar MIME via libmagic, usando fallback de assinaturas: %s", exc
            )
    return file_validators._detect_mime_type_fallback(conteudo[:2048])


NAO_ENCONTRADA = "Pane não encontrada."


def _relacoes() -> tuple:
    """Função, e não constante: montar o `selectinload` exige todos os modelos já importados."""
    return (
        selectinload(Pane.anexos),
        selectinload(Pane.responsaveis).selectinload(PaneResponsavel.usuario),
        selectinload(Pane.aeronave),
        selectinload(Pane.criador),
        selectinload(Pane.responsavel_conclusao),
        selectinload(Pane.sistema_ata),
        selectinload(Pane.mudancas).selectinload(PaneMudanca.usuario),
    )


async def _abrir(
    db: AsyncSession,
    pane_id: uuid.UUID,
    escopo: Escopo,
    *,
    alterar: bool = False,
    incluir_inativos: bool = False,
    relacoes: bool = True,
    mensagem: str = NAO_ENCONTRADA,
) -> Pane:
    """Porta única de acesso a uma pane (ADR-007).

    Veem a pane as oficinas que estão com ela e a de origem. Altera só quem atua em
    uma das que estão com ela. Sem acesso, responde como se a pane não existisse.
    `relacoes=False` evita carregar o que uma simples conferência não usa.
    """
    query = select(Pane).where(Pane.id == pane_id).options(*(_relacoes() if relacoes else ()))
    if not incluir_inativos:
        query = query.where(Pane.ativo.is_(True))
    pane = (await db.execute(query)).scalar_one_or_none()
    if pane is None:
        raise domain_exc.EntidadeNaoEncontradaError(mensagem)
    if alterar:
        escopo.exigir_atuacao(Janela.PANES, pane.oficinas, mensagem, tambem_veem=[pane.oficina_origem])
    else:
        escopo.exigir_visao(Janela.PANES, [*pane.oficinas, pane.oficina_origem], mensagem)
    return pane


def _proximo_codigo(oficina: str, ano: int):
    """Código 001/ELT/27, calculado dentro do próprio INSERT.

    O SQLite só tem um escritor por vez, e o INSERT lê a sequência já com a trava:
    duas aberturas ao mesmo tempo não repetem número. O CAST lê os dígitos do começo.
    """
    sufixo = f"/{oficina}/{ano % 100:02d}"
    maior = func.coalesce(func.max(cast(Pane.codigo, Integer)), 0)
    return (
        select(func.printf("%03d", maior + 1).op("||")(sufixo))
        .where(Pane.codigo.like(f"%{sufixo}"))
        .scalar_subquery()
    )


async def _validar_sistema_ata(db: AsyncSession, sistema_ata_id: uuid.UUID) -> None:
    """Sem isto, um código inexistente só falhava na chave estrangeira, com 500 (LC-32)."""
    sistema = await db.get(SistemaAta, sistema_ata_id)
    if sistema is None or not sistema.ativo:
        raise domain_exc.EntidadeNaoEncontradaError("Sistema ATA não encontrado.")


async def _buscar_responsavel(db: AsyncSession, usuario_id: uuid.UUID, oficinas: list[str]) -> Usuario:
    """Regra única de quem pode receber uma pane, na criação e depois dela: militar
    ativo (LC-34) que atua em uma das oficinas que estão com a pane."""
    from app.modules.auth.service import buscar_por_id, quem_atua

    usuario = await buscar_por_id(db, usuario_id)
    if usuario is None:
        raise domain_exc.EntidadeNaoEncontradaError("Militar não encontrado.")
    if not usuario.ativo:
        raise domain_exc.ConflitoNegocioError("Militar inativo. Escolha outro responsável.")
    if not await quem_atua(db, [usuario.id], oficinas):
        raise domain_exc.ConflitoNegocioError(
            f"{usuario.trigrama or usuario.nome} não atua em {' nem em '.join(oficinas)}. Escolha outro responsável."
        )
    return usuario


async def sincronizar_status_aeronave(
    db: AsyncSession, aeronave_id: uuid.UUID, *, pane_nova: bool = False
) -> None:
    """
    Ajusta a situação da aeronave depois de um evento de pane ou de inspeção (RN-15):
    1. INATIVA não muda: só a reativação tira a aeronave dela.
    2. Com inspeção ativa ➔ INSPEÇÃO.
    3. Com pane aberta ➔ INDISPONIVEL, se a pane acabou de surgir (`pane_nova`)
       ou se a inspeção acabou de terminar. Fora disso mantém a situação, porque
       o responsável pode ter liberado a aeronave com a pane em aberto (LC-35).
       ESTOCADA é preservada, e a aeronave que estava ESTOCADA antes da
       inspeção volta a ESTOCADA quando ela termina (LC-63).
    4. Sem pendência ➔ DISPONIVEL, se estava INDISPONIVEL ou em INSPEÇÃO.

    Item #3 (relatorio_panes_service.md): usa `with_for_update` para reduzir a
    janela de "lost update" quando duas panes da mesma aeronave são
    criadas/resolvidas concorrentemente. Em SQLite (backend atual) a cláusula
    é compilada como no-op.
    """
    from app.modules.aeronaves.service import buscar_pendencias

    aeronave = await db.get(Aeronave, aeronave_id, with_for_update=True)
    if not aeronave or aeronave.status == StatusAeronave.INATIVA:
        return

    tem_pane, tem_inspecao = await buscar_pendencias(db, aeronave_id)
    saindo_de_inspecao = aeronave.status == StatusAeronave.INSPECAO

    if tem_inspecao:
        aeronave.status = StatusAeronave.INSPECAO
    elif saindo_de_inspecao and aeronave.status_anterior_inspecao == StatusAeronave.ESTOCADA:
        aeronave.status = StatusAeronave.ESTOCADA
    elif tem_pane:
        if saindo_de_inspecao or (pane_nova and aeronave.status != StatusAeronave.ESTOCADA):
            aeronave.status = StatusAeronave.INDISPONIVEL
    elif saindo_de_inspecao or aeronave.status == StatusAeronave.INDISPONIVEL:
        aeronave.status = StatusAeronave.DISPONIVEL

    if not tem_inspecao:
        aeronave.status_anterior_inspecao = None
    await db.flush()


async def criar_pane(
    db: AsyncSession,
    dados: PaneCreate,
    criado_por_id: uuid.UUID,
    escopo: Escopo,
) -> Pane:
    """
    Abre uma nova pane no sistema. A oficina de origem entra no código e precisa ser uma
    em que a pessoa atua; as outras, na pane em conjunto, podem ser quaisquer ativas.

    Algoritmo (SPECS §3 – Nova Pane):
        1. Validar se a aeronave existe
        2. Definir status = ABERTA (RN-02)
        3. Definir descricao = "AGUARDANDO EDICAO" se vazia (RN-05)
        4. Definir data_abertura = NOW() automático
        5. Vincular criado_por = usuário logado
        6. Salvar no banco

    Args:
        db: sessão de banco de dados.
        dados: schema com dados da pane.
        criado_por_id: UUID do usuário autenticado.
        escopo: oficinas de quem abre.

    Returns:
        Objeto Pane recém-criado.
    """
    origem = escopo.oficina_do_registro(dados.oficina)
    escopo.exigir_ativas(dados.em_conjunto_com)
    oficinas = [origem, *sorted(set(dados.em_conjunto_com) - {origem})]

    # Validar existência da aeronave
    from app.modules.aeronaves.service import buscar_aeronave
    aeronave = await buscar_aeronave(db, dados.aeronave_id)
    if not aeronave:
        raise domain_exc.EntidadeNaoEncontradaError("Aeronave não encontrada.")
    if aeronave.status == StatusAeronave.INATIVA:
        raise domain_exc.ConflitoNegocioError(
            "Aeronave inativa. Reative a aeronave antes de registrar uma pane."
        )

    if dados.sistema_ata_id:
        await _validar_sistema_ata(db, dados.sistema_ata_id)

    # RN-05: descrição padrão se vazia
    descricao = dados.descricao.strip() if dados.descricao else ""
    if not descricao:
        descricao = "AGUARDANDO EDICAO"

    responsavel = None
    if dados.mantenedor_responsavel_id:
        responsavel = await _buscar_responsavel(db, dados.mantenedor_responsavel_id, oficinas)

    agora = agora_utc()
    pane = Pane(
        codigo=_proximo_codigo(origem, para_local(agora).year),
        oficina_origem=origem,
        vinculos_oficina=[PaneOficina(oficina=o) for o in oficinas],
        data_abertura=agora,
        aeronave_id=dados.aeronave_id,
        status=StatusPane.ABERTA.value,
        sistema_ata_id=dados.sistema_ata_id,
        descricao=descricao,
        criado_por_id=criado_por_id,
    )
    db.add(pane)
    await db.flush()

    if responsavel:
        resp = PaneResponsavel(
            pane_id=pane.id,
            usuario_id=responsavel.id,
            papel=responsavel.funcao,
        )
        db.add(resp)
        await db.flush()
        # Importante: Carregar o usuário para que o trigrama esteja disponível na serialização
        await db.refresh(resp, ["usuario"])

    # Sincroniza o status da aeronave para INDISPONIVEL (se estava DISPONIVEL)
    await sincronizar_status_aeronave(db, dados.aeronave_id, pane_nova=True)

    # Garantir que as coleções estejam inicializadas para evitar erro de lazy-load no router.
    #
    # Item #16 (relatorio_panes_service.md) — tentativa revertida: cheguei a
    # substituir isto por população manual (assumindo que uma coleção nunca
    # tocada permanece "vazia e carregada" após o flush), mas medi errado —
    # após `db.flush()`, um objeto passa a "persistent" e suas relações viram
    # not-loaded de verdade; acessá-las fora de um refresh dispara lazy-load
    # síncrono, que quebra em contexto async (`MissingGreenlet`). Confirmado
    # com um teste direto antes de decidir reverter. Mantido como estava.
    await db.refresh(pane, ["codigo", "aeronave", "anexos", "responsaveis", "sistema_ata", "mudancas"])

    return pane


async def registrar_pane_antiga(
    db: AsyncSession,
    *,
    oficina: str,
    aeronave_id: uuid.UUID,
    sistema_ata_id: uuid.UUID | None,
    descricao: str,
    abertura: date,
    conclusao: date,
    solucao: str | None,
    comentarios: str | None,
    criado_por_id: uuid.UUID,
    resolveu: Usuario | None = None,
) -> uuid.UUID:
    """
    Pane anterior ao sistema, da carga inicial de uma oficina (scripts/oficinas/carga.py).
    Nasce resolvida, com o número do ano da abertura, e não mexe na situação da aeronave.
    O número segue a ordem das chamadas: a carga chama por data.
    """
    pane = Pane(
        codigo=_proximo_codigo(oficina, abertura.year),
        oficina_origem=oficina,
        oficina_resolveu=oficina,
        vinculos_oficina=[PaneOficina(oficina=oficina)],
        aeronave_id=aeronave_id,
        status=StatusPane.RESOLVIDA.value,
        sistema_ata_id=sistema_ata_id,
        descricao=descricao,
        data_abertura=inicio_do_dia_utc(abertura),
        data_conclusao=inicio_do_dia_utc(conclusao),
        observacao_conclusao=solucao,
        comentarios=comentarios,
        criado_por_id=criado_por_id,
        concluido_por_id=resolveu.id if resolveu else None,
        responsaveis=[PaneResponsavel(usuario_id=resolveu.id, papel=resolveu.funcao)] if resolveu else [],
    )
    db.add(pane)
    await db.flush()
    return pane.id


def _filtrar_panes(query: Select, filtros: FiltroPane, escopo: Escopo) -> Select:
    """Aplica o acesso por oficina e os filtros da lista (RF-06), sem ordem nem página.

    Entram as panes que estão com uma das oficinas visíveis. As que a oficina passou
    adiante só aparecem com `passadas`.

    COR-01: o filtro ativo/inativo é SEMPRE aplicado.
    """
    oficinas = escopo.visiveis(Janela.PANES)
    if filtros.passadas:
        query = query.where(
            Pane.oficina_origem.in_(oficinas),
            ~Pane.vinculos_oficina.any(PaneOficina.oficina == Pane.oficina_origem),
        )
    else:
        query = query.where(Pane.vinculos_oficina.any(PaneOficina.oficina.in_(oficinas)))
    query = query.where(Pane.ativo.is_(not filtros.excluidas))

    if filtros.status:
        query = query.where(Pane.status == filtros.status.value)

    if filtros.aeronave_id:
        query = query.where(Pane.aeronave_id == filtros.aeronave_id)

    if filtros.texto:
        query = (
            query.outerjoin(Aeronave, Pane.aeronave_id == Aeronave.id)
            .outerjoin(SistemaAta, Pane.sistema_ata_id == SistemaAta.id)
            .where(
                or_(
                    contem_texto(Pane.descricao, filtros.texto),
                    contem_texto(SistemaAta.descricao, filtros.texto),
                    contem_texto(Aeronave.matricula, filtros.texto),
                )
            )
        )

    # Os dias são do calendário da unidade, e o último entra por inteiro (#28).
    if filtros.data_inicio:
        query = query.where(Pane.data_abertura >= inicio_do_dia_utc(filtros.data_inicio))
    if filtros.data_fim:
        query = query.where(
            Pane.data_abertura < inicio_do_dia_utc(filtros.data_fim + timedelta(days=1))
        )
    return query


async def contar_panes(db: AsyncSession, filtros: FiltroPane, escopo: Escopo) -> int:
    """Total de panes do filtro, para a paginação da lista (LC-37)."""
    query = _filtrar_panes(select(func.count(Pane.id)).select_from(Pane), filtros, escopo)
    return (await db.execute(query)).scalar_one()


async def listar_panes(
    db: AsyncSession,
    filtros: FiltroPane,
    escopo: Escopo,
) -> list[Pane]:
    """
    Lista panes com filtros opcionais (RF-06).

    Algoritmo (SPECS §10 – Filtrar Panes):
        1. Receber parâmetros: texto, status, aeronave, data
        2. Construir query dinâmica com AND condicional
        3. Executar busca ordenada por data_abertura DESC

    O padrão de `FiltroPane` traz só as ativas, no máximo 100 (AUD-14).

    Args:
        db: sessão de banco de dados.
        filtros: schema com os filtros a aplicar.
        escopo: oficinas de quem consulta, já com o seletor da tela.

    Returns:
        Lista de Panes filtradas.
    """
    query = select(Pane).order_by(Pane.data_abertura.desc(), Pane.id)
    query = _filtrar_panes(query, filtros, escopo).offset(filtros.skip).limit(filtros.limit)

    # Eager-load aeronave para exibir matricula no frontend e responsaveis para o dashboard
    query = query.options(
        selectinload(Pane.aeronave),
        selectinload(Pane.criador),
        selectinload(Pane.sistema_ata),
        selectinload(Pane.responsaveis).selectinload(PaneResponsavel.usuario)
    )

    return list((await db.scalars(query)).all())


async def buscar_pane(
    db: AsyncSession,
    pane_id: uuid.UUID,
    escopo: Escopo,
    incluir_inativos: bool = False,
) -> Pane:
    """
    Busca uma pane pelo ID, com anexos, responsáveis e mudanças de oficina carregados.

    Raises:
        EntidadeNaoEncontradaError: pane inexistente ou de oficina sem acesso (404).
    """
    return await _abrir(db, pane_id, escopo, incluir_inativos=incluir_inativos)


async def editar_pane(
    db: AsyncSession,
    pane_id: uuid.UUID,
    dados: PaneUpdate,
    escopo: Escopo,
) -> Pane:
    """
    Edita descrição, comentários e/ou sistema ATA de uma pane.

    RN-03: Apenas panes com status ABERTA podem ser editadas.

    BUG-02/RISCO-05: resolver uma pane (transição para RESOLVIDA) não é mais
    possível por este caminho. `concluir_pane` (POST /{pane_id}/concluir) é
    o único caminho de conclusão — ele grava `observacao_conclusao` e
    adiciona o executor como responsável quando necessário, o que esta
    função nunca fez, produzindo dados finais divergentes para a mesma
    transição de negócio dependendo de qual endpoint o cliente chamasse.
    Duplicar aquela lógica aqui correria o risco de divergir de novo no
    futuro; bloquear é a opção que garante uma única fonte de verdade.

    Raises:
        EntidadeNaoEncontradaError: pane inexistente (404).
        ConflitoNegocioError: pane não está aberta, ou tentativa de resolver
            via PUT (409) — usar POST /{pane_id}/concluir.
    """
    pane = await _abrir(db, pane_id, escopo, alterar=True)

    status_atual = StatusPane(pane.status)

    # Permitir atualização de comentários independente do status
    if dados.comentarios is not None:
        pane.comentarios = dados.comentarios

    # RN-03: apenas panes abertas podem ser editadas (exceto comentários)
    muda_sistema = "sistema_ata_id" in dados.model_fields_set
    if status_atual != StatusPane.ABERTA and (dados.descricao is not None or muda_sistema):
        raise domain_exc.ConflitoNegocioError("Apenas panes abertas podem ter descrição ou sistema ATA alterados.")

    # Atualizar campos
    if dados.descricao is not None:
        pane.descricao = dados.descricao

    if muda_sistema and dados.sistema_ata_id != pane.sistema_ata_id:
        if dados.sistema_ata_id is not None:
            await _validar_sistema_ata(db, dados.sistema_ata_id)
        pane.sistema_ata_id = dados.sistema_ata_id
        await db.flush()
        await db.refresh(pane, ["sistema_ata"])

    await db.flush()
    return pane


async def concluir_pane(
    db: AsyncSession,
    pane_id: uuid.UUID,
    concluido_por_id: uuid.UUID,
    observacao_conclusao: str | None,
    escopo: Escopo,
    oficina: str | None = None,
) -> Pane:
    """
    Conclui uma pane e armazena a acao corretiva.

    Algoritmo (SPECS §7 – Concluir Pane):
        1. Verificar se já está RESOLVIDA
        2. status = RESOLVIDA
        3. data_conclusao = NOW() (RN-04)
        4. concluido_por = usuário logado
        5. oficina_resolveu = a da pane em que a pessoa atua. Se forem mais de uma,
           `oficina` precisa vir preenchida
        6. Salvar alterações

    Raises:
        EntidadeNaoEncontradaError: pane inexistente (404).
        ConflitoNegocioError: pane já está resolvida (409).
    """
    pane = await _abrir(db, pane_id, escopo, alterar=True)

    if StatusPane(pane.status) == StatusPane.RESOLVIDA:
        raise domain_exc.ConflitoNegocioError("Pane já está resolvida.")

    candidatas = [o for o in pane.oficinas if escopo.pode_atuar(o)]
    if oficina is None and len(candidatas) > 1:
        raise domain_exc.ConflitoNegocioError(f"Informe qual oficina resolveu a pane: {' ou '.join(candidatas)}.")
    if oficina is not None and oficina not in candidatas:
        raise domain_exc.ConflitoNegocioError(f"{oficina} não está com esta pane, ou você não atua nela.")

    pane.oficina_resolveu = oficina or candidatas[0]
    pane.status = StatusPane.RESOLVIDA.value
    pane.data_conclusao = datetime.now(timezone.utc)
    pane.concluido_por_id = concluido_por_id
    pane.observacao_conclusao = observacao_conclusao

    # RN: Se o usuário que concluiu não é um dos responsáveis, adicioná-lo.
    # Isso garante que ele apareça na listagem de panes como responsável.
    # Item #16 (relatorio_panes_service.md): `pane.responsaveis` já foi
    # carregado por `_abrir` linhas acima e nada o invalidou
    # desde então — dispensa um refresh só para reler o que já temos.
    ja_responsavel = any(r.usuario_id == concluido_por_id for r in pane.responsaveis)
    tentou_inserir_responsavel = not ja_responsavel

    if not ja_responsavel:
        from app.modules.auth.service import buscar_por_id
        usuario = await buscar_por_id(db, concluido_por_id)
        if usuario:
            resp = PaneResponsavel(
                pane_id=pane_id,
                usuario_id=concluido_por_id,
                papel=usuario.funcao,
            )
            try:
                # Item #2: mesma janela de corrida de adicionar_responsavel —
                # o usuário pode ter sido adicionado como responsável por uma
                # chamada concorrente entre o check acima e este insert.
                async with db.begin_nested():
                    db.add(resp)
                    await db.flush()
                await db.refresh(resp, ["usuario"])
            except IntegrityError:
                pass  # já é responsável (inserido por outra transação) — ok, segue o fluxo

    await db.flush()
    await sincronizar_status_aeronave(db, pane.aeronave_id)

    # Item #16: só recarrega o que pode de fato ter mudado desde o load
    # inicial. `aeronave` foi mutada em memória (mesmo objeto identity-mapped)
    # por `sincronizar_status_aeronave`, sem precisar de refresh; `anexos`
    # nunca é tocado nesta função. `responsavel_conclusao` sempre precisa —
    # o FK `concluido_por_id` acabou de mudar. `responsaveis` só se um insert
    # foi tentado (com ou sem sucesso — bypassa a coleção via `db.add`).
    relacoes_a_recarregar = ["responsavel_conclusao"]
    if tentou_inserir_responsavel:
        relacoes_a_recarregar.append("responsaveis")
    await db.refresh(pane, relacoes_a_recarregar)
    return pane


async def mudar_oficinas(
    db: AsyncSession, pane_id: uuid.UUID, dados: PaneMudarOficina, usuario_id: uuid.UUID, escopo: Escopo
) -> PaneMudanca:
    """
    Passa a pane para outra oficina, ou deixa mais de uma com ela.

    O código não muda, e a oficina de origem continua podendo consultá-la. Sai da pane o
    responsável que não atua em nenhuma das novas.

    Raises:
        EntidadeNaoEncontradaError: pane inexistente ou de oficina sem acesso (404).
        ConflitoNegocioError: pane resolvida, oficina inativa ou nenhuma mudança (409).
    """
    from app.modules.auth.service import quem_atua

    pane = await _abrir(db, pane_id, escopo, alterar=True)
    if StatusPane(pane.status) != StatusPane.ABERTA:
        raise domain_exc.ConflitoNegocioError("Só a pane aberta muda de oficina.")
    escopo.exigir_ativas(dados.oficinas)
    antes, depois = pane.oficinas, set(dados.oficinas)
    if set(antes) == depois:
        raise domain_exc.ConflitoNegocioError(f"A pane já está com {' e '.join(antes)}.")

    pane.vinculos_oficina = [
        *(v for v in pane.vinculos_oficina if v.oficina in depois),
        *(PaneOficina(oficina=o) for o in sorted(depois - set(antes))),
    ]
    ficam = await quem_atua(db, [r.usuario_id for r in pane.responsaveis], depois)
    pane.responsaveis = [r for r in pane.responsaveis if r.usuario_id in ficam]
    mudanca = PaneMudanca(
        pane_id=pane.id, de=",".join(antes), para=",".join(pane.oficinas), motivo=dados.motivo, usuario_id=usuario_id
    )
    pane.mudancas.append(mudanca)
    await db.flush()
    await db.refresh(mudanca, ["usuario", "created_at"])
    return mudanca


async def excluir_pane(db: AsyncSession, pane_id: uuid.UUID, escopo: Escopo) -> Pane:
    """
    Realiza Soft Delete inativando a pane.

    COR-02: Verifica idempotência (pane já inativa).
    """
    pane = await _abrir(db, pane_id, escopo, alterar=True, incluir_inativos=True)
    if not pane.ativo:
        raise domain_exc.ConflitoNegocioError("Pane já está inativa.")
    pane.ativo = False
    await db.flush()
    await sincronizar_status_aeronave(db, pane.aeronave_id)
    return pane


async def restaurar_pane(db: AsyncSession, pane_id: uuid.UUID, escopo: Escopo) -> Pane:
    """
    Restaura uma pane que foi inativada via Soft Delete.
    """
    pane = await _abrir(db, pane_id, escopo, alterar=True, incluir_inativos=True)
    if pane.ativo:
        raise domain_exc.ConflitoNegocioError("Pane já está ativa.")
    pane.ativo = True
    await db.flush()
    await sincronizar_status_aeronave(
        db, pane.aeronave_id, pane_nova=pane.status == StatusPane.ABERTA.value
    )
    return pane


async def upload_anexo(
    db: AsyncSession,
    pane_id: uuid.UUID,
    escopo: Escopo,
    arquivo_bytes: bytes,
    nome_original: str,
    tipo_mime: str,
    *,
    is_background: bool = False,
) -> tuple[Anexo, bool]:
    """
    Faz upload e registra um anexo em uma pane.

    Algoritmo (SPECS §6 – Upload):
        1. Validar tipo (jpg, png, pdf)
        2. Validar tamanho (< MAX_UPLOAD_SIZE_MB)
        3. Gerar nome único (UUID + extensão)
        4. Armazenar no diretório de uploads
        5. Criar registro em anexos

    Se is_background=True e for uma imagem, registra "processando" e retorna
    (anexo, True) para que o chamador execute a otimização em background.

    Raises:
        EntidadeNaoEncontradaError: pane inexistente ou inativa (404).
        ValueError: tipo ou tamanho inválidos (422, tratado no router).
    """
    settings = get_settings()
    await _abrir(db, pane_id, escopo, alterar=True, relacoes=False)

    # Validar extensão
    nome_original = nome_original or "arquivo"
    extensao = os.path.splitext(nome_original)[1].lower()
    if extensao not in _EXTENSOES_PERMITIDAS:
        raise ValueError(
            f"Tipo de arquivo não permitido: '{extensao}'. "
            f"Permitidos: {_EXTENSOES_PERMITIDAS}"
        )

    # SEC-05: Validar MIME type real do conteúdo (não confiar na extensão) (AUD-09)
    mime_real = _detectar_mime_real(arquivo_bytes)

    if not mime_real:
        raise ValueError("Não foi possível identificar o tipo de arquivo de forma segura por sua assinatura.")

    if mime_real not in _MIMES_PERMITIDOS:
        raise ValueError(
            f"Conteúdo real do arquivo ({mime_real}) não é um tipo permitido. "
            f"Permitidos: {_MIMES_PERMITIDOS}"
        )

    # Item #31: extensão declarada e conteúdo real precisam ser coerentes
    if mime_real not in _EXTENSAO_MIME_MAP.get(extensao, set()):
        raise ValueError(
            f"A extensão '{extensao}' não corresponde ao conteúdo real do arquivo ({mime_real})."
        )

    # Validar tamanho
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(arquivo_bytes) > max_bytes:
        raise ValueError(
            f"Arquivo excede o tamanho máximo de {settings.max_upload_size_mb:g} MB."
        )

    from app.shared.core.enums import TipoAnexo
    is_image = extensao in {".jpg", ".jpeg", ".png", ".heic", ".heif"} or mime_real in {"image/jpeg", "image/png", "image/heic", "image/heif"}

    if is_image and is_background:        # Retorna placeholder para processamento em background (Etapa 5)
        anexo = Anexo(
            pane_id=pane_id,
            caminho_arquivo="processando",
            tipo=TipoAnexo.IMAGEM.value,
        )
        db.add(anexo)
        await db.flush()
        return anexo, True

    # Determinar tipo do anexo para arquivos normais / processamento síncrono
    tipo_anexo = TipoAnexo.IMAGEM if is_image else TipoAnexo.DOCUMENTO

    # Gerar nome único e salvar arquivo através do StorageService
    storage_svc = get_storage_service()
    caminho_salvo = await storage_svc.upload(arquivo_bytes, nome_original, mime_real)

    # Criar registro no banco
    anexo = Anexo(
        pane_id=pane_id,
        caminho_arquivo=caminho_salvo,
        tipo=tipo_anexo.value,
    )
    try:
        # Item #4 (relatorio_panes_service.md): se o registro não puder ser
        # persistido após o upload ter sucesso, o arquivo ficaria órfão no
        # storage sem nenhum registro apontando para ele — compensar.
        db.add(anexo)
        await db.flush()
    except Exception:
        await storage_svc.delete(caminho_salvo)
        raise
    return anexo, False


async def _atualizar_caminho_anexo_se_pendente(
    anexo_id: uuid.UUID,
    caminho_novo: str,
    *,
    arquivo_para_limpar: str | None = None,
) -> bool:
    """Atualiza o caminho do anexo somente se ele ainda estiver 'processando'.

    Item #34 (relatorio_panes_service.md): sem esta checagem, um anexo
    excluído (ou já atualizado por outra execução) enquanto o background task
    rodava seria "ressuscitado" com o caminho novo. Quando o anexo não está
    mais pendente e `arquivo_para_limpar` foi informado, o arquivo recém
    enviado é removido do storage para não ficar órfão.

    Returns:
        True se o anexo foi atualizado; False se a atualização foi descartada.
    """
    from app.bootstrap.database import get_session_factory

    SessionMaker = get_session_factory()
    async with SessionMaker() as session:
        result = await session.execute(select(Anexo).where(Anexo.id == anexo_id))
        anexo = result.scalar_one_or_none()
        if anexo and anexo.caminho_arquivo == "processando":
            anexo.caminho_arquivo = caminho_novo
            await session.commit()
            return True

    if arquivo_para_limpar:
        storage_svc = get_storage_service()
        await storage_svc.delete(arquivo_para_limpar)
    return False


async def processar_imagem_background(
    anexo_id: uuid.UUID,
    arquivo_bytes: bytes,
    nome_original: str,
    content_type_informado_pelo_cliente: str,
) -> None:
    """
    Tarefa em background para otimização de imagem via imgdiet. (IMGDIET - Etapa 4 e 5)
    Processa e salva o arquivo otimizado no Storage, atualizando o Anexo.

    RISCO-04: `content_type_informado_pelo_cliente` vem direto do header
    HTTP do upload e nunca é verificado contra o conteúdo real — não pode
    ser usado como Content-Type do objeto salvo no storage (um arquivo
    poliglota com Content-Type forjado, servido de volta com esse mesmo
    Content-Type via R2, é um XSS armazenado). Existe só para log; o
    caminho de fallback abaixo recalcula o MIME real a partir dos bytes.
    """
    import asyncio
    from app.shared.services.image.pipeline import process_image

    try:
        # 1. Processar a imagem fora do event loop, uma por vez
        webp_bytes = await asyncio.get_running_loop().run_in_executor(
            _FILA_DE_FOTOS, partial(process_image, arquivo_bytes, filename_hint=nome_original)
        )

        # 2. Upload para Storage do arquivo otimizado
        storage_svc = get_storage_service()
        novo_nome = os.path.splitext(nome_original)[0] + ".webp"
        caminho_salvo = await storage_svc.upload(webp_bytes, novo_nome, "image/webp")

        # 3. Atualizar caminho no banco de dados (só se o anexo ainda existir e estiver pendente)
        await _atualizar_caminho_anexo_se_pendente(
            anexo_id, caminho_salvo, arquivo_para_limpar=caminho_salvo
        )
    except Exception as exc:
        logger.error("Falha ao processar imagem %s em background: %s", nome_original, exc)
        # Lógica de Fallback (Etapa 4): salva a original em caso de erro
        try:
            storage_svc = get_storage_service()
            # RISCO-04: recalcula o MIME real a partir dos bytes (mesma
            # lógica do caminho síncrono) em vez de confiar no Content-Type
            # do cliente.
            mime_real = _detectar_mime_real(arquivo_bytes) or "application/octet-stream"
            caminho_salvo = await storage_svc.upload(arquivo_bytes, nome_original, mime_real)
            await _atualizar_caminho_anexo_se_pendente(
                anexo_id, caminho_salvo, arquivo_para_limpar=caminho_salvo
            )
        except Exception as fallback_exc:
            logger.error("Falha no fallback de upload da imagem %s: %s", nome_original, fallback_exc)
            # Etapa 6: Se tudo falhar, marcar como ERRO para não travar a UI em "processando"
            try:
                await _atualizar_caminho_anexo_se_pendente(anexo_id, "ERRO")
            except Exception as final_exc:
                logger.error("Erro crítico: não foi possível nem marcar o anexo %s como ERRO: %s", anexo_id, final_exc)


async def limpar_anexos_processando_antigos(db: AsyncSession, minutos_limite: int = 30) -> int:
    """Marca como 'ERRO' anexos presos em 'processando' além do limite de tempo.

    Item #5 (relatorio_panes_service.md): `BackgroundTasks` do FastAPI não é
    durável — se o processo reiniciar entre o registro do placeholder
    "processando" e a execução da task, os bytes originais se perdem e o
    anexo fica eternamente pendente. Esta é a mitigação mínima recomendada
    pelo relatório (job de limpeza); a solução definitiva exigiria persistir
    o arquivo original antes de otimizar, ou uma fila durável (Celery/ARQ/RQ).

    Chamada periodicamente por `app.bootstrap.tasks.anexos_travados_cleanup_task`.

    Args:
        minutos_limite: idade mínima (em minutos) para considerar um anexo
            "processando" como travado.

    Returns:
        Quantidade de anexos marcados como ERRO.
    """
    from datetime import timedelta

    limite = datetime.now(timezone.utc) - timedelta(minutes=minutos_limite)
    result = await db.execute(
        select(Anexo).where(
            Anexo.caminho_arquivo == "processando",
            Anexo.created_at < limite,
        )
    )
    travados = list(result.scalars().all())
    for anexo in travados:
        anexo.caminho_arquivo = "ERRO"

    if travados:
        await db.flush()
    return len(travados)


async def listar_anexos(db: AsyncSession, pane_id: uuid.UUID, escopo: Escopo) -> list[Anexo]:
    """Lista todos os anexos de uma pane ativa.

    MELHORIA-17: antes não validava existência/estado da pane — um
    `pane_id` de pane soft-deleted (ou inexistente) retornava 200 com lista
    vazia em vez de 404, divergindo de `buscar_pane`.

    Raises:
        EntidadeNaoEncontradaError: pane inexistente ou inativa (404).
    """
    await _abrir(db, pane_id, escopo, relacoes=False)

    result = await db.execute(
        select(Anexo).where(Anexo.pane_id == pane_id).order_by(Anexo.created_at)
    )
    return list(result.scalars().all())


async def buscar_anexo(
    db: AsyncSession,
    pane_id: uuid.UUID,
    anexo_id: uuid.UUID,
    escopo: Escopo,
    *,
    alterar: bool = False,
    incluir_inativos: bool = False,
) -> Anexo:
    """Busca um anexo de uma pane, opcionalmente incluindo panes inativas.

    Raises:
        EntidadeNaoEncontradaError: anexo ou pane inexistente, ou de oficina sem acesso (404).
    """
    mensagem = "Anexo não encontrado."
    await _abrir(
        db, pane_id, escopo, alterar=alterar, incluir_inativos=incluir_inativos, relacoes=False, mensagem=mensagem
    )
    anexo = await db.scalar(select(Anexo).where(Anexo.id == anexo_id, Anexo.pane_id == pane_id))
    if anexo is None:
        raise domain_exc.EntidadeNaoEncontradaError(mensagem)
    return anexo


async def excluir_anexo(
    db: AsyncSession,
    pane_id: uuid.UUID,
    anexo_id: uuid.UUID,
    escopo: Escopo,
) -> bool:
    """
    Remove um anexo do banco e deleta o arquivo físico.

    Item #4 (relatorio_panes_service.md): o banco é a fonte de verdade — o
    registro é removido primeiro. Se a exclusão física falhar depois, ela é
    apenas logada (não interrompe a operação): um arquivo órfão no storage é
    preferível a um registro no banco apontando para um arquivo que o usuário
    já não pode ver nem re-tentar excluir pela UI.
    """
    anexo = await buscar_anexo(db, pane_id, anexo_id, escopo, alterar=True)
    caminho_arquivo = anexo.caminho_arquivo

    await db.delete(anexo)
    await db.flush()

    if caminho_arquivo and caminho_arquivo not in ["processando", "ERRO"]:
        storage_svc = get_storage_service()
        try:
            sucesso = await storage_svc.delete(caminho_arquivo)
            if not sucesso:
                logger.warning(
                    "Falha ao excluir arquivo físico do anexo %s (caminho=%s): storage retornou False.",
                    anexo_id, caminho_arquivo,
                )
        except Exception as exc:
            logger.warning(
                "Falha ao excluir arquivo físico do anexo %s (caminho=%s): %s",
                anexo_id, caminho_arquivo, exc,
            )

    return True


async def obter_url_anexo(caminho_relativo: str) -> str:
    """
    Retorna a URL assinada (R2) ou caminho relativo (Local) para o anexo.
    """
    storage_svc = get_storage_service()
    return await storage_svc.get_url(caminho_relativo)


async def _ja_e_responsavel(db: AsyncSession, pane_id: uuid.UUID, usuario_id: uuid.UUID) -> bool:
    """Verifica se o usuário já consta como responsável pela pane."""
    result = await db.execute(
        select(PaneResponsavel).where(
            PaneResponsavel.pane_id == pane_id,
            PaneResponsavel.usuario_id == usuario_id,
        )
    )
    return result.scalar_one_or_none() is not None


async def adicionar_responsavel(
    db: AsyncSession,
    pane_id: uuid.UUID,
    dados: AdicionarResponsavel,
    escopo: Escopo,
) -> PaneResponsavel:
    """
    Vincula um responsável a uma pane com papel definido.

    Raises:
        EntidadeNaoEncontradaError: pane ou usuário inexistente (404).
        ConflitoNegocioError: usuário já é responsável por esta pane (409) —
            verificação prévia ou, em caso de requisições concorrentes,
            violação da constraint UNIQUE; ou militar que não atua em
            nenhuma das oficinas que estão com a pane.
    """
    pane = await _abrir(db, pane_id, escopo, alterar=True, relacoes=False)

    # Verificar duplicidade (mensagem amigável no caso comum; a constraint
    # UNIQUE(pane_id, usuario_id) é a rede de segurança para o caso concorrente)
    if await _ja_e_responsavel(db, pane_id, dados.usuario_id):
        raise domain_exc.ConflitoNegocioError("Usuário já é responsável por esta pane.")

    usuario = await _buscar_responsavel(db, dados.usuario_id, pane.oficinas)

    responsavel = PaneResponsavel(
        pane_id=pane_id,
        usuario_id=dados.usuario_id,
        papel=usuario.funcao,
    )
    try:
        # Item #2 (relatorio_panes_service.md): SAVEPOINT + IntegrityError cobre
        # a janela de corrida entre a checagem acima e este insert (TOCTOU).
        async with db.begin_nested():
            db.add(responsavel)
            await db.flush()
    except IntegrityError as exc:
        raise domain_exc.ConflitoNegocioError("Usuário já é responsável por esta pane.") from exc

    # Refresh 'usuario' para garantir que o trigrama esteja carregado para o schema Pydantic
    await db.refresh(responsavel, ["usuario"])

    return responsavel


async def listar_sistemas_ata(db: AsyncSession, escopo: Escopo) -> list[tuple[SistemaAta, bool]]:
    """Sistemas ATA ativos, com a marca de mais usado: primeiro os cinco que a oficina
    mais usou nas panes que abriu, depois os outros, por número."""
    sistemas = (
        await db.scalars(select(SistemaAta).where(SistemaAta.ativo.is_(True)).order_by(SistemaAta.codigo))
    ).all()
    mais_usados = (
        await db.scalars(
            select(Pane.sistema_ata_id)
            .join(SistemaAta, SistemaAta.id == Pane.sistema_ata_id)
            .where(
                Pane.oficina_origem.in_(escopo.atuacao_visivel), Pane.ativo.is_(True), SistemaAta.ativo.is_(True)
            )
            .group_by(Pane.sistema_ata_id, SistemaAta.codigo)
            .order_by(func.count().desc(), SistemaAta.codigo)
            .limit(5)
        )
    ).all()
    por_id = {s.id: s for s in sistemas}
    return [(por_id[i], True) for i in mais_usados] + [(s, False) for s in sistemas if s.id not in mais_usados]


async def oficinas_com_pane_aberta(db: AsyncSession, escopo: Escopo) -> dict[uuid.UUID, tuple[list[str], bool]]:
    """
    Por aeronave: as oficinas com pane aberta que a pessoa pode ver, e se há pane aberta
    só com oficinas que ela não vê. O seletor da tela não entra: a aeronave é das duas.
    """
    permitidas = escopo.permitidas(Janela.PANES)
    panes = await db.scalars(
        select(Pane).where(Pane.status == StatusPane.ABERTA.value, Pane.ativo.is_(True))
    )
    achadas: dict[uuid.UUID, tuple[set[str], bool]] = {}
    for pane in panes:
        oficinas, em_outra = achadas.get(pane.aeronave_id, (set(), False))
        vistas = {o for o in pane.oficinas if o in permitidas}
        achadas[pane.aeronave_id] = (oficinas | vistas, em_outra or not vistas)
    return {id_: ([o for o in permitidas if o in vistas], em_outra) for id_, (vistas, em_outra) in achadas.items()}

