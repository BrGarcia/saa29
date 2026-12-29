"""
app/equipamentos/router.py
Endpoints de gestão de equipamentos, itens e inventário.
"""

import uuid

from fastapi import APIRouter, HTTPException, Request, status, UploadFile, File, Form, Query
from fastapi.responses import Response

from app.modules.equipamentos import auditoria_service, conferencia_service, schemas, service
from app.shared.core.enums import EntidadeAuditada
from app.bootstrap.dependencies import (
    AdminRequired, CurrentUser, DBSession, EncarregadoOuAdmin, EscopoAtual, ExecucaoPermitida,
)
from app.shared.core.file_validators import ler_upload_com_limite
from app.shared.core.limiter import limiter
from app.shared.exporter import gerar_csv, gerar_xlsx

router = APIRouter()

# Os services levantam exceções de domínio (app.shared.core.exceptions), que já
# carregam o status HTTP e são convertidas pelo handler global — por isso os
# endpoints abaixo não têm try/except de tradução de erro.


# ---- Equipamentos (Tipos / Part Numbers) ----

@router.get("/", response_model=list[schemas.ModeloEquipamentoOut], summary="Listar equipamentos")
async def listar_equipamentos(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    limit: int | None = Query(None, ge=1, le=service.LIMITE_MAXIMO_LISTAGEM),
    offset: int = Query(0, ge=0),
):
    """Lista o catálogo de PNs. Sem `limit`, retorna o catálogo completo."""
    equipamentos = await service.listar_modelos(db, escopo, limit=limit, offset=offset)
    return [schemas.ModeloEquipamentoOut.model_validate(e) for e in equipamentos]


@router.post(
    "/",
    response_model=schemas.ModeloEquipamentoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastrar equipamento",
)
async def criar_equipamento(
    dados: schemas.ModeloEquipamentoCreate,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
    escopo: EscopoAtual,
):
    equipamento = await service.criar_modelo(
        db, dados, escopo, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return schemas.ModeloEquipamentoOut.model_validate(equipamento)


# ---- Auditoria de dados mestres ----
# DECLARADA ANTES de /{equipamento_id} de propósito: o FastAPI resolve rotas na
# ordem de declaração, e "/auditoria" tem um único segmento — se viesse depois,
# seria capturada por /{equipamento_id}, que tentaria ler "auditoria" como UUID
# e devolveria 422. As demais rotas novas têm 2+ segmentos e não correm esse
# risco; esta é a exceção.

@router.get(
    "/auditoria",
    response_model=list[schemas.AuditoriaOut],
    summary="Consultar trilha de auditoria de dados mestres",
)
async def listar_auditoria(
    db: DBSession,
    _: AdminRequired,
    entidade: EntidadeAuditada | None = None,
    entidade_id: uuid.UUID | None = None,
    limit: int = Query(50, ge=1, le=auditoria_service.LIMITE_MAXIMO_AUDITORIA),
    offset: int = Query(0, ge=0),
):
    registros = await auditoria_service.listar(db, entidade, entidade_id, limit, offset)
    return [schemas.AuditoriaOut.model_validate(r) for r in registros]


@router.get("/{equipamento_id}", response_model=schemas.ModeloEquipamentoOut)
async def buscar_equipamento(
    equipamento_id: uuid.UUID,
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
):
    equipamento = await service.buscar_modelo(db, equipamento_id, escopo)
    return schemas.ModeloEquipamentoOut.model_validate(equipamento)


@router.patch("/{equipamento_id}", response_model=schemas.ModeloEquipamentoAtualizado, summary="Atualizar equipamento")
async def atualizar_equipamento(
    equipamento_id: uuid.UUID,
    dados: schemas.ModeloEquipamentoUpdate,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
    escopo: EscopoAtual,
):
    equipamento, movidos = await service.atualizar_modelo(
        db, equipamento_id, dados, escopo, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    saida = schemas.ModeloEquipamentoAtualizado.model_validate(equipamento)
    saida.equivalentes_movidos = movidos
    return saida


@router.delete("/{equipamento_id}", summary="Excluir equipamento")
async def remover_equipamento(
    equipamento_id: uuid.UUID,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
):
    # Contrato inalterado de propósito: este endpoint já existe e é consumido
    # pelo botão "Remover PN" em configuracoes.js. A justificativa fica nula
    # aqui; se a Qualidade exigir motivo também para PN, o caminho é somar um
    # POST /{id}/remover ao lado, sem quebrar o consumidor atual.
    await service.remover_modelo(
        db, equipamento_id, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return {"success": True, "message": "Equipamento removido com sucesso."}


def _ip(request: Request) -> str | None:
    """IP de origem para a trilha de auditoria. Atrás do nginx, depende de TRUSTED_PROXIES (LC-18)."""
    return request.client.host if request.client else None


# ---- Slots de Inventário (Posições na ANV) ----

@router.get(
    "/slots/",
    response_model=list[schemas.SlotInventarioOut],
    summary="Listar todos os slots configurados",
)
async def listar_slots(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    incluir_inativos: bool = Query(
        False, description="Inclui slots desligados — necessário na tela de gestão para reativá-los"
    ),
):
    slots = await service.listar_slots(db, escopo, incluir_inativos=incluir_inativos)
    return [schemas.SlotInventarioOut.model_validate(s) for s in slots]


@router.post(
    "/slots/",
    response_model=schemas.SlotInventarioOut,
    status_code=status.HTTP_201_CREATED,
    summary="Configurar novo slot/posição",
)
async def criar_slot(
    dados: schemas.SlotInventarioCreate,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
):
    slot = await service.criar_slot(
        db, dados, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    # O commit é feito automaticamente pela dependência get_db ao final do request
    return schemas.SlotInventarioOut.model_validate(slot)


@router.patch("/slots/{slot_id}", response_model=schemas.SlotInventarioOut, summary="Atualizar slot")
async def atualizar_slot(
    slot_id: uuid.UUID,
    dados: schemas.SlotInventarioUpdate,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
):
    slot = await service.atualizar_slot(
        db, slot_id, dados, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return schemas.SlotInventarioOut.model_validate(slot)


@router.post("/slots/{slot_id}/remover", summary="Excluir slot (exige justificativa)")
async def remover_slot(
    slot_id: uuid.UUID,
    dados: schemas.RemocaoJustificada,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
):
    """Exclusão via POST, não DELETE: a justificativa exigida por RF-10 precisa
    de corpo, e corpo em DELETE não tem precedente no projeto — além de ser
    descartado por vários proxies. Mesmo padrão de `POST /pedidos/{id}/cancelar`.
    """
    await service.remover_slot(
        db, slot_id, dados.justificativa, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return {"success": True, "message": "Slot removido com sucesso."}


@router.post("/slots/{slot_id}/inativar", response_model=schemas.SlotInventarioOut, summary="Inativar slot")
async def inativar_slot(
    slot_id: uuid.UUID, db: DBSession, request: Request, current_user: AdminRequired
):
    slot = await service.inativar_slot(
        db, slot_id, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return schemas.SlotInventarioOut.model_validate(slot)


@router.post("/slots/{slot_id}/reativar", response_model=schemas.SlotInventarioOut, summary="Reativar slot")
async def reativar_slot(
    slot_id: uuid.UUID, db: DBSession, request: Request, current_user: AdminRequired
):
    """Contrapartida de /inativar: sem ela, desligar um slot seria irreversível
    pela aplicação, já que ele some das listagens padrão."""
    slot = await service.reativar_slot(
        db, slot_id, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return schemas.SlotInventarioOut.model_validate(slot)


@router.get("/slots/{slot_id}/ocupacao", summary="Aeronaves que ocupam o slot")
async def ocupacao_slot(slot_id: uuid.UUID, db: DBSession, _: AdminRequired):
    """Lista as instalações impedientes — é o que a UI mostra ao explicar por
    que uma exclusão foi recusada."""
    return await service._ocupacao_slot(db, slot_id)


# ---- Itens (Serial Number) ----

@router.get("/itens/", response_model=list[schemas.ItemEquipamentoOut], summary="Listar itens")
async def listar_itens(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    equipamento_id: uuid.UUID | None = None,
    limit: int | None = Query(None, ge=1, le=service.LIMITE_MAXIMO_LISTAGEM),
    offset: int = Query(0, ge=0),
    em_estoque: bool = Query(False, description="Só itens sem instalação ativa"),
):
    """Lista itens físicos (S/N). Sem `limit`, retorna todos os itens do filtro."""
    itens = await service.listar_itens(
        db, escopo, equipamento_id, limit=limit, offset=offset, em_estoque=em_estoque
    )
    return [schemas.ItemEquipamentoOut.model_validate(i) for i in itens]


@router.post(
    "/itens/",
    response_model=schemas.ItemEquipamentoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastrar item (herda controles do equipamento)",
)
async def criar_item(
    dados: schemas.ItemEquipamentoCreate,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
):
    item = await service.criar_item_com_heranca(
        db, dados, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return schemas.ItemEquipamentoOut.model_validate(item)


@router.patch("/itens/{item_id}", response_model=schemas.ItemEquipamentoOut, summary="Atualizar item")
async def atualizar_item(
    item_id: uuid.UUID,
    dados: schemas.ItemEquipamentoUpdate,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
):
    item = await service.atualizar_item(
        db, item_id, dados, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return schemas.ItemEquipamentoOut.model_validate(item)


@router.post("/itens/{item_id}/excluir", summary="Excluir item do cadastro (exige justificativa)")
async def excluir_item(
    item_id: uuid.UUID,
    dados: schemas.RemocaoJustificada,
    db: DBSession,
    request: Request,
    current_user: AdminRequired,
):
    """Exclui o REGISTRO do item do cadastro — não é desinstalar da aeronave.

    A rota é `/excluir`, não `/remover`, de propósito: "remover item" já
    significa outra coisa neste módulo (encerrar a instalação ativa, via
    `PATCH /instalacoes/{id}/remover`). O mesmo cuidado existe na camada de
    serviço, onde as funções se chamam `excluir_item` e `remover_item`.
    """
    await service.excluir_item(
        db, item_id, dados.justificativa, usuario_id=current_user.id, ip_origem=_ip(request)
    )
    return {"success": True, "message": "Item removido com sucesso."}


# ---- Instalações ----

@router.post(
    "/itens/{item_id}/instalar",
    response_model=schemas.InstalacaoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Instalar item em aeronave",
)
async def instalar_item(
    item_id: uuid.UUID,
    dados: schemas.InstalacaoCreate,
    db: DBSession,
    current_user: ExecucaoPermitida,
    escopo: EscopoAtual,
):
    instalacao = await service.instalar_item(
        db, item_id, dados.aeronave_id, dados.slot_id, dados.data_instalacao, current_user.id, escopo
    )
    return schemas.InstalacaoOut.model_validate(instalacao)


@router.patch(
    "/instalacoes/{instalacao_id}/remover",
    response_model=schemas.InstalacaoOut,
    summary="Registrar remoção de item",
)
async def remover_item(
    instalacao_id: uuid.UUID,
    dados: schemas.InstalacaoRemocao,
    db: DBSession,
    current_user: ExecucaoPermitida,
    escopo: EscopoAtual,
):
    instalacao = await service.remover_item(
        db, instalacao_id, dados.data_remocao, escopo, usuario_id=current_user.id
    )
    return schemas.InstalacaoOut.model_validate(instalacao)


# ---- Inventário ----

@router.get(
    "/inventario/historico",
    response_model=list[schemas.InventarioHistoricoOut],
    summary="Listar últimas alterações no inventário",
)
async def listar_historico_inventario(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    limit: int = Query(15, ge=1, le=service.LIMITE_MAXIMO_LISTAGEM),
    offset: int = Query(0, ge=0),
):
    """Retorna as últimas movimentações de equipamentos com paginação."""
    return await service.listar_historico_recente(db, escopo, limit=limit, offset=offset)


# IMPORTANTE: rotas literais devem vir ANTES de /inventario/{aeronave_id},
# senão "export" é interpretado como aeronave_id e a requisição falha com 422.
@router.get(
    "/inventario/export",
    summary="Exportar relatório de inventário de aeronave (CSV/XLSX)",
)
async def exportar_inventario(
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    aeronave_id: uuid.UUID,
    fmt: str = Query("csv", alias="format", pattern="^(csv|xlsx)$"),
):
    """Exporta o inventário da aeronave especificada em CSV ou XLSX."""
    inventario = await service.listar_inventario_aeronave(db, aeronave_id, escopo)
    headers = ["Slot", "Part Number (PN)", "Nome Equipamento", "Número de Série (SN)", "Status Slot", "Oficina"]
    rows = [
        [
            item.nome_posicao,
            item.part_number,
            item.nome_generico,
            item.numero_serie or "",
            item.status_item.value if item.status_item else "VAZIO",
            item.oficina,
        ]
        for item in inventario
    ]

    if fmt == "xlsx":
        content = gerar_xlsx("Inventario", headers, rows)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="inventario_aeronave.xlsx"'}
        )
    else:
        content_str = gerar_csv(headers, rows)
        return Response(
            content=content_str.encode("utf-8-sig"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="inventario_aeronave.csv"'}
        )


@router.get(
    "/inventario/{aeronave_id}",
    response_model=list[schemas.InventarioItemOut],
    summary="Listar inventário da aeronave",
)
async def listar_inventario(
    aeronave_id: uuid.UUID,
    db: DBSession,
    _: CurrentUser,
    escopo: EscopoAtual,
    nome: str | None = None,
):
    """Retorna inventário de itens instalados na aeronave.
    Aceita filtro opcional por nome de equipamento (?nome=...).
    """
    return await service.listar_inventario_aeronave(db, aeronave_id, escopo, nome=nome)


@router.post(
    "/inventario/ajuste",
    response_model=schemas.AjusteInventarioResponse,
    summary="Ajustar (sincronizar) S/N de uma aeronave/equipamento",
)
async def ajustar_inventario(
    dados: schemas.AjusteInventarioCreate,
    db: DBSession,
    current_user: ExecucaoPermitida,
    escopo: EscopoAtual,
):
    """
    Ajusta o número de série físico de um equipamento, criando o item se preciso.

    Item instalado em outro lugar só é transferido com `forcar_transferencia`;
    a posição de origem fica desinstalada.
    """
    return await service.ajustar_inventario_item(db, dados, escopo, current_user.id)


@router.post(
    "/inventario/conferencia-siloms",
    response_model=schemas.ConferenciaSilomsOut,
    summary="Conferir o inventário com a planilha do SILOMS (somente leitura)",
)
@limiter.limit("20/minute")
async def conferir_inventario_com_siloms(
    request: Request,
    db: DBSession,
    current_user: CurrentUser,
    escopo: EscopoAtual,
    aeronave_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
):
    """Compara a planilha com o inventário da aeronave escolhida.

    Aberta a qualquer usuário autenticado porque não altera o banco nem guarda
    o arquivo. A aeronave vem da escolha do usuário, não do nome do arquivo.
    """
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O arquivo deve ser do tipo .xlsx"
        )
    conteudo = await ler_upload_com_limite(file, max_bytes=5 * 1024 * 1024)
    return await conferencia_service.conferir_com_siloms(
        db, aeronave_id, conteudo, current_user.trigrama or current_user.username, escopo
    )


@router.post(
    "/inventario/upload-xlsx/preview",
    response_model=schemas.XlsxPreviewOut,
    summary="Obter prévia do inventário via XLSX",
)
async def upload_inventario_xlsx_preview(
    db: DBSession,
    _: EncarregadoOuAdmin,
    escopo: EscopoAtual,
    file: UploadFile = File(...),
):
    """
    Recebe um arquivo XLSX, cruza os PNs com o catálogo e retorna
    uma prévia das alterações sem persistir.
    """
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O arquivo deve ser do tipo .xlsx"
        )

    content = await ler_upload_com_limite(file, max_bytes=5 * 1024 * 1024)

    from app.modules.equipamentos.xlsx_service import obter_previa_xlsx_inventario
    return await obter_previa_xlsx_inventario(db, content, file.filename, escopo)


@router.post(
    "/inventario/upload-xlsx/process",
    summary="Processar e persistir inventário via XLSX",
)
async def upload_inventario_xlsx_process(
    dados: schemas.XlsxProcessRequest,
    db: DBSession,
    current_user: EncarregadoOuAdmin,
    escopo: EscopoAtual,
):
    """
    Recebe a lista confirmada de itens e persiste no banco de dados.
    """
    from app.modules.equipamentos.xlsx_service import processar_confirmacao_xlsx
    resultado = await processar_confirmacao_xlsx(
        db, dados.aeronave_id, dados.itens, current_user.id, dados.preview_token, escopo
    )

    return {
        "sucesso": not resultado.erros and not resultado.detalhes,
        "total_linhas": resultado.total_linhas,
        "itens_atualizados": resultado.itens_atualizados,
        "erros": resultado.erros,
        "detalhes": resultado.detalhes,
    }

