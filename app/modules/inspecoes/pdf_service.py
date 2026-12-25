"""
app/modules/inspecoes/pdf_service.py
Serviço de geração de relatórios PDF (Ordem de Serviço / Inspeção) via ReportLab.
"""

import io
import uuid
from datetime import datetime, date
from typing import Any
from xml.sax.saxutils import escape

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

from app.modules.inspecoes.models import Inspecao
from app.modules.inspecoes.service import NAO_ENCONTRADA, buscar_inspecao, listar_cartoes
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, SlotInventario
from app.modules.equipamentos.oficina import modelos_de
from app.modules.oficinas.service import nome_da_oficina
from app.modules.vencimentos.models import ControleVencimento
from app.modules.vencimentos.service import calcular_status_vencimento, prazo_prorrogado
from app.shared.core import exceptions as domain_exc
from app.shared.core.enums import Janela, StatusInspecao, StatusTarefaInspecao
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import agora_utc, para_local


def _texto(valor: Any, vazio: str = "---") -> str:
    """Prepara um texto do banco para o Paragraph, que lê o conteúdo como XML.

    Sem isto, `<b>` digitado numa observação impedia gerar o documento, e
    `<img src>` fazia o servidor abrir o arquivo indicado (LC-60).
    """
    if valor is None or not str(valor).strip():
        return vazio
    return escape(str(valor)).replace("\n", "<br/>")


def _data(d: datetime | date | None) -> str:
    """Só o dia, no fuso da unidade."""
    if not d:
        return "---"
    return (para_local(d) if isinstance(d, datetime) else d).strftime("%d/%m/%Y")


def _data_hora(d: datetime | None) -> str:
    return para_local(d).strftime("%d/%m/%Y %H:%M") if d else "---"


def _sigla(usuario: Any) -> str:
    """Trigrama do militar ou, na falta dele, o nome (LC-65)."""
    return _texto((usuario.trigrama or usuario.nome) if usuario else None)


def _situacao(inspecao: Inspecao, oficina: str) -> str:
    """Status, com o autor e a data do encerramento quando houver, ou a finalização da oficina."""
    texto = f"<b>{inspecao.status.replace('_', ' ')}</b>"
    encerramento = {
        StatusInspecao.CONCLUIDA.value: (inspecao.concluido_por, inspecao.data_conclusao),
        StatusInspecao.CANCELADA.value: (inspecao.cancelado_por, inspecao.data_cancelamento),
    }.get(inspecao.status)
    if encerramento and encerramento[0]:
        texto += f"<br/>por {_sigla(encerramento[0])} em {_data_hora(encerramento[1])}"
    parte = next(v for v in inspecao.vinculos_oficina if v.oficina == oficina)
    if parte.finalizada_em and not encerramento:
        texto += f"<br/>{oficina} finalizada por {_sigla(parte.finalizada_por)} em {_data_hora(parte.finalizada_em)}"
    return texto


def _ordem_no_inventario(inst: Instalacao) -> tuple:
    """A mesma ordem da tela de Inventário."""
    slot = inst.slot
    return (slot.ordem_exibicao is None, slot.ordem_exibicao or 0, slot.sistema, slot.nome_posicao)


async def _carregar_inspecao_para_pdf(
    db: AsyncSession, inspecao_id: uuid.UUID, escopo: Escopo
) -> tuple[Inspecao, str]:
    """Inspeção e a oficina do documento: a escolhida ou a única que a pessoa vê nela."""
    inspecao = await buscar_inspecao(db, inspecao_id)
    oficinas = [o for o in escopo.visiveis(Janela.INSPECOES) if inspecao and o in inspecao.oficinas]
    if not oficinas:
        raise domain_exc.EntidadeNaoEncontradaError(NAO_ENCONTRADA)
    if len(oficinas) > 1:
        raise domain_exc.ConflitoNegocioError(f"Informe a oficina: {', '.join(oficinas)}.")
    return inspecao, oficinas[0]


def _nome_do_arquivo(prefixo: str, inspecao: Inspecao, oficina: str) -> str:
    sufixo = f"_{oficina}" if len(inspecao.oficinas) > 1 else ""
    return f"{prefixo}_{str(inspecao.id)[:8]}{sufixo}.pdf"


async def _carregar_instalacoes_aeronave(
    db: AsyncSession, aeronave_id: uuid.UUID, oficina: str
) -> tuple[list[Instalacao], list[Instalacao]]:
    """Carrega as instalações ativas da oficina na aeronave e o
    subconjunto com controles de vencimento cadastrados. Query idêntica nas
    duas funções de geração de PDF antes desta extração.

    Returns:
        (todas_instalacoes, itens_controlados)
    """
    stmt_inst = (
        select(Instalacao)
        .where(
            Instalacao.aeronave_id == aeronave_id,
            Instalacao.data_remocao.is_(None),
            Instalacao.slot.has(SlotInventario.ativo.is_(True)),
            Instalacao.item.has(ItemEquipamento.modelo_id.in_(modelos_de([oficina]))),
        )
        .options(
            selectinload(Instalacao.slot),
            selectinload(Instalacao.item).selectinload(ItemEquipamento.modelo),
            selectinload(Instalacao.item)
            .selectinload(ItemEquipamento.controles_vencimento)
            .options(
                selectinload(ControleVencimento.tipo_controle),
                selectinload(ControleVencimento.prorrogacoes),
            ),
        )
    )
    res_inst = await db.execute(stmt_inst)
    todas_instalacoes = sorted(res_inst.scalars().all(), key=_ordem_no_inventario)

    itens_controlados = [
        inst for inst in todas_instalacoes if inst.item and inst.item.controles_vencimento
    ]
    return todas_instalacoes, itens_controlados


async def gerar_pdf_ordem_inspecao(db: AsyncSession, inspecao_id: uuid.UUID, escopo: Escopo) -> tuple[str, bytes]:
    """
    Gera o PDF formatado (A4 Retrato) da Ordem de Inspeção de uma oficina com:
    - 1. Identificação da Inspeção
    - 2. Checklist de Tarefas da Inspeção (formatado para conferência e preenchimento manual)
    - 3. Vencimentos e Calibrações Controladas da Aeronave (fluxo contínuo)
    - 4. Inventário Completo da Aeronave (em página dedicada)

    Os blocos 3 e 4 só saem para quem vê Vencimentos e Inventário dessa oficina.

    Operação 100% passiva e somente-leitura.

    Returns:
        (nome do arquivo, conteúdo)
    """
    inspecao, oficina = await _carregar_inspecao_para_pdf(db, inspecao_id, escopo)
    tarefas = [t for t in await listar_cartoes(db, inspecao_id, escopo) if t.oficina == oficina]
    todas_instalacoes, itens_controlados = await _carregar_instalacoes_aeronave(db, inspecao.aeronave_id, oficina)
    sem_vencimentos = "Nenhum item com vencimento controlado instalado na aeronave."
    sem_inventario = "Nenhum equipamento instalado nesta aeronave."
    if not escopo.pode_ver(Janela.VENCIMENTOS, oficina):
        itens_controlados, sem_vencimentos = [], f"Sua conta não consulta os vencimentos de {oficina}."
    if not escopo.pode_ver(Janela.INVENTARIO, oficina):
        todas_instalacoes, sem_inventario = [], f"Sua conta não consulta o inventário de {oficina}."
    titulo = f"SISTEMA DE GESTÃO DE PANES E MANUTENÇÃO — {(await nome_da_oficina(db, oficina)).upper()} A-29 (SAA29)"

    # 3. Montar documento PDF com ReportLab
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=36,   # ~13mm
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        "HeaderTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=14,
        textColor=colors.HexColor("#1F497D"),
        alignment=TA_CENTER,
    )
    
    subtitle_style = ParagraphStyle(
        "HeaderSubTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=12,
        textColor=colors.HexColor("#333333"),
        alignment=TA_CENTER,
    )

    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=12,
        textColor=colors.HexColor("#FFFFFF"),
        backColor=colors.HexColor("#1F497D"),
        spaceBefore=8,
        spaceAfter=6,
        borderPadding=(4, 6, 4, 6),
    )

    label_style = ParagraphStyle(
        "LabelStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#1F497D"),
    )

    val_style = ParagraphStyle(
        "ValueStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#111111"),
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#FFFFFF"),
        alignment=TA_CENTER,
    )

    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#222222"),
    )

    cell_style_center = ParagraphStyle(
        "TableCellCenter",
        parent=cell_style,
        alignment=TA_CENTER,
    )

    manual_field_style = ParagraphStyle(
        "ManualField",
        parent=cell_style_center,
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#666666"),
    )

    elements = []

    # --- CABEÇALHO DO DOCUMENTO ---
    header_data = [
        [
            Paragraph(f"<b>FORÇA AÉREA BRASILEIRA</b><br/>{_texto(titulo)}", title_style),
        ],
        [
            Paragraph("<b>ORDEM DE INSPEÇÃO E MANUTENÇÃO PROGRAMADA</b>", subtitle_style)
        ]
    ]
    header_table = Table(header_data, colWidths=[520])
    header_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    elements.append(header_table)
    elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1F497D"), spaceBefore=4, spaceAfter=8))

    # --- BLOCO 1: IDENTIFICAÇÃO DA INSPEÇÃO ---
    elements.append(Paragraph("<b>1. IDENTIFICAÇÃO DA INSPEÇÃO</b>", section_heading))
    
    matricula = _texto(inspecao.aeronave.matricula if inspecao.aeronave else None)
    tipos_str = _texto(" / ".join(t.nome for t in inspecao.tipos_aplicados))
    aberto_por_str = _sigla(inspecao.aberto_por)
    
    dt_inicio = _data(inspecao.data_inicio)
    dt_dpe = _data(inspecao.data_fim_prevista)
    dt_gerado = _data_hora(agora_utc())

    info_data = [
        [
            Paragraph("<b>Aeronave:</b>", label_style), Paragraph(matricula, val_style),
            Paragraph("<b>Status Inspeção:</b>", label_style), Paragraph(_situacao(inspecao, oficina), val_style),
        ],
        [
            Paragraph("<b>Tipo(s) Inspeção:</b>", label_style), Paragraph(tipos_str, val_style),
            Paragraph("<b>Responsável (Abertura):</b>", label_style), Paragraph(aberto_por_str, val_style),
        ],
        [
            Paragraph("<b>Data Início:</b>", label_style), Paragraph(dt_inicio, val_style),
            Paragraph("<b>DPE (Data Prevista):</b>", label_style), Paragraph(dt_dpe, val_style),
        ],
        [
            Paragraph("<b>Emitido em:</b>", label_style), Paragraph(dt_gerado, val_style),
            Paragraph("<b>Observações:</b>", label_style), Paragraph(_texto(inspecao.observacoes, "Nenhuma"), val_style),
        ]
    ]

    info_table = Table(info_data, colWidths=[95, 165, 110, 150], splitInRow=1)
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 10))

    # --- BLOCO 2: CHECKLIST DE TAREFAS DA INSPEÇÃO ---
    elements.append(Paragraph("<b>2. CHECKLIST DE TAREFAS DA INSPEÇÃO</b>", section_heading))

    tarefas_data = [
        [
            Paragraph("<b>Item</b>", table_header_style),
            Paragraph("<b>Tarefa / Especificação</b>", table_header_style),
            Paragraph("<b>Status</b>", table_header_style),
            Paragraph("<b>Resp. (Trigrama)</b>", table_header_style),
            Paragraph("<b>Data Conclusão</b>", table_header_style),
            Paragraph("<b>Observações</b>", table_header_style),
            Paragraph("<b>Visto / Assinatura</b>", table_header_style),
        ]
    ]

    if not tarefas:
        tarefas_data.append([
            Paragraph("---", cell_style_center),
            Paragraph("Nenhuma tarefa cadastrada nesta inspeção.", cell_style),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style),
            Paragraph("---", cell_style_center),
        ])
    else:
        for idx, t in enumerate(tarefas, start=1):
            titulo_para = Paragraph(
                f"<b>{_texto(t.titulo)}</b><br/><font color='#555555'>{_texto(t.descricao, '')}</font>", cell_style
            )

            if t.status != StatusTarefaInspecao.PENDENTE.value:
                nao_aplicavel = t.status == StatusTarefaInspecao.NA.value
                rotulo, cor = ("NÃO APLICÁVEL", "#475569") if nao_aplicavel else ("CONCLUÍDA", "#166534")
                status_para = Paragraph(f"<font color='{cor}'><b>{rotulo}</b></font>", cell_style_center)
                resp_para = Paragraph(f"<b>{_sigla(t.executado_por)}</b>", cell_style_center)
                dt_para = Paragraph(_data_hora(t.data_execucao), cell_style_center)
                obs_para = Paragraph(_texto(t.observacao_execucao), cell_style)
            else:
                status_para = Paragraph("[ &nbsp; ] OK &nbsp; [ &nbsp; ] NOk", manual_field_style)
                resp_para = Paragraph("", manual_field_style)
                dt_para = Paragraph("____/____/____", manual_field_style)
                obs_para = Paragraph("", manual_field_style)

            visto_para = Paragraph("", manual_field_style)

            tarefas_data.append([
                Paragraph(f"{idx:02d}", cell_style_center),
                titulo_para,
                status_para,
                resp_para,
                dt_para,
                obs_para,
                visto_para,
            ])

    tarefas_table = Table(tarefas_data, colWidths=[26, 160, 70, 65, 65, 70, 64], repeatRows=1, splitInRow=1)
    tarefas_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1F497D")),
        ('ALIGN', (0,0), (-1,0), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 3),
        ('RIGHTPADDING', (0,0), (-1,-1), 3),
    ]))
    elements.append(tarefas_table)
    elements.append(Spacer(1, 12))

    # --- BLOCO 3: VENCIMENTOS E CALIBRAÇÕES CONTROLADAS (Páginas corridas logo após o Checklist) ---
    elements.append(Paragraph(f"<b>3. VENCIMENTOS E CALIBRAÇÕES CONTROLADAS ({matricula})</b>", section_heading))
    # elements.append(Paragraph("<i>Exibindo exclusivamente componentes com regras de calibração/vencimento temporal monitorado.</i>", val_style))
    elements.append(Spacer(1, 6))

    venc_headers = [
        Paragraph("<b>Slot / Posição</b>", table_header_style),
        Paragraph("<b>Equipamento</b>", table_header_style),
        Paragraph("<b>Part Number (PN)</b>", table_header_style),
        Paragraph("<b>Serial (SN)</b>", table_header_style),
        Paragraph("<b>Tipo Controle</b>", table_header_style),
        Paragraph("<b>Próximo Vencimento</b>", table_header_style),
    ]
    
    venc_rows = [venc_headers]

    if not itens_controlados:
        venc_rows.append([
            Paragraph("---", cell_style_center),
            Paragraph(sem_vencimentos, cell_style),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
        ])
    else:
        for inst in itens_controlados:
            slot_nome = _texto(inst.slot.nome_posicao)
            item = inst.item
            nome_eq = _texto(item.modelo.nome_generico)
            pn = _texto(item.modelo.part_number)
            sn = _texto(item.numero_serie)

            for ctrl in sorted(item.controles_vencimento, key=lambda c: c.tipo_controle.nome):
                tipo_ctrl_nome = _texto(ctrl.tipo_controle.nome)
                prorrogado_ate = prazo_prorrogado(ctrl)
                dt_venc = _data(prorrogado_ate or ctrl.data_vencimento)
                status_venc = calcular_status_vencimento(
                    ctrl.data_vencimento, dias_aviso=ctrl.tipo_controle.dias_aviso, prorrogado_ate=prorrogado_ate
                )

                venc_color = "#166534"
                if status_venc == "VENCIDO":
                    venc_color = "#991B1B"
                elif status_venc == "VENCENDO":
                    venc_color = "#854D0E"
                elif status_venc == "PRORROGADO":
                    venc_color = "#1D4ED8"

                venc_para = Paragraph(f"{dt_venc}<br/><font color='{venc_color}'><b>({status_venc})</b></font>", cell_style_center)

                venc_rows.append([
                    Paragraph(slot_nome, cell_style),
                    Paragraph(nome_eq, cell_style),
                    Paragraph(pn, cell_style_center),
                    Paragraph(sn, cell_style_center),
                    Paragraph(tipo_ctrl_nome, cell_style_center),
                    venc_para,
                ])

    venc_table = Table(venc_rows, colWidths=[90, 110, 85, 75, 80, 80])
    venc_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1F497D")),
        ('ALIGN', (0,0), (-1,0), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
    ]))
    elements.append(venc_table)

    # --- QUEBRA DE PÁGINA OBRIGATÓRIA PARA O BLOCO 4 (INVENTÁRIO) ---
    elements.append(PageBreak())

    # --- BLOCO 4: INVENTÁRIO COMPLETO DA AERONAVE (Em Página Dedicada) ---
    elements.append(Paragraph(f"<b>4. INVENTÁRIO COMPLETO DA AERONAVE ({matricula})</b>", section_heading))
    # elements.append(Paragraph("<i>Relação geral de todos os equipamentos aviônicos instalados na célula.</i>", val_style))
    elements.append(Spacer(1, 6))

    inv_full_headers = [
        Paragraph("<b>Slot / Posição</b>", table_header_style),
        Paragraph("<b>Part Number (PN)</b>", table_header_style),
        Paragraph("<b>S/N no SAA29</b>", table_header_style),
        Paragraph("<b>S/N real</b>", table_header_style),
        Paragraph("<b>Data Instalação</b>", table_header_style),
    ]
    
    inv_full_rows = [inv_full_headers]

    if not todas_instalacoes:
        inv_full_rows.append([
            Paragraph("---", cell_style_center),
            Paragraph(sem_inventario, cell_style),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
        ])
    else:
        for inst in todas_instalacoes:
            slot_nome = _texto(inst.slot.nome_posicao)
            item = inst.item
            pn = _texto(item.modelo.part_number)
            sn = _texto(item.numero_serie)
            real_campo = Paragraph("", manual_field_style)
            dt_inst = _data(inst.data_instalacao)

            inv_full_rows.append([
                Paragraph(slot_nome, cell_style),
                Paragraph(pn, cell_style_center),
                Paragraph(sn, cell_style_center),
                real_campo,
                Paragraph(dt_inst, cell_style_center),
            ])

    inv_full_table = Table(inv_full_rows, colWidths=[130, 110, 100, 100, 80])
    inv_full_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1F497D")),
        ('ALIGN', (0,0), (-1,0), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
    ]))
    elements.append(inv_full_table)

    # 4. Construir PDF em memória
    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return _nome_do_arquivo("OS_Inspecao", inspecao, oficina), pdf_bytes


async def gerar_pdf_checklist_inspecao(
    db: AsyncSession, inspecao_id: uuid.UUID, escopo: Escopo
) -> tuple[str, bytes]:
    """Checklist da oficina do documento, se ela já tem o seu no sistema: (nome do arquivo, conteúdo)."""
    inspecao, oficina = await _carregar_inspecao_para_pdf(db, inspecao_id, escopo)
    if oficina not in CHECKLISTS:
        raise domain_exc.EntidadeNaoEncontradaError(f"O checklist de {oficina} ainda não existe no sistema.")
    _, itens_controlados = await _carregar_instalacoes_aeronave(db, inspecao.aeronave_id, oficina)
    if not escopo.pode_ver(Janela.VENCIMENTOS, oficina):
        itens_controlados = []
    return _nome_do_arquivo("Checklist_Inspecao", inspecao, oficina), CHECKLISTS[oficina](inspecao, itens_controlados)


def _checklist_bet(inspecao: Inspecao, itens_controlados: list[Instalacao]) -> bytes:
    """
    Gera o PDF formatado (A4 Retrato) do Checklist de Delineamento da Inspeção contendo:
    - 1. Identificação da Aeronave e Inspeção
    - 2. Relatório de Voo (Checklist + Tabela de Vencimentos e Calibrações Controladas)
    - 3. Inspeção Visual (Checklist + Versões OFP MDP)
    - 4. Checks dos Sistemas (Cabine 1P e Cabine 2P)
    - 5. Delineamento e SILOMS
    - 6. Discrepâncias / Observações Encontradas
    - Bloco de Assinatura do Inspetor de Eletrônica
    """
    # 3. Montar documento PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "HeaderTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=14,
        textColor=colors.HexColor("#1F497D"),
        alignment=TA_CENTER,
    )

    subtitle_style = ParagraphStyle(
        "HeaderSubTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=12,
        textColor=colors.HexColor("#333333"),
        alignment=TA_CENTER,
    )

    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=11.5,
        textColor=colors.HexColor("#FFFFFF"),
        backColor=colors.HexColor("#1F497D"),
        spaceBefore=7,
        spaceAfter=5,
        borderPadding=(4, 6, 4, 6),
    )

    subsection_heading = ParagraphStyle(
        "SubSectionHeading",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=10.5,
        textColor=colors.HexColor("#1F497D"),
        spaceBefore=5,
        spaceAfter=3,
    )

    label_style = ParagraphStyle(
        "LabelStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#1F497D"),
    )

    val_style = ParagraphStyle(
        "ValueStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#111111"),
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#FFFFFF"),
        alignment=TA_CENTER,
    )

    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#222222"),
    )

    cell_style_center = ParagraphStyle(
        "TableCellCenter",
        parent=cell_style,
        alignment=TA_CENTER,
    )

    manual_box_style = ParagraphStyle(
        "ManualBox",
        parent=cell_style_center,
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#555555"),
    )

    elements = []

    # --- CABEÇALHO PADRÃO FAB / SAA29 ---
    header_data = [
        [
            Paragraph("<b>FORÇA AÉREA BRASILEIRA</b><br/>SISTEMA DE GESTÃO DE PANES E MANUTENÇÃO — ELETRÔNICA A-29 (SAA29)", title_style),
        ],
        [
            Paragraph("<b>CHECKLIST DE ELETRÔNICA — DELINEAMENTO DE INSPEÇÕES A-29</b>", subtitle_style)
        ]
    ]
    header_table = Table(header_data, colWidths=[520])
    header_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    elements.append(header_table)
    elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1F497D"), spaceBefore=4, spaceAfter=8))

    # --- BLOCO 1: IDENTIFICAÇÃO DA AERONAVE E INSPEÇÃO ---
    elements.append(Paragraph("<b>1. IDENTIFICAÇÃO DA AERONAVE E INSPEÇÃO</b>", section_heading))

    matricula = _texto(inspecao.aeronave.matricula if inspecao.aeronave else None)
    tipos_str = _texto(" / ".join(t.nome for t in inspecao.tipos_aplicados))
    aberto_por_str = _sigla(inspecao.aberto_por)
    
    dt_inicio = _data(inspecao.data_inicio)
    dt_dpe = _data(inspecao.data_fim_prevista)

    info_data = [
        [
            Paragraph("<b>Aeronave (ANV):</b>", label_style), Paragraph(matricula, val_style),
            Paragraph("<b>Tipo(s) Inspeção:</b>", label_style), Paragraph(tipos_str, val_style),
        ],
        [
            Paragraph("<b>Data Início:</b>", label_style), Paragraph(dt_inicio, val_style),
            Paragraph("<b>Inspetor Responsável:</b>", label_style), Paragraph(aberto_por_str, val_style),
        ],
        [
            Paragraph("<b>Status:</b>", label_style), Paragraph(_situacao(inspecao, "BET"), val_style),
            Paragraph("<b>DPE (Previsão):</b>", label_style), Paragraph(dt_dpe, val_style),
        ]
    ]

    info_table = Table(info_data, colWidths=[110, 150, 110, 150])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 8))

    def build_checklist_table(items, col_widths=(28, 352, 60, 80)):
        headers = [
            Paragraph("<b>Item</b>", table_header_style),
            Paragraph("<b>Descrição da Tarefa de Inspeção / Delineamento</b>", table_header_style),
            Paragraph("<b>Status</b>", table_header_style),
            Paragraph("<b>Visto / Obs.</b>", table_header_style),
        ]
        rows = [headers]
        for num, text, extra_info in items:
            desc_content = f"<b>{text}</b>"
            if extra_info:
                desc_content += f"<br/><font color='#555555'>{extra_info}</font>"
            
            rows.append([
                Paragraph(f"<b>{num:02d}</b>" if isinstance(num, int) else f"<b>{num}</b>", cell_style_center),
                Paragraph(desc_content, cell_style),
                Paragraph("[  ] OK<br/>[  ] PNE", manual_box_style),
                Paragraph("________", cell_style_center),
            ])

        t = Table(rows, colWidths=col_widths)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1F497D")),
            ('ALIGN', (0,0), (-1,0), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F8FAFC")]),
            ('TOPPADDING', (0,0), (-1,-1), 3),
            ('BOTTOMPADDING', (0,0), (-1,-1), 3),
            ('LEFTPADDING', (0,0), (-1,-1), 4),
            ('RIGHTPADDING', (0,0), (-1,-1), 4),
        ]))
        return t

    # --- BLOCO 2: RELATÓRIO DE VOO ---
    elements.append(Paragraph("<b>2. RELATÓRIO DE VOO</b>", section_heading))
    items_relatorio = [
        (1, "Verificar as Panes de Parte 2 e Horas de Célula da ANV", None),
        (2, "Verificar as Panes de Parte 3", None),
        (3, "Verificar os Itens a vencer na Parte 4", None),
    ]
    elements.append(build_checklist_table(items_relatorio))
    elements.append(Spacer(1, 6))

    # Tabela de Vencimentos e Calibrações Controladas (Solicitado no Aceite)
    elements.append(Paragraph("<b>VENCIMENTOS E CALIBRAÇÕES CONTROLADAS DA AERONAVE</b>", subsection_heading))
    venc_headers = [
        Paragraph("<b>Slot / Posição</b>", table_header_style),
        Paragraph("<b>Equipamento</b>", table_header_style),
        Paragraph("<b>Part Number (PN)</b>", table_header_style),
        Paragraph("<b>Serial (SN)</b>", table_header_style),
        Paragraph("<b>Tipo Controle</b>", table_header_style),
        Paragraph("<b>Próximo Vencimento</b>", table_header_style),
    ]
    venc_rows = [venc_headers]

    if not itens_controlados:
        venc_rows.append([
            Paragraph("---", cell_style_center),
            Paragraph("Nenhum item com vencimento controlado instalado na aeronave.", cell_style),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
            Paragraph("---", cell_style_center),
        ])
    else:
        for inst in itens_controlados:
            slot_nome = _texto(inst.slot.nome_posicao)
            item = inst.item
            nome_eq = _texto(item.modelo.nome_generico)
            pn = _texto(item.modelo.part_number)
            sn = _texto(item.numero_serie)

            for ctrl in sorted(item.controles_vencimento, key=lambda c: c.tipo_controle.nome):
                tipo_ctrl_nome = _texto(ctrl.tipo_controle.nome)
                prorrogado_ate = prazo_prorrogado(ctrl)
                dt_venc = _data(prorrogado_ate or ctrl.data_vencimento)
                status_venc = calcular_status_vencimento(
                    ctrl.data_vencimento, dias_aviso=ctrl.tipo_controle.dias_aviso, prorrogado_ate=prorrogado_ate
                )

                venc_color = "#166534"
                if status_venc == "VENCIDO":
                    venc_color = "#991B1B"
                elif status_venc == "VENCENDO":
                    venc_color = "#854D0E"
                elif status_venc == "PRORROGADO":
                    venc_color = "#1D4ED8"

                venc_para = Paragraph(f"{dt_venc}<br/><font color='{venc_color}'><b>({status_venc})</b></font>", cell_style_center)

                venc_rows.append([
                    Paragraph(slot_nome, cell_style),
                    Paragraph(nome_eq, cell_style),
                    Paragraph(pn, cell_style_center),
                    Paragraph(sn, cell_style_center),
                    Paragraph(tipo_ctrl_nome, cell_style_center),
                    venc_para,
                ])

    venc_table = Table(venc_rows, colWidths=[90, 110, 85, 75, 80, 80])
    venc_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1F497D")),
        ('ALIGN', (0,0), (-1,0), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
    ]))
    elements.append(venc_table)
    elements.append(Spacer(1, 8))

    # --- BLOCO 3: INSPEÇÃO VISUAL ---
    elements.append(Paragraph("<b>3. INSPEÇÃO VISUAL</b>", section_heading))
    items_visual = [
        (4, "Verificar o estado geral do Descarregador de estática do TDP de Nariz e selagem dos parafusos", None),
        (5, "Verificar o estado geral dos conjuntos (descarregadores e Parafusos) das superfícies de comando quanto à corrosão", None),
        (6, "Verificar o estado geral das antenas quanto à instalação, corrosão e selagem", None),
        (7, "Verificar o estado geral dos equipamentos nos compartimentos eletrônico e de V/UHF, quanto a instalação, plugs, corrosão e vencimentos", None),
        (8, "Verificar a Instalação dos equipamentos nas cabines 1p/2p, quanto à correta fixação", None),
        (9, "Verificar o estado geral das telas CMFD’s, HUD e UFCP, quanto a arranhões e trincas", None),
        (10, "Verificar o estado geral e a instalação dos cabos de comunicação nos assentos 1p/2p", None),
        (11, "Verificar o estado Geral dos knob’s de controle dos equipamentos eletrônicos nas cabines 1p/2p", None),
        (12, "Verificar Estado geral e instalação (frenos) dos Stick Grips 1p/2p", None),
        (13, "Verificar Estado geral e instalação PTT e TDC das manetes 1p/2p", None),
        (14, "Ligar a aeronave e verificar as Falhas ativas nas páginas PFL e BIT", None),
    ]
    elements.append(build_checklist_table(items_visual))
    elements.append(Spacer(1, 6))

    ofp_data = [
        [
            Paragraph("<b>VERSÕES OFP MDP:</b>", label_style),
            Paragraph("<b>MDP1:</b> ___________________________ [  ] CHECKLIST MDP1", val_style),
            Paragraph("<b>MDP2:</b> ___________________________ [  ] CHECKLIST MDP2", val_style),
        ]
    ]
    ofp_table = Table(ofp_data, colWidths=[110, 205, 205])
    ofp_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    elements.append(ofp_table)
    elements.append(Spacer(1, 8))

    # --- BLOCO 4: CHECKS DOS SISTEMAS ---
    elements.append(Paragraph("<b>4. CHECKS DOS SISTEMAS</b>", section_heading))
    
    elements.append(Paragraph("<b>4.1. Na Cabine do 1P (Piloto):</b>", subsection_heading))
    items_1p = [
        (15, "Colocar o EGIR para o Modo TEST, após o END TEST colocar para alinhamento no modo STHD e verificar se o READY cicla com menos de 1 min", "Parâmetros: HDG EGIR: ________ | HDG BCKP: ________"),
        (16, "Checar o funcionamento e validade do GPS STANDALONE", None),
        (17, "Checar o funcionamento interfone, ajuste do VOX do volume, PTT do manche 1p e tecla PTT do ASP 1p", None),
        (18, "Checar o correto funcionamento dos alertas FIRE, WARN e CAUTION tanto na sua forma visual (Botões em cima dos CMFD’s, EICAS e HUD) quanto Aural (Fones)", None),
        (19, "Checar o áudio e indicações (PÁGINA ADHSI) do VOR, DME, ADF e fazer check rádio com V/UHF1 e V/UHF2", None),
        (20, "Realizar BIT teste dos sistemas nas páginas BIT P e BIT M, verificar falhas de DATALINK (VUHF2 024/025 FAIL)", None),
        (21, "Verificar o funcionamento do HUD, da CHVC, do UFCP de todas as suas teclas e observar a existência de falhas de pixels ou indicações", None),
        (22, "Realizar o teste da ARTU", None),
        (23, "Realizar teste do HOTAS e dos botões de comando dos compensadores Pitch, Roll e Yaw", None),
        (24, "Realizar teste do P.A", None),
        (25, "Checar o funcionamento da iluminação dos painéis no modo noturno, bem como a atenuação do Brilho dos CMFD’s e HUD/UFCP", None),
    ]
    elements.append(build_checklist_table(items_1p))
    elements.append(Spacer(1, 6))

    elements.append(Paragraph("<b>4.2. Na Cabine do 2P (Copiloto):</b>", subsection_heading))
    items_2p = [
        (26, "Checar funcionamento interfone, ajuste do VOX do volume, PTT do manche 2p e tecla PTT do ASP 2p", None),
        (27, "Checar o correto funcionamento dos alertas FIRE, WARN e CAUTION tanto na sua forma visual (Botões em cima dos CMFD’s, EICAS e HUD) quanto Aural (Fones)", None),
        (28, "Checar o áudio e indicações (PÁGINA ADHSI) do VOR, DME, ADF e fazer check rádio com V/UHF1 e V/UHF2", None),
        (29, "Realizar o teste da ARTU", None),
        (30, "Realizar teste do HOTAS e dos botões de comando dos compensadores Pitch, Roll e Yaw", None),
        (31, "Checar o funcionamento da iluminação dos painéis no modo noturno, bem como a atenuação do Brilho dos CMFD’s e HUD/UFCP", None),
        (32, "Checar o Funcionamento dos Botões ON/OFF dos CMFD", None),
    ]
    elements.append(build_checklist_table(items_2p))
    elements.append(Spacer(1, 8))

    # --- BLOCO 5: DELINEAMENTO ---
    elements.append(Paragraph("<b>5. DELINEAMENTO E SILOMS</b>", section_heading))
    items_delineamento = [
        (33, "Preencher o Delineamento e lançar as tarefas delineadas no SILOMS", None),
    ]
    elements.append(build_checklist_table(items_delineamento))
    elements.append(Spacer(1, 8))

    # --- BLOCO 6: DISCREPÂNCIAS E OBSERVAÇÕES ---
    elements.append(Paragraph("<b>6. DISCREPÂNCIAS / OBSERVAÇÕES ENCONTRADAS</b>", section_heading))
    
    disc_data = [
        [Paragraph("<i>Espaço destinado para anotação manual de panes ou discrepâncias encontradas durante a inspeção:</i><br/><br/><br/><br/><br/>", manual_box_style)]
    ]
    disc_table = Table(disc_data, colWidths=[520])
    disc_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#FFFFFF")),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    elements.append(disc_table)
    elements.append(Spacer(1, 14))

    # --- BLOCO DE ASSINATURA ---
    sig_data = [
        [
            Paragraph("<b>INSPETOR DE ELETRÔNICA:</b>", label_style),
            Paragraph(f"_____________________________ ({aberto_por_str})" if aberto_por_str != "---" else "____________________________________________", val_style),
            Paragraph("<b>DATA:</b>", label_style),
            Paragraph("____/____/________", val_style),
        ]
    ]
    sig_table = Table(sig_data, colWidths=[130, 210, 50, 130])
    sig_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    elements.append(sig_table)

    # 4. Construir PDF em memória
    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


# Oficina sem checklist aqui não tem o botão na tela. O da Elétrica entra quando existir
# (docs/backlog/oficinas/PENDENCIAS.md).
CHECKLISTS = {"BET": _checklist_bet}
