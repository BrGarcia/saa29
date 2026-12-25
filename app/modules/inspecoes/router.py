"""
Endpoints do modulo isolado de inspecoes.

Ordem das rotas: SEMPRE defina rotas estaticas antes de rotas dinamicas
(ex: /tarefas-catalogo antes de /{inspecao_id}) para evitar que o FastAPI
capture segmentos fixos como UUIDs invalidos (HTTP 422).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap.dependencies import (
    CurrentUser, DBSession, EncarregadoInspetorOuAdmin, EncarregadoOuAdmin, EscopoAtual,
)
from app.modules.inspecoes import pdf_service, schemas, service
from app.modules.inspecoes.models import Inspecao
from app.shared.core.enums import StatusInspecao
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import para_local
from app.shared.exporter import gerar_csv, gerar_xlsx

router = APIRouter()


def _partes(
    inspecao: Inspecao, escopo: Escopo, contagens: dict[str, tuple[int, int]]
) -> list[schemas.InspecaoOficinaOut]:
    """Oficinas da inspeção, na ordem do cadastro. Quem não vê os cartões de uma recebe só se ela já finalizou."""
    vinculos = {v.oficina: v for v in inspecao.vinculos_oficina}
    partes = []
    for vinculo in (vinculos[o] for o in escopo.ativas if o in vinculos):
        parte = schemas.InspecaoOficinaOut.model_validate(vinculo)
        parte.total_tarefas, parte.tarefas_concluidas = contagens.get(vinculo.oficina, (None, None))
        parte.tem_checklist = vinculo.oficina in contagens and vinculo.oficina in pdf_service.CHECKLISTS
        partes.append(parte)
    return partes


async def _detalhar(db: AsyncSession, inspecao: Inspecao, escopo: Escopo) -> schemas.InspecaoOut:
    contagens = await service.contar_tarefas_por_inspecao(db, [inspecao.id], escopo, com_seletor=False)
    return schemas.InspecaoOut(
        **schemas.InspecaoDados.model_validate(inspecao).model_dump(),
        partes=_partes(inspecao, escopo, contagens[inspecao.id]),
        tarefas=await service.listar_cartoes(db, inspecao.id, escopo),
    )


def _progresso(contagens: dict[str, tuple[int, int]]) -> tuple[int, int, float]:
    """Total, concluídas e percentual das oficinas que a pessoa vê."""
    total = sum(t for t, _ in contagens.values())
    concluidas = sum(c for _, c in contagens.values())
    return total, concluidas, (concluidas / total) * 100 if total else 0


@router.get(
    "/tipos",
    response_model=list[schemas.TipoInspecaoListItem],
    summary="Listar tipos de inspeção",
)
async def listar_tipos_inspecao(
    db: DBSession,
    escopo: EscopoAtual,
    incluir_inativos: bool = Query(default=False),
) -> list[schemas.TipoInspecaoListItem]:
    tipos = await service.listar_tipos_inspecao(db, incluir_inativos=incluir_inativos)
    totais = await service.contar_tarefas_por_tipo(db, escopo)
    return [
        schemas.TipoInspecaoListItem.model_validate(tipo).model_copy(
            update={
                "total_tarefas": sum(totais.get(tipo.id, {}).values()),
                "tarefas_por_oficina": totais.get(tipo.id, {}),
            }
        )
        for tipo in tipos
    ]


@router.post(
    "/tipos",
    response_model=schemas.TipoInspecaoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Criar tipo de inspeção",
)
async def criar_tipo_inspecao(
    dados: schemas.TipoInspecaoCreate,
    db: DBSession,
    _: EncarregadoOuAdmin,
) -> schemas.TipoInspecaoOut:
    tipo = await service.criar_tipo_inspecao(db, dados)
    return schemas.TipoInspecaoOut.model_validate(tipo)


@router.put(
    "/tipos/{tipo_id}",
    response_model=schemas.TipoInspecaoOut,
    summary="Atualizar tipo de inspeção",
)
@router.patch(
    "/tipos/{tipo_id}",
    response_model=schemas.TipoInspecaoOut,
    summary="Atualizar tipo de inspeção (parcial)",
)
async def atualizar_tipo_inspecao(
    tipo_id: uuid.UUID,
    dados: schemas.TipoInspecaoUpdate,
    db: DBSession,
    _: EncarregadoOuAdmin,
) -> schemas.TipoInspecaoOut:
    tipo = await service.atualizar_tipo_inspecao(db, tipo_id, dados)
    return schemas.TipoInspecaoOut.model_validate(tipo)


@router.delete(
    "/tipos/{tipo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    response_class=Response,
    summary="Desativar tipo de inspeção",
)
async def desativar_tipo_inspecao(
    tipo_id: uuid.UUID,
    db: DBSession,
    _: EncarregadoOuAdmin,
) -> None:
    await service.desativar_tipo_inspecao(db, tipo_id)


@router.get(
    "/tarefas-catalogo",
    response_model=list[schemas.TarefaCatalogoOut],
    summary="Listar tarefas do catálogo",
)
async def listar_tarefas_catalogo(
    db: DBSession,
    escopo: EscopoAtual,
    incluir_inativos: bool = Query(default=False),
) -> list[schemas.TarefaCatalogoOut]:
    tarefas = await service.listar_tarefas_catalogo(db, escopo, incluir_inativos=incluir_inativos)
    return [schemas.TarefaCatalogoOut.model_validate(tarefa) for tarefa in tarefas]


@router.post(
    "/tarefas-catalogo",
    response_model=schemas.TarefaCatalogoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Criar tarefa no catálogo",
)
async def criar_tarefa_catalogo(
    dados: schemas.TarefaCatalogoCreate,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> schemas.TarefaCatalogoOut:
    tarefa = await service.criar_tarefa_catalogo(db, dados, escopo)
    return schemas.TarefaCatalogoOut.model_validate(tarefa)


@router.put(
    "/tarefas-catalogo/{tarefa_id}",
    response_model=schemas.TarefaCatalogoOut,
    summary="Atualizar tarefa no catálogo",
)
async def atualizar_tarefa_catalogo(
    tarefa_id: uuid.UUID,
    dados: schemas.TarefaCatalogoUpdate,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> schemas.TarefaCatalogoOut:
    tarefa = await service.atualizar_tarefa_catalogo(db, tarefa_id, dados, escopo)
    return schemas.TarefaCatalogoOut.model_validate(tarefa)


@router.delete(
    "/tarefas-catalogo/{tarefa_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    response_class=Response,
    summary="Desativar tarefa no catálogo",
)
async def desativar_tarefa_catalogo(
    tarefa_id: uuid.UUID,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> None:
    await service.desativar_tarefa_catalogo(db, tarefa_id, escopo)


@router.get(
    "/tipos/{tipo_id}/tarefas",
    response_model=list[schemas.TarefaTemplateOut],
    summary="Listar tarefas template de um tipo",
)
async def listar_tarefas_template(
    tipo_id: uuid.UUID,
    db: DBSession,
    escopo: EscopoAtual,
) -> list[schemas.TarefaTemplateOut]:
    tarefas = await service.listar_tarefas_template(db, tipo_id, escopo)
    return [schemas.TarefaTemplateOut.model_validate(tarefa) for tarefa in tarefas]


@router.post(
    "/tipos/{tipo_id}/tarefas",
    response_model=schemas.TarefaTemplateOut,
    status_code=status.HTTP_201_CREATED,
    summary="Adicionar tarefa template",
)
async def criar_tarefa_template(
    tipo_id: uuid.UUID,
    dados: schemas.TarefaTemplateCreate,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> schemas.TarefaTemplateOut:
    tarefa = await service.criar_tarefa_template(db, tipo_id, dados, escopo)
    return schemas.TarefaTemplateOut.model_validate(tarefa)


@router.put(
    "/tarefas-template/{tarefa_id}",
    response_model=schemas.TarefaTemplateOut,
    summary="Atualizar tarefa template",
)
async def atualizar_tarefa_template(
    tarefa_id: uuid.UUID,
    dados: schemas.TarefaTemplateUpdate,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> schemas.TarefaTemplateOut:
    tarefa = await service.atualizar_tarefa_template(db, tarefa_id, dados, escopo)
    return schemas.TarefaTemplateOut.model_validate(tarefa)


@router.delete(
    "/tarefas-template/{tarefa_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    response_class=Response,
    summary="Remover tarefa template",
)
async def remover_tarefa_template(
    tarefa_id: uuid.UUID,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> None:
    await service.remover_tarefa_template(db, tarefa_id, escopo)


@router.patch(
    "/tipos/{tipo_id}/tarefas/reordenar",
    response_model=list[schemas.TarefaTemplateOut],
    summary="Reordenar tarefas template",
)
async def reordenar_tarefas_template(
    tipo_id: uuid.UUID,
    dados: schemas.ReordenarTarefas,
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
) -> list[schemas.TarefaTemplateOut]:
    tarefas = await service.reordenar_tarefas_template(db, tipo_id, dados, escopo)
    return [schemas.TarefaTemplateOut.model_validate(tarefa) for tarefa in tarefas]


# ---------------------------------------------------------------------------
# Rotas de inspeção — PUT /tarefas/{tarefa_id} definido ANTES de /{inspecao_id}
# para evitar conflito de captura pelo segmento dinâmico.
# ---------------------------------------------------------------------------

@router.put(
    "/tarefas/{tarefa_id}",
    response_model=schemas.InspecaoTarefaOut,
    summary="Atualizar tarefa de inspeção",
)
async def atualizar_tarefa_inspecao(
    tarefa_id: uuid.UUID,
    dados: schemas.InspecaoTarefaUpdate,
    db: DBSession,
    usuario_atual: CurrentUser,
    escopo: EscopoAtual,
) -> schemas.InspecaoTarefaOut:
    tarefa = await service.atualizar_tarefa_inspecao(db, tarefa_id, dados, usuario_atual.id, escopo)
    return schemas.InspecaoTarefaOut.model_validate(tarefa)


@router.get(
    "/",
    response_model=list[schemas.InspecaoListItem],
    summary="Listar inspeções",
)
async def listar_inspecoes(
    db: DBSession,
    response: Response,
    escopo: EscopoAtual,
    aeronave_id: uuid.UUID | None = Query(default=None),
    tipo_inspecao_id: uuid.UUID | None = Query(default=None),
    status_inspecao: StatusInspecao | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[schemas.InspecaoListItem]:
    """Lista inspeções, até 200 por página. O total do filtro vai no cabeçalho
    `X-Total-Count`. Todas as oficinas veem todas as inspeções; o progresso é só o
    dos cartões que a pessoa vê."""
    filtros = schemas.FiltroInspecao(
        aeronave_id=aeronave_id,
        tipo_inspecao_id=tipo_inspecao_id,
        status=status_inspecao,
        skip=skip,
        limit=limit,
    )
    response.headers["X-Total-Count"] = str(await service.contar_inspecoes(db, filtros))
    inspecoes = await service.listar_inspecoes(db, filtros)
    contagens = await service.contar_tarefas_por_inspecao(db, [i.id for i in inspecoes], escopo)
    resposta: list[schemas.InspecaoListItem] = []
    for inspecao in inspecoes:
        total, concluidas, percentual = _progresso(contagens[inspecao.id])
        item = schemas.InspecaoListItem.model_validate(inspecao).model_dump()
        item["total_tarefas"] = total
        item["tarefas_concluidas"] = concluidas
        item["progresso_percentual"] = round(percentual)
        item["partes"] = _partes(inspecao, escopo, contagens[inspecao.id])
        resposta.append(schemas.InspecaoListItem(**item))
    return resposta


@router.get(
    "/export",
    summary="Exportar relatório de inspeções (CSV/XLSX)",
)
async def exportar_inspecoes(
    db: DBSession,
    escopo: EscopoAtual,
    fmt: str = Query("csv", alias="format", pattern="^(csv|xlsx)$"),
    aeronave_id: uuid.UUID | None = Query(default=None),
    status_inspecao: StatusInspecao | None = Query(default=None, alias="status"),
):
    """Exporta todas as inspeções do filtro em CSV ou XLSX."""
    filtros = schemas.FiltroInspecao(aeronave_id=aeronave_id, status=status_inspecao)
    inspecoes = await service.listar_inspecoes(db, filtros, todas=True)
    contagens = await service.contar_tarefas_por_inspecao(db, [i.id for i in inspecoes], escopo)
    headers = ["Aeronave", "Tipo Inspeção", "Status", "Data Início", "Data Prevista (DPE)", "Progresso %"]
    rows = []
    for insp in inspecoes:
        percentual = _progresso(contagens[insp.id])[2]
        anv = insp.aeronave.matricula if insp.aeronave else ""
        # BUG-01: `insp.tipo_inspecao` (singular) nunca existiu no modelo — o
        # relacionamento real é `tipos_aplicados` (lista); toda chamada a
        # este endpoint levantava AttributeError -> 500.
        tipo = ", ".join(t.nome for t in insp.tipos_aplicados) if insp.tipos_aplicados else ""
        dt_ini = para_local(insp.data_inicio).strftime("%d/%m/%Y") if insp.data_inicio else ""
        # BUG-01: `insp.dpe` também nunca existiu — o campo se chama
        # `data_fim_prevista`.
        dt_dpe = para_local(insp.data_fim_prevista).strftime("%d/%m/%Y") if insp.data_fim_prevista else ""
        rows.append([anv, tipo, insp.status.value if hasattr(insp.status, "value") else str(insp.status), dt_ini, dt_dpe, f"{percentual:.1f}%"])

    if fmt == "xlsx":
        content = gerar_xlsx("Inspeções", headers, rows)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="relatorio_inspecoes.xlsx"'}
        )
    else:
        content_str = gerar_csv(headers, rows)
        return Response(
            content=content_str.encode("utf-8-sig"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="relatorio_inspecoes.csv"'}
        )


def _pdf(nome: str, conteudo: bytes) -> Response:
    return Response(
        content=conteudo,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


@router.get(
    "/{inspecao_id}/pdf",
    summary="Gerar PDF da Ordem de Inspeção (OS)",
)
async def gerar_pdf_inspecao(
    inspecao_id: uuid.UUID,
    db: DBSession,
    escopo: EscopoAtual,
):
    """Ordem de Inspeção de uma oficina: cartões, vencimentos e inventário dela. Quem vê mais
    de uma na inspeção informa `oficina`."""
    return _pdf(*await pdf_service.gerar_pdf_ordem_inspecao(db, inspecao_id, escopo))


@router.get(
    "/{inspecao_id}/checklist",
    summary="Gerar PDF do Checklist da Inspeção",
)
async def gerar_checklist_inspecao(
    inspecao_id: uuid.UUID,
    db: DBSession,
    escopo: EscopoAtual,
):
    """Checklist de Delineamento de uma oficina. Só existe para as que já têm o seu no sistema."""
    return _pdf(*await pdf_service.gerar_pdf_checklist_inspecao(db, inspecao_id, escopo))


@router.get(
    "/{inspecao_id}",
    response_model=schemas.InspecaoOut,
    summary="Detalhar inspeção",
)
async def buscar_inspecao(
    inspecao_id: uuid.UUID,
    db: DBSession,
    escopo: EscopoAtual,
) -> schemas.InspecaoOut:
    """A inspeção é de todas as oficinas. Em `tarefas` vêm só os cartões que a pessoa vê."""
    inspecao = await service.buscar_inspecao(db, inspecao_id)
    if not inspecao:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=service.NAO_ENCONTRADA)
    return await _detalhar(db, inspecao, escopo)


@router.post(
    "/",
    response_model=schemas.InspecaoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Abrir inspeção",
)
async def abrir_inspecao(
    dados: schemas.InspecaoCreate,
    db: DBSession,
    usuario_atual: EncarregadoInspetorOuAdmin,
    escopo: EscopoAtual,
) -> schemas.InspecaoOut:
    """Abre uma inspeção só, para uma oficina ou para várias, com os cartões de cada uma."""
    inspecao = await service.abrir_inspecao(db, dados, usuario_atual.id, escopo)
    return await _detalhar(db, inspecao, escopo)


@router.post(
    "/{inspecao_id}/oficinas",
    response_model=schemas.InspecaoOut,
    summary="Incluir oficina na inspeção",
)
async def incluir_oficina(
    inspecao_id: uuid.UUID,
    dados: schemas.InspecaoIncluirOficina,
    db: DBSession,
    _: EncarregadoInspetorOuAdmin,
    escopo: EscopoAtual,
) -> schemas.InspecaoOut:
    """Traz a oficina que não entrou na abertura, com os cartões dela nos mesmos tipos."""
    return await _detalhar(db, await service.incluir_oficina(db, inspecao_id, dados.oficina, escopo), escopo)


@router.put(
    "/{inspecao_id}",
    response_model=schemas.InspecaoOut,
    summary="Atualizar observações da inspeção",
)
async def atualizar_inspecao(
    inspecao_id: uuid.UUID,
    dados: schemas.InspecaoUpdate,
    db: DBSession,
    _: EncarregadoInspetorOuAdmin,
    escopo: EscopoAtual,
) -> schemas.InspecaoOut:
    return await _detalhar(db, await service.atualizar_inspecao(db, inspecao_id, dados, escopo), escopo)


@router.post(
    "/{inspecao_id}/finalizar",
    response_model=schemas.InspecaoOut,
    summary="Finalizar a parte de uma oficina na inspeção",
)
async def finalizar_inspecao(
    inspecao_id: uuid.UUID,
    db: DBSession,
    usuario_atual: EncarregadoInspetorOuAdmin,
    escopo: EscopoAtual,
    dados: schemas.InspecaoFinalizar | None = None,
) -> schemas.InspecaoOut:
    """Exige as tarefas obrigatórias da oficina prontas. A última oficina encerra a inspeção
    e libera a aeronave."""
    inspecao = await service.finalizar_inspecao(
        db, inspecao_id, usuario_atual.id, escopo, dados.oficina if dados else None
    )
    return await _detalhar(db, inspecao, escopo)


@router.post(
    "/{inspecao_id}/cancelar",
    response_model=schemas.InspecaoOut,
    summary="Cancelar inspeção",
)
async def cancelar_inspecao(
    inspecao_id: uuid.UUID,
    db: DBSession,
    usuario_atual: EncarregadoInspetorOuAdmin,
    escopo: EscopoAtual,
) -> schemas.InspecaoOut:
    """Vale para todas as oficinas da inspeção: só cancela quem atua em todas, ou o Administrador."""
    return await _detalhar(db, await service.cancelar_inspecao(db, inspecao_id, usuario_atual.id, escopo), escopo)


@router.get(
    "/{inspecao_id}/tarefas",
    response_model=list[schemas.InspecaoTarefaOut],
    summary="Listar tarefas de uma inspeção",
)
async def listar_tarefas_inspecao(
    inspecao_id: uuid.UUID,
    db: DBSession,
    escopo: EscopoAtual,
) -> list[schemas.InspecaoTarefaOut]:
    if not await service.buscar_inspecao(db, inspecao_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=service.NAO_ENCONTRADA)
    return [schemas.InspecaoTarefaOut.model_validate(t) for t in await service.listar_cartoes(db, inspecao_id, escopo)]


@router.post(
    "/{inspecao_id}/tarefas",
    response_model=schemas.InspecaoTarefaOut,
    status_code=status.HTTP_201_CREATED,
    summary="Adicionar tarefa avulsa à inspeção",
)
async def adicionar_tarefa_avulsa(
    inspecao_id: uuid.UUID,
    dados: schemas.InspecaoTarefaCreate,
    db: DBSession,
    escopo: EscopoAtual,
) -> schemas.InspecaoTarefaOut:
    """Cartão extra da oficina da pessoa. Se ela já tinha finalizado, volta a ficar pendente."""
    tarefa = await service.adicionar_tarefa_avulsa(db, inspecao_id, dados, escopo)
    return schemas.InspecaoTarefaOut.model_validate(tarefa)
