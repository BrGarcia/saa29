"""
app/modules/equipamentos/xlsx_service.py
Serviço de processamento de inventário via arquivo XLSX.
"""
import logging
import os
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from io import BytesIO
from dataclasses import dataclass, field

import jwt
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap.config import get_settings
from app.modules.aeronaves.models import Aeronave
from app.modules.equipamentos.models import ModeloEquipamento, SlotInventario
from app.modules.equipamentos import schemas, service as equip_service
from app.modules.equipamentos.part_number import pn_equivalente
from app.shared.core import exceptions as domain_exc
from app.shared.core.escopo import Escopo

logger = logging.getLogger(__name__)

# RISCO-02 (achados_equipamentos.md): a prévia e a confirmação do XLSX não
# tinham nenhum vínculo do lado do servidor — a confirmação recebia
# `aeronave_id` cru do payload, sem checar se era o mesmo que a prévia
# calculou pelo nome do arquivo, nem se os slots confirmados pertenciam de
# fato à prévia. O token abaixo assina (aeronave_id + slot_ids da prévia)
# para que a confirmação possa validar contra o que foi realmente exibido.
# noqa S105: discriminador de tipo do token, nao o segredo que o assina.
_PREVIEW_TOKEN_TYPE = "xlsx_inventario_preview"  # noqa: S105
_PREVIEW_TOKEN_TTL_MINUTES = 15

# Beacon: tem controle específico e não costuma vir na planilha do SILOMS.
PN_FORA_DA_PLANILHA = "DK120"

# Um .xlsx é um ZIP: 5 MB enviados podem virar gigabytes em memória. A planilha
# real tem algumas centenas de linhas, muito abaixo deste teto.
_MAX_DESCOMPACTADO = 50 * 1024 * 1024


def validar_tamanho_descompactado(conteudo: bytes) -> None:
    """Rejeita o arquivo antes de abri-lo se ele se expandir além do teto.

    Raises:
        zipfile.BadZipFile: o conteúdo não é um .xlsx.
        ValueError: tamanho descompactado acima do limite.
    """
    with zipfile.ZipFile(BytesIO(conteudo)) as arquivo:
        if sum(parte.file_size for parte in arquivo.infolist()) > _MAX_DESCOMPACTADO:
            raise ValueError("Planilha grande demais depois de descompactada.")


def ler_planilha_siloms(conteudo: bytes) -> dict[tuple[str, str], str | None]:
    """Lê a planilha de inventário do SILOMS: {(P/N, posição): S/N}.

    Colunas usadas, a partir da linha 2: B (P/N), E (posição) e F (S/N).
    """
    wb = load_workbook(filename=BytesIO(conteudo), data_only=True)
    try:
        dados: dict[tuple[str, str], str | None] = {}
        for row in wb.active.iter_rows(min_row=2, values_only=True):
            if len(row) < 6:
                continue
            pn = str(row[1]).strip().upper() if row[1] else None
            posicao = str(row[4]).strip().upper() if row[4] else ""
            sn = str(row[5]).strip() if row[5] else None
            if pn:
                dados[(pn, posicao)] = sn
        return dados
    finally:
        wb.close()


def localizar_na_planilha(
    chave: tuple[str, str],
    planilha: dict[tuple[str, str], str | None],
    chaves_saa29: set[tuple[str, str]],
) -> tuple[str, str] | None:
    """Linha da planilha que corresponde a uma posição do SAA29.

    Vale o P/N idêntico ou, na falta dele, o que só difere depois do último
    hífen, sempre na mesma posição. Uma linha que é a exata de outra posição
    não é aproveitada, e duas candidatas ao mesmo tempo não são escolhidas.
    """
    if chave in planilha:
        return chave
    pn, posicao = chave
    candidatas = [
        c for c in planilha
        if c[1] == posicao and c not in chaves_saa29 and pn_equivalente(c[0], pn)
    ]
    return candidatas[0] if len(candidatas) == 1 else None


def sn_vazio(sn: str | None) -> bool:
    """True para as formas de "sem número de série" usadas na planilha."""
    return not sn or sn.lower() in ("none", "", "-")


def _gerar_preview_token(aeronave_id: uuid.UUID, slot_ids: list[uuid.UUID]) -> str:
    settings = get_settings()
    payload = {
        "type": _PREVIEW_TOKEN_TYPE,
        "aeronave_id": str(aeronave_id),
        "slot_ids": sorted(str(s) for s in slot_ids),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=_PREVIEW_TOKEN_TTL_MINUTES),
    }
    return jwt.encode(payload, settings.app_secret_key, algorithm=settings.jwt_algorithm)


def _validar_preview_token(token: str, aeronave_id: uuid.UUID, slot_ids: list[uuid.UUID]) -> None:
    """Confirma que a confirmação corresponde à prévia que a originou.

    Raises:
        ConflitoNegocioError: token ausente/expirado/adulterado, aeronave
            diferente da prévia, ou slot confirmado que não fazia parte dela.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.app_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise domain_exc.ConflitoNegocioError(
            "Prévia expirada ou inválida. Gere uma nova prévia antes de confirmar."
        ) from exc

    if payload.get("type") != _PREVIEW_TOKEN_TYPE:
        raise domain_exc.ConflitoNegocioError("Token de prévia inválido.")
    if payload.get("aeronave_id") != str(aeronave_id):
        raise domain_exc.ConflitoNegocioError(
            "A aeronave da confirmação não corresponde à aeronave da prévia."
        )
    slots_previstos = set(payload.get("slot_ids", []))
    slots_confirmados = {str(s) for s in slot_ids}
    if not slots_confirmados.issubset(slots_previstos):
        raise domain_exc.ConflitoNegocioError(
            "Um ou mais slots confirmados não pertencem à prévia original."
        )


@dataclass
class XlsxPreviewItem:
    """Representa um item individual na prévia do XLSX."""
    slot_id: uuid.UUID
    nome_posicao: str
    pn: str
    posicao_xlsx: str
    sn_encontrado: str | None
    status: str  # 'OK', 'NOT_FOUND', 'REMOVED'
    status_msg: str

@dataclass
class XlsxResultado:
    """Relatório de processamento do XLSX."""
    matricula: str = ""
    total_linhas: int = 0
    pns_encontrados: int = 0
    pns_ignorados: int = 0
    itens_atualizados: int = 0
    erros: list[str] = field(default_factory=list)
    detalhes: list[str] = field(default_factory=list)

@dataclass
class XlsxPreviewResultado:
    """Resultado da etapa de pré-visualização."""
    matricula: str = ""
    aeronave_id: uuid.UUID | None = None
    total_linhas: int = 0
    pns_encontrados: int = 0
    pns_ignorados: int = 0
    itens: list[XlsxPreviewItem] = field(default_factory=list)
    erros: list[str] = field(default_factory=list)
    preview_token: str | None = None

async def obter_previa_xlsx_inventario(
    db: AsyncSession,
    file_content: bytes,
    filename: str,
    escopo: Escopo,
) -> XlsxPreviewResultado:
    """
    Lê o XLSX e gera uma prévia das alterações sem persistir no banco.

    Só entram as posições das oficinas em que a pessoa atua. As das outras contam
    apenas para reconhecer de quem é cada linha da planilha.
    """
    resultado = XlsxPreviewResultado()

    # 1. Extrair matrícula do nome do arquivo
    nome_base = os.path.splitext(filename)[0].strip()
    resultado.matricula = nome_base

    # 2. Buscar aeronave
    res_acft = await db.execute(
        select(Aeronave).where(Aeronave.matricula == nome_base)
    )
    aeronave = res_acft.scalar_one_or_none()
    if not aeronave:
        resultado.erros.append(
            f"Aeronave com matrícula '{nome_base}' não encontrada no sistema."
        )
        return resultado
    
    resultado.aeronave_id = aeronave.id

    # 3. Carregar slots e PNs
    # Slot inativo não existe mais na aeronave e não recebe equipamento.
    res_slots = await db.execute(
        select(SlotInventario, ModeloEquipamento)
        .join(ModeloEquipamento, SlotInventario.modelo_id == ModeloEquipamento.id)
        .where(SlotInventario.ativo.is_(True))
    )
    slots_ativos = res_slots.all()

    # 4. Ler o XLSX
    try:
        xlsx_data = ler_planilha_siloms(file_content)
    except Exception as e:
        logger.exception("Erro ao ler arquivo XLSX de prévia (matrícula %s)", nome_base)
        resultado.erros.append(f"Erro ao ler arquivo XLSX: {str(e)}")
        return resultado

    # 5. Gerar itens de prévia
    chaves_saa29 = {
        (modelo.part_number.upper(), (slot.posicao_xlsx or "").upper()) for slot, modelo in slots_ativos
    }
    for slot, modelo in slots_ativos:
        pn_sistema = modelo.part_number.upper()
        if modelo.oficina not in escopo.atuacao_visivel:
            continue

        # Exceção: Beacon DK120 não costuma vir no XLSX e não deve ser alterado via carga automática
        if pn_sistema == PN_FORA_DA_PLANILHA:
            continue

        resultado.total_linhas += 1
        pos_sistema = slot.posicao_xlsx.upper() if slot.posicao_xlsx else ""
        
        chave = localizar_na_planilha((pn_sistema, pos_sistema), xlsx_data, chaves_saa29)

        if chave:
            sn_xlsx = xlsx_data[chave]
            resultado.pns_encontrados += 1

            if sn_vazio(sn_xlsx):
                sn_final = ""
                status = "REMOVED"
                status_msg = "∅ Removido (vazio no XLSX)"
            else:
                sn_final = sn_xlsx
                status = "OK"
                status_msg = f"✅ SN: {sn_final}"
                if chave[0] != pn_sistema:
                    status_msg += f" (P/N na planilha: {chave[0]})"
        else:
            # Fora da planilha não quer dizer vazio: a posição fica como está.
            resultado.pns_ignorados += 1
            sn_final = None
            status = "NOT_FOUND"
            status_msg = "❓ Fora da planilha: não será alterado"

        resultado.itens.append(XlsxPreviewItem(
            slot_id=slot.id,
            nome_posicao=slot.nome_posicao,
            pn=pn_sistema,
            posicao_xlsx=pos_sistema,
            sn_encontrado=sn_final,
            status=status,
            status_msg=status_msg
        ))

    resultado.preview_token = _gerar_preview_token(
        aeronave.id, [item.slot_id for item in resultado.itens if item.status != "NOT_FOUND"]
    )
    return resultado

async def processar_confirmacao_xlsx(
    db: AsyncSession,
    aeronave_id: uuid.UUID,
    itens: list[schemas.XlsxProcessConfirmItem],
    usuario_id: uuid.UUID,
    preview_token: str,
    escopo: Escopo,
) -> XlsxResultado:
    """
    Processa a lista de itens confirmados e persiste no banco.

    Raises:
        ConflitoNegocioError: `preview_token` ausente/expirado/adulterado, ou
            `aeronave_id`/slots não correspondem à prévia que o gerou
            (RISCO-02, achados_equipamentos.md).
    """
    _validar_preview_token(preview_token, aeronave_id, [item.slot_id for item in itens])

    resultado = XlsxResultado()
    resultado.total_linhas = len(itens)
    slots = {
        slot.id: slot for slot in (await db.execute(select(SlotInventario))).scalars().all()
    }
    posicao_do_sn: dict[tuple[uuid.UUID, str], str] = {}

    for item in itens:
        slot = slots[item.slot_id]
        if item.sn_final:
            # Sem isto, a segunda posição tiraria a peça da primeira em silêncio.
            anterior = posicao_do_sn.setdefault((slot.modelo_id, item.sn_final), slot.nome_posicao)
            if anterior != slot.nome_posicao:
                resultado.detalhes.append(
                    f"{slot.nome_posicao}: a planilha repete o S/N {item.sn_final}, já usado em {anterior}."
                )
                continue
        try:
            dados = schemas.AjusteInventarioCreate(
                aeronave_id=aeronave_id,
                slot_id=item.slot_id,
                numero_serie_real=item.sn_final,
                # Com pode_transferir=False, a planilha troca equipamentos de
                # posição dentro da aeronave, mas não tira nada de outra.
                forcar_transferencia=True,
            )
            resp = await equip_service.ajustar_inventario_item(
                db, dados, escopo, usuario_id, pode_transferir=False
            )
            if resp.sucesso:
                resultado.itens_atualizados += 1
            else:
                resultado.detalhes.append(f"{slot.nome_posicao}: {resp.mensagem}")
        except Exception as e:
            logger.exception("Erro ao processar confirmação de XLSX no slot %s", item.slot_id)
            resultado.erros.append(f"{slot.nome_posicao}: {str(e)}")

    return resultado
