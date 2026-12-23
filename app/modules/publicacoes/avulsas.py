"""
app/modules/publicacoes/avulsas.py
Regras de negócio do acervo B — BO/BS/NPO/BT.

Independente do M1: fala só com o banco principal, nunca com `catalog.db`
nem `pypdfium2`. `service.py` cobre o acervo A (manuais) e o transversal
(auditoria); este arquivo cobre cadastro, vigência, substituição e busca por
metadados das publicações avulsas.
"""

from __future__ import annotations

import logging
import re
import uuid

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.aeronaves.models import Aeronave
from app.modules.publicacoes import schemas
from app.modules.publicacoes.models import (
    PublicacaoAvulsa,
    PublicacaoAvulsaAeronave,
    PublicacaoAvulsaAnexo,
)
from app.shared.core import exceptions as domain_exc
from app.shared.core.db_utils import contem_texto
from app.shared.core.enums import StatusPublicacaoAvulsa, TipoPublicacao

logger = logging.getLogger(__name__)

# Mesmo precedente de `inspecoes/service.py:36` — teto defensivo aplicado no
# service, não só no `Query` do router, porque scripts também podem chamar
# estas funções sem passar pelo FastAPI.
LIMITE_MAXIMO_LISTAGEM = 100


def construir_snippet(texto: str, termo: str, *, janela: int = 60) -> str:
    """
    Trecho de `texto` ao redor da primeira ocorrência de `termo`, com o termo
    delimitado por sentinelas `\\x02`/`\\x03` — mesma receita do `catalog.db`
    (`search.py`), nunca `<mark>` cru.

    `ementa`/`titulo` são entrada de usuário e vão direto para a resposta da
    API de busca — é o mesmo risco que o snippet do acervo A tem (achado B8),
    só que aqui o texto nem passa por FTS: a busca é `ILIKE` no banco
    principal. O cliente escapa a resposta inteira e só então troca os
    sentinelas por `<mark>` (mesma função `snippetSeguro` de `publicacoes.js`,
    reaproveitada para os dois acervos).
    """
    match = re.search(re.escape(termo), texto, re.IGNORECASE)
    if match is None:
        return texto[:120]

    inicio = max(0, match.start() - janela)
    fim = min(len(texto), match.end() + janela)
    prefixo = "…" if inicio > 0 else ""
    sufixo = "…" if fim < len(texto) else ""
    trecho = (
        texto[inicio:match.start()]
        + "\x02" + texto[match.start():match.end()] + "\x03"
        + texto[match.end():fim]
    )
    return f"{prefixo}{trecho}{sufixo}"


async def _trocar_aplicabilidade(
    db: AsyncSession, avulsa_id: uuid.UUID, aeronaves: list[uuid.UUID]
) -> None:
    """Grava as aeronaves a que a publicação se aplica. Lista vazia = frota inteira (LC-85)."""
    ids = set(aeronaves)
    existentes = set(
        (await db.execute(select(Aeronave.id).where(Aeronave.id.in_(ids)))).scalars()
    )
    if ids - existentes:
        raise domain_exc.EntidadeNaoEncontradaError("Uma das aeronaves escolhidas não existe.")
    await db.execute(
        delete(PublicacaoAvulsaAeronave).where(PublicacaoAvulsaAeronave.avulsa_id == avulsa_id)
    )
    db.add_all(PublicacaoAvulsaAeronave(avulsa_id=avulsa_id, aeronave_id=x) for x in ids)
    await db.flush()


async def _gravar_sem_repetir(db: AsyncSession, avulsa: PublicacaoAvulsa) -> None:
    """`UniqueConstraint(tipo, numero, ano)` é a defesa contra duplicata; checar antes abriria
    uma corrida entre a consulta e a gravação."""
    nome = f"{avulsa.tipo.value} {avulsa.numero}/{avulsa.ano}"
    try:
        async with db.begin_nested():
            db.add(avulsa)
            await db.flush()
    except IntegrityError as exc:
        raise domain_exc.ConflitoNegocioError(
            f"Já existe {nome} cadastrado, talvez entre os excluídos."
        ) from exc


async def criar_avulsa(
    db: AsyncSession, dados: schemas.PublicacaoAvulsaCreate, *, usuario_id: uuid.UUID
) -> PublicacaoAvulsa:
    """Cadastra uma publicação avulsa."""
    avulsa = PublicacaoAvulsa(
        **dados.model_dump(exclude={"aplicabilidade"}), cadastrada_por_id=usuario_id
    )
    await _gravar_sem_repetir(db, avulsa)
    await _trocar_aplicabilidade(db, avulsa.id, dados.aplicabilidade)
    return await obter_avulsa(db, avulsa.id)


async def obter_avulsa(
    db: AsyncSession, avulsa_id: uuid.UUID, *, incluir_inativas: bool = False
) -> PublicacaoAvulsa:
    """Publicação com anexos, aeronaves e sucessora. 404 se não existir (ou inativa)."""
    query = (
        select(PublicacaoAvulsa)
        .options(
            selectinload(PublicacaoAvulsa.anexos),
            selectinload(PublicacaoAvulsa.aeronaves).selectinload(PublicacaoAvulsaAeronave.aeronave),
            selectinload(PublicacaoAvulsa.sucessora),
        )
        .where(PublicacaoAvulsa.id == avulsa_id)
        .execution_options(populate_existing=True)  # recarrega o que acabou de ser gravado
    )
    if not incluir_inativas:
        query = query.where(PublicacaoAvulsa.ativo.is_(True))

    avulsa = (await db.execute(query)).scalar_one_or_none()
    if avulsa is None:
        raise domain_exc.EntidadeNaoEncontradaError("Publicação não encontrada.")
    return avulsa


async def _conferir_sucessora(
    db: AsyncSession, avulsa_id: uuid.UUID, sucessora_id: uuid.UUID | None
) -> None:
    """A sucessora existe, está ativa e não é a própria nem uma que esta já substituiu."""
    if sucessora_id is None:
        raise domain_exc.ConflitoNegocioError(
            "Substituição exige o id da publicação que sucede esta."
        )
    vistas = set()
    proxima: uuid.UUID | None = sucessora_id
    while proxima is not None and proxima not in vistas:
        if proxima == avulsa_id:
            raise domain_exc.ConflitoNegocioError(
                "Uma publicação não pode ser substituída por ela mesma, nem por uma que ela substituiu."
            )
        vistas.add(proxima)
        # só a escolhida precisa estar ativa; as seguintes servem para achar o laço
        proxima = (
            await obter_avulsa(db, proxima, incluir_inativas=proxima != sucessora_id)
        ).substituida_por_id


async def atualizar_avulsa(
    db: AsyncSession, avulsa_id: uuid.UUID, dados: schemas.PublicacaoAvulsaUpdate
) -> PublicacaoAvulsa:
    """
    Correção de metadados e/ou transição de vigência.

    Substituir (`status=SUBSTITUIDO`) exige `substituida_por_id`: sem isso, quem abre a
    publicação antiga não chega à que vale.
    """
    avulsa = await obter_avulsa(db, avulsa_id)
    if dados.status_novo == StatusPublicacaoAvulsa.SUBSTITUIDO:
        await _conferir_sucessora(db, avulsa_id, dados.substituida_por_id)
        avulsa.substituida_por_id = dados.substituida_por_id
    elif dados.status_novo is not None:
        avulsa.substituida_por_id = None
    if dados.status_novo is not None:
        avulsa.status = dados.status_novo

    simples = dados.model_dump(
        exclude_unset=True, exclude={"status_novo", "substituida_por_id", "aplicabilidade"}
    )
    for campo, valor in simples.items():
        if valor is not None or campo == "sistema_ata_id":
            setattr(avulsa, campo, valor)
    await _gravar_sem_repetir(db, avulsa)
    if dados.aplicabilidade is not None:
        await _trocar_aplicabilidade(db, avulsa_id, dados.aplicabilidade)
    return await obter_avulsa(db, avulsa_id)


async def excluir_avulsa(db: AsyncSession, avulsa_id: uuid.UUID) -> None:
    """Soft delete (D-S6) — a linha nunca é removida, só marcada `ativo=False`."""
    avulsa = await obter_avulsa(db, avulsa_id)
    avulsa.ativo = False
    await db.flush()


async def buscar_avulsas(
    db: AsyncSession,
    *,
    numero: str | None = None,
    ano: int | None = None,
    tipo: TipoPublicacao | None = None,
    status_filtro: StatusPublicacaoAvulsa | None = None,
    ata_codigo: str | None = None,
    texto: str | None = None,
    incluir_inativas: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[PublicacaoAvulsa]]:
    """
    Busca por metadados — número, ano, tipo, ATA (join com `sistemas_ata`) e
    texto livre em `titulo`/`ementa`. `contem_texto` ignora acento e caixa (LC-94) e
    não deixa `%`/`_` digitados pelo usuário virarem curinga (SEC-07).
    """
    limit = min(max(limit, 1), LIMITE_MAXIMO_LISTAGEM)
    offset = max(offset, 0)

    condicoes = []
    if not incluir_inativas:
        condicoes.append(PublicacaoAvulsa.ativo.is_(True))
    if numero:
        condicoes.append(contem_texto(PublicacaoAvulsa.numero, numero))
    if ano:
        condicoes.append(PublicacaoAvulsa.ano == ano)
    if tipo:
        condicoes.append(PublicacaoAvulsa.tipo == tipo)
    if status_filtro:
        condicoes.append(PublicacaoAvulsa.status == status_filtro)
    if texto:
        condicoes.append(
            or_(
                contem_texto(PublicacaoAvulsa.titulo, texto),
                contem_texto(PublicacaoAvulsa.ementa, texto),
            )
        )

    query = select(PublicacaoAvulsa)
    count_query = select(func.count(PublicacaoAvulsa.id))
    if ata_codigo:
        from app.modules.panes.models import SistemaAta

        query = query.join(SistemaAta, SistemaAta.id == PublicacaoAvulsa.sistema_ata_id)
        count_query = count_query.join(
            SistemaAta, SistemaAta.id == PublicacaoAvulsa.sistema_ata_id
        )
        condicoes.append(SistemaAta.codigo == ata_codigo)

    for condicao in condicoes:
        query = query.where(condicao)
        count_query = count_query.where(condicao)

    total = (await db.execute(count_query)).scalar_one()
    resultados = (
        await db.execute(
            query.order_by(PublicacaoAvulsa.data_recebimento.desc())
            .limit(limit)
            .offset(offset)
        )
    ).scalars().all()
    return total, list(resultados)


async def adicionar_anexo(
    db: AsyncSession,
    avulsa_id: uuid.UUID,
    *,
    conteudo: bytes,
    nome_original: str,
    principal: bool = False,
) -> PublicacaoAvulsaAnexo:
    """
    Registra um anexo já validado e já enviado ao storage.

    Deliberadamente recebe `conteudo`/`nome_original` (não `UploadFile`): a
    validação de MIME/tamanho e o upload em si acontecem no router, que é
    quem tem acesso a `StorageService` e ao limite configurado — esta função
    só grava o resultado no catálogo. Mantém `avulsas.py` livre de I/O de
    storage, que já tem seu próprio ponto único (`shared/core/storage.py`).
    """
    from app.shared.core.storage import get_storage_service

    await obter_avulsa(db, avulsa_id)  # 404 se não existir/inativa

    storage = get_storage_service()
    file_key = await storage.upload(conteudo, nome_original, "application/pdf")

    if principal:  # só um abre por padrão
        await db.execute(
            update(PublicacaoAvulsaAnexo)
            .where(PublicacaoAvulsaAnexo.avulsa_id == avulsa_id)
            .values(principal=False)
        )
    anexo = PublicacaoAvulsaAnexo(
        avulsa_id=avulsa_id,
        file_key=file_key,
        nome_original=nome_original,
        tamanho_bytes=len(conteudo),
        principal=principal,
    )
    db.add(anexo)
    await db.flush()
    return anexo


async def obter_anexo(
    db: AsyncSession, avulsa_id: uuid.UUID, anexo_id: uuid.UUID
) -> PublicacaoAvulsaAnexo:
    anexo = (
        await db.execute(
            select(PublicacaoAvulsaAnexo).where(
                PublicacaoAvulsaAnexo.id == anexo_id,
                PublicacaoAvulsaAnexo.avulsa_id == avulsa_id,
            )
        )
    ).scalar_one_or_none()
    if anexo is None:
        raise domain_exc.EntidadeNaoEncontradaError("Anexo não encontrado.")
    return anexo
