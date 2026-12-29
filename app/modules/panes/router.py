"""
app/panes/router.py
Endpoints de gestão de panes aeronáuticas.
"""

import asyncio
import uuid
from datetime import date
from pathlib import Path

from fastapi import APIRouter, HTTPException, File, Request, UploadFile, Query, status, BackgroundTasks
from fastapi.responses import FileResponse, RedirectResponse, Response
from app.shared.exporter import gerar_csv, gerar_xlsx
from app.shared.core.limiter import limiter
from app.shared.core.tempo import para_local

from app.modules.panes import schemas, service
from app.bootstrap.dependencies import (
    DBSession, CurrentUser, EncarregadoInspetorOuAdmin, EncarregadoOuAdmin, EscopoAtual, ensure_role,
)
from app.modules.panes.models import Pane
from app.shared.core.escopo import Escopo

router = APIRouter()


def _pane_out(pane: Pane, escopo: Escopo) -> schemas.PaneOut:
    saida = schemas.PaneOut.model_validate(pane)
    saida.pode_atuar = escopo.pode_atuar(*pane.oficinas)
    return saida


@router.get(
    "/sistemas",
    response_model=list[schemas.SistemaAtaOpcao],
    summary="Listar Sistemas ATA ativos",
)
async def listar_sistemas_ata(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
) -> list[schemas.SistemaAtaOpcao]:
    """Sistemas ATA para formulários: os cinco mais usados pela oficina e depois os outros, por número.
    `?oficina=` diz a oficina da pane que está sendo aberta."""
    return [
        schemas.SistemaAtaOpcao.model_validate(s).model_copy(update={"mais_usado": mais_usado})
        for s, mais_usado in await service.listar_sistemas_ata(db, escopo)
    ]


@router.post(
    "/",
    response_model=schemas.PaneOut,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar nova pane (RF-07, RF-08)",
)
async def criar_pane(
    dados: schemas.PaneCreate,
    db: DBSession,
    usuario_atual: CurrentUser,
    escopo: EscopoAtual,
) -> schemas.PaneOut:
    """Abre uma nova pane vinculada a uma aeronave. Status inicial = ABERTA.

    MELHORIA-06: o "safety net" de SQL direto que recalculava e sobrescrevia
    o status da aeronave aqui foi removido — `service.criar_pane` já chama
    `sincronizar_status_aeronave`, que é a única fonte de verdade dessa
    regra. Mantê-lo aqui duplicava a lógica de negócio no router (precisando
    ser atualizado manualmente a cada mudança na regra) sem cobrir nenhum
    cenário que o service não cobrisse.
    """
    pane = await service.criar_pane(db, dados, usuario_atual.id, escopo)
    return _pane_out(pane, escopo)


@router.get(
    "/",
    response_model=list[schemas.PaneListItem],
    summary="Listar panes (RF-03, RF-06)",
)
async def listar_panes(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    response: Response,
    texto: str | None = Query(default=None),
    # RISCO-11: parâmetro renomeado para não sombrear `fastapi.status`
    # importado neste módulo (usado em `status.HTTP_*` nos outros
    # handlers) — `alias="status"` preserva a query string `?status=` já
    # usada pelo frontend.
    status_filtro: schemas.StatusPane | None = Query(default=None, alias="status"),
    aeronave_id: uuid.UUID | None = Query(default=None),
    data_inicio: date | None = Query(default=None),
    data_fim: date | None = Query(default=None),
    excluidas: bool = Query(default=False),
    passadas: bool = Query(default=False, description="Só as que a oficina abriu e passou para outra"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[schemas.PaneListItem]:
    """Lista panes com filtros opcionais (texto, status, aeronave, data) e paginação.
    O total do filtro vai no cabeçalho `X-Total-Count`."""
    filtros = schemas.FiltroPane(
        texto=texto,
        status=status_filtro,
        aeronave_id=aeronave_id,
        data_inicio=data_inicio,
        data_fim=data_fim,
        excluidas=excluidas,
        passadas=passadas,
        skip=skip,
        limit=limit,
    )
    panes = await service.listar_panes(db, filtros, escopo)
    response.headers["X-Total-Count"] = str(await service.contar_panes(db, filtros, escopo))
    resposta = []
    for pane in panes:
        item = schemas.PaneListItem.model_validate(pane)
        item.pode_atuar = escopo.pode_atuar(*pane.oficinas)
        resposta.append(item)
    return resposta


@router.get(
    "/export",
    summary="Exportar relatório de panes (CSV/XLSX)",
)
@limiter.limit("10/minute")
async def exportar_panes(
    request: Request,
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    fmt: str = Query("csv", alias="format", pattern="^(csv|xlsx)$"),
    texto: str | None = Query(default=None),
    status_filtro: schemas.StatusPane | None = Query(default=None, alias="status"),
    aeronave_id: uuid.UUID | None = None,
    data_inicio: date | None = Query(default=None),
    data_fim: date | None = Query(default=None),
    passadas: bool = Query(default=False),
):
    """Exporta relatórios de panes em formato CSV ou XLSX.

    BUG-01: usava `schemas.PaneFilter`, uma classe inexistente — toda
    chamada retornava 500. Corrigido para `schemas.FiltroPane`.
    """
    limit_export = 1000
    filtros = schemas.FiltroPane(
        texto=texto,
        status=status_filtro,
        aeronave_id=aeronave_id,
        data_inicio=data_inicio,
        data_fim=data_fim,
        passadas=passadas,
        skip=0,
        limit=limit_export,
    )
    panes = await service.listar_panes(db, filtros, escopo)

    headers = ["Código", "Aeronave", "Status", "Descrição", "Data Abertura", "Data Conclusão"]
    rows = []
    for pane in panes:
        anv = pane.aeronave.matricula if pane.aeronave else ""
        desc = pane.descricao or ""
        dt_ab = para_local(pane.data_abertura).strftime("%d/%m/%Y %H:%M") if pane.data_abertura else ""
        dt_con = para_local(pane.data_conclusao).strftime("%d/%m/%Y %H:%M") if pane.data_conclusao else ""
        rows.append([pane.codigo, anv, pane.status, desc, dt_ab, dt_con])

    # RISCO-10: sem contagem total disponível, sinaliza truncamento via
    # heurística (bateu no teto do limite fixo de exportação) em vez de
    # entregar um relatório cortado sem qualquer indicação ao usuário.
    extra_headers = {}
    if len(rows) >= limit_export:
        extra_headers["X-Export-Truncated"] = "true"

    if fmt == "xlsx":
        content = gerar_xlsx("Panes", headers, rows)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": 'attachment; filename="relatorio_panes.xlsx"',
                **extra_headers,
            }
        )
    else:
        content_str = gerar_csv(headers, rows)
        return Response(
            content=content_str.encode("utf-8-sig"),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="relatorio_panes.csv"',
                **extra_headers,
            }
        )


@router.get(
    "/{pane_id}",
    response_model=schemas.PaneOut,
    summary="Detalhar pane (RF-09)",
)
async def buscar_pane(
    pane_id: uuid.UUID,
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
) -> schemas.PaneOut:
    """Retorna dados completos da pane com anexos, responsáveis e mudanças de oficina."""
    return _pane_out(await service.buscar_pane(db, pane_id, escopo, incluir_inativos=True), escopo)


@router.put(
    "/{pane_id}",
    response_model=schemas.PaneOut,
    summary="Editar pane (RF-10, RF-11)",
)
async def editar_pane(
    pane_id: uuid.UUID,
    dados: schemas.PaneUpdate,
    db: DBSession,
    usuario_atual: CurrentUser,
    escopo: EscopoAtual,
) -> schemas.PaneOut:
    """Edita descrição, comentários e/ou sistema ATA. RN-03: apenas panes abertas.

    BUG-02/RISCO-05: resolver a pane (status=RESOLVIDA) não é mais aceito
    por este endpoint — `service.editar_pane` rejeita com 409 para
    qualquer usuário, direcionando para `POST /{pane_id}/concluir`. Isso
    fecha, ao mesmo tempo, a divergência de efeitos colaterais entre os
    dois caminhos de conclusão (BUG-02) e a checagem de papel que faltava
    para esse caminho (RISCO-05) — ninguém mais consegue resolver por aqui,
    independente de papel.

    Item #24 (relatorio_panes_service.md): o service levanta exceções de
    domínio (`EntidadeNaoEncontradaError`/`ConflitoNegocioError`), que já
    carregam o status HTTP correto — sem string-matching de mensagem aqui.
    """
    if dados.descricao is not None or "sistema_ata_id" in dados.model_fields_set:
        ensure_role(usuario_atual, "ENCARREGADO", "INSPETOR", "ADMINISTRADOR")

    return _pane_out(await service.editar_pane(db, pane_id, dados, escopo), escopo)


@router.post(
    "/{pane_id}/concluir",
    response_model=schemas.PaneOut,
    summary="Concluir pane (RF-12, RF-13)",
)
async def concluir_pane(
    pane_id: uuid.UUID,
    dados: schemas.PaneConcluir,
    db: DBSession,
    usuario_atual: CurrentUser,
    escopo: EscopoAtual,
) -> schemas.PaneOut:
    """Conclui a pane. Preenche data_conclusao automaticamente (RN-04).

    MELHORIA-06/07: o "safety net" de SQL direto que recalculava o status
    da aeronave (INSPECAO/DISPONIVEL) foi removido daqui — `service.
    concluir_pane` já chama `sincronizar_status_aeronave`, a única fonte de
    verdade dessa regra. O bloco duplicava a lógica de negócio no router
    (haveria que ser mantido em sincronia manualmente a cada mudança futura
    na regra) e exigia uma busca extra da pane só para alimentá-lo, que
    também foi removida.

    Item #24 (relatorio_panes_service.md): o service levanta exceções de
    domínio (`EntidadeNaoEncontradaError`/`ConflitoNegocioError`), que já
    carregam o status HTTP correto — sem string-matching de mensagem aqui.
    """
    # RN: MANTENEDOR, ENCARREGADO, INSPETOR e ADMIN podem concluir.
    ensure_role(usuario_atual, "MANTENEDOR", "ENCARREGADO", "INSPETOR", "ADMINISTRADOR")

    pane = await service.concluir_pane(
        db, pane_id, usuario_atual.id, dados.observacao_conclusao, escopo, dados.oficina
    )
    return _pane_out(pane, escopo)


@router.post(
    "/{pane_id}/oficinas",
    response_model=schemas.PaneMudancaOut,
    summary="Mudar a oficina da pane",
)
async def mudar_oficinas(
    pane_id: uuid.UUID,
    dados: schemas.PaneMudarOficina,
    db: DBSession,
    usuario_atual: EncarregadoInspetorOuAdmin,
    escopo: EscopoAtual,
) -> schemas.PaneMudancaOut:
    """Passa a pane para outra oficina ou deixa mais de uma com ela, com o que já foi testado.

    Devolve só a mudança: quem passa a pane adiante pode deixar de vê-la."""
    mudanca = await service.mudar_oficinas(db, pane_id, dados, usuario_atual.id, escopo)
    return schemas.PaneMudancaOut.model_validate(mudanca)


@router.post(
    "/{pane_id}/anexos",
    response_model=schemas.AnexoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Upload de anexo com processamento em background (RF-11)",
)
async def upload_anexo(
    pane_id: uuid.UUID,
    db: DBSession,
    usuario_atual: CurrentUser,
    escopo: EscopoAtual,
    background_tasks: BackgroundTasks,
    arquivo: UploadFile = File(description="Imagem (jpg/png) ou documento"),
) -> schemas.AnexoOut:
    ensure_role(usuario_atual, "MANTENEDOR", "ENCARREGADO", "INSPETOR", "ADMINISTRADOR")
    from app.bootstrap.config import get_settings
    from app.shared.core.file_validators import validate_file_upload, ler_upload_com_limite
    await validate_file_upload(arquivo)

    max_bytes = int(get_settings().max_upload_size_mb * 1024 * 1024)
    conteudo = await ler_upload_com_limite(arquivo, max_bytes)
    filename = arquivo.filename or "unknown"
    content_type = arquivo.content_type or "application/octet-stream"
    try:
        anexo, precisa_bg = await service.upload_anexo(
            db, pane_id, escopo, conteudo, filename, content_type, is_background=True
        )
        if precisa_bg:
            # A tarefa abre outra sessão e precisa achar o anexo gravado. O
            # commit do get_db só roda antes dela até o FastAPI 0.117 (LC-25).
            await db.commit()
            background_tasks.add_task(
                service.processar_imagem_background,
                anexo.id,
                conteudo,
                filename,
                content_type
            )
        return schemas.AnexoOut.model_validate(anexo)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.get(
    "/{pane_id}/anexos",
    response_model=list[schemas.AnexoOut],
    summary="Listar anexos da pane",
)
async def listar_anexos(
    pane_id: uuid.UUID,
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
) -> list[schemas.AnexoOut]:
    anexos = await service.listar_anexos(db, pane_id, escopo)
    return [schemas.AnexoOut.model_validate(a) for a in anexos]


@router.delete(
    "/{pane_id}/anexos/{anexo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remover anexo da pane",
)
async def excluir_anexo(
    pane_id: uuid.UUID,
    anexo_id: uuid.UUID,
    db: DBSession,
    usuario_atual: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> None:
    """Remove o anexo (banco e arquivo físico). Restrito a Encarregados/Admins."""
    await service.excluir_anexo(db, pane_id, anexo_id, escopo)


@router.get(
    "/{pane_id}/anexos/{anexo_id}/download",
    summary="Baixar anexo autenticado",
)
async def baixar_anexo(
    pane_id: uuid.UUID,
    anexo_id: uuid.UUID,
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
):
    """Entrega o anexo apenas dentro do fluxo autenticado do sistema."""
    anexo = await service.buscar_anexo(db, pane_id, anexo_id, escopo, incluir_inativos=True)

    if anexo.caminho_arquivo in ("processando", "ERRO"):
        status_detail = "Anexo ainda está sendo processado." if anexo.caminho_arquivo == "processando" else "Falha no processamento do anexo."
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=status_detail)

    try:
        url_or_path = await service.obter_url_anexo(anexo.caminho_arquivo)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if url_or_path.startswith("http://") or url_or_path.startswith("https://"):
        return RedirectResponse(url_or_path)

    caminho = Path(url_or_path)
    # stat() em thread: bloquear o event loop aqui atrasa toda requisicao
    # concorrente do mesmo worker.
    existe = await asyncio.to_thread(lambda: caminho.exists() and caminho.is_file())
    if not existe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo físico do anexo não encontrado.",
        )
    # Dito aqui porque a lista de tipos do contêiner não conhece WebP: sairia como
    # texto, que o navegador não mostra como imagem.
    media_type = {".pdf": "application/pdf", ".webp": "image/webp"}.get(caminho.suffix.lower())
    return FileResponse(
        path=caminho,
        filename=caminho.name,
        media_type=media_type,
    )


@router.post(
    "/{pane_id}/responsaveis",
    response_model=schemas.ResponsavelOut,
    status_code=status.HTTP_201_CREATED,
    summary="Adicionar responsável à pane",
)
async def adicionar_responsavel(
    pane_id: uuid.UUID,
    dados: schemas.AdicionarResponsavel,
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
) -> schemas.ResponsavelOut:
    """Vincula um responsável à pane. Qualquer perfil pode atribuir a outro
    militar, como já podia ao criar a pane (LC-34), desde que ele atue em uma
    das oficinas que estão com ela.

    BUG-03/MELHORIA-13: `service.adicionar_responsavel` agora levanta
    exceções de domínio (404/409 já corretos) em vez de `ValueError` —
    sem try/except aqui para adivinhar o status pelo texto.
    """
    resp = await service.adicionar_responsavel(db, pane_id, dados, escopo)
    return schemas.ResponsavelOut.model_validate(resp)


@router.delete(
    "/{pane_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft delete de pane",
    description="Marca a pane como inativa na base.",
)
async def deletar_pane(
    pane_id: uuid.UUID,
    db: DBSession,
    usuario_atual: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> None:
    """BUG-03/MELHORIA-13: `service.excluir_pane` agora levanta exceções de
    domínio (404/409 já corretos) em vez de `ValueError`."""
    await service.excluir_pane(db, pane_id, escopo)


@router.post(
    "/{pane_id}/restaurar",
    response_model=schemas.PaneOut,
    summary="Restaurar pane excluída",
)
async def restaurar_pane(
    pane_id: uuid.UUID,
    db: DBSession,
    usuario_atual: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> schemas.PaneOut:
    """Reativa uma pane que foi removida logicamente.

    BUG-03/MELHORIA-13: `service.restaurar_pane` agora levanta exceções de
    domínio (404/409 já corretos) em vez de `ValueError`.
    """
    return _pane_out(await service.restaurar_pane(db, pane_id, escopo), escopo)
