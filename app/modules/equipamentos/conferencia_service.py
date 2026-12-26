"""
app/modules/equipamentos/conferencia_service.py
Conferência do inventário do SAA29 com a planilha do SILOMS.

Somente leitura: compara e devolve o resultado, sem gravar nada no banco nem
guardar o arquivo. A gravação a partir da planilha é outro fluxo
(xlsx_service, em /configuracoes).
"""
import asyncio
import logging
import uuid
from collections import Counter

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.equipamentos import service as equip_service
from app.modules.equipamentos.models import ModeloEquipamento, SlotInventario
from app.modules.equipamentos.part_number import pn_equivalente
from app.modules.equipamentos.schemas import (
    ConferenciaSilomsItem,
    ConferenciaSilomsOut,
    InventarioItemOut,
    ResultadoConferencia,
)
from app.modules.equipamentos.xlsx_service import (
    PN_FORA_DA_PLANILHA,
    ler_planilha_siloms,
    localizar_na_planilha,
    sn_vazio,
    validar_tamanho_descompactado,
)
from app.shared.core import exceptions as domain_exc
from app.shared.core.escopo import Escopo

logger = logging.getLogger(__name__)

ChavePlanilha = tuple[str, str]  # (P/N, posição)


def _ler_com_validacao(conteudo: bytes) -> dict[ChavePlanilha, str | None]:
    validar_tamanho_descompactado(conteudo)
    return ler_planilha_siloms(conteudo)


def _descrever(chave: ChavePlanilha, sn: str | None, mostrar_pn: bool) -> str:
    pn, posicao = chave
    partes = [pn] if mostrar_pn else []
    partes.append(f"na posição {posicao}" if posicao else "sem posição")
    partes.append("sem S/N" if sn_vazio(sn) else f"S/N {sn}")
    return ", ".join(partes)


def _pista_nao_localizado(
    chave: ChavePlanilha,
    planilha: dict[ChavePlanilha, str | None],
    sobras: list[ChavePlanilha],
) -> str:
    """Explica por que a posição não foi achada.

    `sobras` são as linhas da planilha que não correspondem a nenhuma posição
    do SAA29. Só elas servem de pista: uma linha que já casou com outra posição
    não é candidata.
    """
    pn, posicao = chave
    mesma_peca = [c for c in sobras if c[0] == pn]
    if mesma_peca:
        achados = "; ".join(_descrever(c, planilha[c], mostrar_pn=False) for c in mesma_peca)
        return f"Na planilha, o P/N está {achados}. No SAA29 a posição é {posicao}."

    parecidas = [c for c in sobras if pn_equivalente(c[0], pn)]
    if parecidas:
        achados = "; ".join(_descrever(c, planilha[c], mostrar_pn=True) for c in parecidas)
        return f"A planilha traz P/N parecido: {achados}."

    if any(c[0] == pn for c in planilha):
        return f"O P/N está na planilha, mas não na posição {posicao}."
    return "O P/N não aparece na planilha."


def _comparar_linha(
    linha: InventarioItemOut,
    chave: ChavePlanilha,
    planilha: dict[ChavePlanilha, str | None],
    chaves_saa29: set[ChavePlanilha],
    sobras: list[ChavePlanilha],
) -> ConferenciaSilomsItem:
    """Classifica uma posição do inventário. Função pura (sem I/O)."""
    sn_saa29 = (linha.numero_serie or "").strip().upper() or None
    na_planilha = localizar_na_planilha(chave, planilha, chaves_saa29)
    sn_siloms = None
    detalhe = ""

    if chave[0] == PN_FORA_DA_PLANILHA:
        resultado = ResultadoConferencia.NAO_COMPARADO
        detalhe = "Tem controle próprio, fora da planilha."
    elif na_planilha is None:
        resultado = ResultadoConferencia.NAO_LOCALIZADO
        detalhe = _pista_nao_localizado(chave, planilha, sobras)
    else:
        valor = planilha[na_planilha]
        sn_siloms = None if sn_vazio(valor) else str(valor).strip().upper()
        if sn_saa29 == sn_siloms:
            resultado = ResultadoConferencia.IGUAL
            if sn_saa29 is None:
                detalhe = "Sem S/N nos dois sistemas."
        else:
            resultado = ResultadoConferencia.SN_DIFERENTE
            if sn_saa29 is None:
                detalhe = "Sem S/N no SAA29."
            elif sn_siloms is None:
                detalhe = "Sem S/N no SILOMS."
            else:
                detalhe = "Verificar a plaqueta na aeronave."
        if na_planilha != chave:
            detalhe = f"{detalhe} P/N no SILOMS: {na_planilha[0]}.".strip()

    return ConferenciaSilomsItem(
        sistema=linha.sistema,
        nome_posicao=linha.nome_posicao,
        part_number=linha.part_number,
        oficina=linha.oficina,
        sn_saa29=sn_saa29,
        sn_siloms=sn_siloms,
        resultado=resultado,
        detalhe=detalhe,
    )


async def conferir_com_siloms(
    db: AsyncSession,
    aeronave_id: uuid.UUID,
    conteudo: bytes,
    conferido_por: str,
    escopo: Escopo,
) -> ConferenciaSilomsOut:
    """Compara o inventário da aeronave com a planilha, sem gravar nada.

    A planilha traz a aeronave inteira. Cada um confere só as posições das oficinas
    que vê, mas as chaves são as de todas: sem isso, a linha de uma oficina viraria
    pista errada para a posição da outra.

    Raises:
        EntidadeNaoEncontradaError: aeronave inexistente.
        SAA29BaseException (422): arquivo ilegível ou sem nenhum equipamento.
    """
    inventario = await equip_service.listar_inventario_aeronave(db, aeronave_id, escopo)
    matricula = (
        await db.execute(select(Aeronave.matricula).where(Aeronave.id == aeronave_id))
    ).scalar_one()
    chaves = {
        slot_id: (pn.strip().upper(), (posicao or "").strip().upper())
        for slot_id, pn, posicao in await db.execute(
            select(SlotInventario.id, ModeloEquipamento.part_number, SlotInventario.posicao_xlsx)
            .join(ModeloEquipamento, SlotInventario.modelo_id == ModeloEquipamento.id)
            .where(SlotInventario.ativo.is_(True))
        )
    }

    try:
        # O openpyxl é síncrono: em thread separada, não trava as demais requisições.
        planilha = await asyncio.to_thread(_ler_com_validacao, conteudo)
    except Exception as exc:
        logger.warning("Planilha do SILOMS ilegível na conferência da aeronave %s: %r", matricula, exc)
        raise domain_exc.SAA29BaseException(
            "Não foi possível ler o arquivo. Envie a planilha baixada do SILOMS, no formato .xlsx.",
            status_code=422,
        ) from exc
    if not planilha:
        raise domain_exc.SAA29BaseException(
            "Nenhum equipamento encontrado na planilha. Confira se o arquivo é o inventário baixado do SILOMS.",
            status_code=422,
        )

    chaves_saa29 = set(chaves.values())
    sobras = [chave for chave in planilha if chave not in chaves_saa29]
    itens = [_comparar_linha(linha, chaves[linha.slot_id], planilha, chaves_saa29, sobras) for linha in inventario]
    totais = Counter(item.resultado for item in itens)

    return ConferenciaSilomsOut(
        matricula=matricula,
        conferido_por=conferido_por,
        total=len(itens),
        sn_diferentes=totais[ResultadoConferencia.SN_DIFERENTE],
        nao_localizados=totais[ResultadoConferencia.NAO_LOCALIZADO],
        iguais=totais[ResultadoConferencia.IGUAL],
        itens=itens,
    )
