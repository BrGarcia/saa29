"""
app/modules/oficinas/service.py
Regras do cadastro de oficinas.
"""

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.inspecoes.models import Inspecao, InspecaoOficina
from app.modules.oficinas.models import Oficina
from app.shared.core import exceptions as domain_exc
from app.shared.core.enums import StatusInspecao


async def listar_oficinas(db: AsyncSession, incluir_inativas: bool = False) -> list[Oficina]:
    query = select(Oficina).order_by(Oficina.ordem, Oficina.sigla)
    if not incluir_inativas:
        query = query.where(Oficina.ativa.is_(True))
    return list((await db.scalars(query)).all())


async def nome_da_oficina(db: AsyncSession, sigla: str) -> str:
    """Nome para títulos e PDFs."""
    return await db.scalar(select(Oficina.nome).where(Oficina.sigla == sigla)) or sigla


async def definir_ativa(db: AsyncSession, sigla: str, ativa: bool) -> Oficina:
    """
    Ativa ou desativa. Pelo menos uma oficina fica sempre ativa, e a que tem inspeção por
    finalizar não sai: a outra encerraria a inspeção sem ela, e a aeronave seria liberada.
    """
    oficina = await db.get(Oficina, sigla)
    if oficina is None:
        raise domain_exc.EntidadeNaoEncontradaError("Oficina não encontrada.")

    condicoes = [Oficina.sigla == sigla]
    if not ativa:
        abertas = (await db.scalars(
            select(Aeronave.matricula).distinct()
            .join(Inspecao, Inspecao.aeronave_id == Aeronave.id)
            .join(InspecaoOficina, InspecaoOficina.inspecao_id == Inspecao.id)
            .where(
                InspecaoOficina.oficina == sigla, InspecaoOficina.finalizada_em.is_(None),
                Inspecao.status.in_((StatusInspecao.ABERTA.value, StatusInspecao.EM_ANDAMENTO.value)),
            ).order_by(Aeronave.matricula)
        )).all()
        if abertas:
            raise domain_exc.ConflitoNegocioError(
                f"A {oficina.nome} tem inspeção por finalizar: {', '.join(abertas)}. Finalize ou cancele antes de desativar."
            )
        outras = (
            select(func.count()).select_from(Oficina)
            .where(Oficina.ativa.is_(True), Oficina.sigla != sigla).scalar_subquery()
        )
        condicoes.append(outras > 0)
    # Contagem e gravação na mesma instrução: dois pedidos juntos não desativam as duas.
    resultado = await db.execute(update(Oficina).where(*condicoes).values(ativa=ativa))
    if resultado.rowcount == 0:
        raise domain_exc.ConflitoNegocioError("Pelo menos uma oficina precisa ficar ativa.")
    await db.refresh(oficina)
    return oficina
