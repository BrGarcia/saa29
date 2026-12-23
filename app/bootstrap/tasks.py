"""
app/bootstrap/tasks.py
Gerenciamento de tarefas em segundo plano e backups (R2).
"""

import sys
import logging
import asyncio
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


# --- Estado Global para Backups ---
_db_dirty: bool = False          # True quando há escrita não salva no R2
_backup_task: Optional[asyncio.Task] = None  # asyncio.Task do debounce em andamento
_BACKUP_DEBOUNCE_SECONDS = 120   # aguarda 2 min após última escrita antes de enviar
_main_loop: Optional[asyncio.AbstractEventLoop] = None


def set_main_loop(loop: asyncio.AbstractEventLoop) -> None:
    """Define o event loop principal para agendamento de tarefas."""
    global _main_loop
    _main_loop = loop


def mark_db_dirty(*args, **kwargs) -> None:
    """Chamado pelo SQLAlchemy after_commit. Agenda o backup com debounce."""
    global _db_dirty
    _db_dirty = True
    _schedule_debounced_backup()


def _schedule_debounced_backup() -> None:
    """Cancela qualquer backup pendente e agenda um novo após DEBOUNCE segundos (thread-safe)."""
    global _main_loop

    if _main_loop is None or _main_loop.is_closed():
        return

    def _schedule():
        global _backup_task
        if _backup_task and not _backup_task.done():
            _backup_task.cancel()
        _backup_task = _main_loop.create_task(_debounced_backup())

    _main_loop.call_soon_threadsafe(_schedule)


async def _debounced_backup() -> None:
    """Aguarda o debounce e executa o backup se o banco estiver sujo."""
    global _db_dirty

    try:
        await asyncio.sleep(_BACKUP_DEBOUNCE_SECONDS)
        if _db_dirty:
            await run_r2_backup()
            _db_dirty = False
    except asyncio.CancelledError:
        pass  # Nova escrita chegou — será reagendado pelo próximo commit


async def run_r2_backup() -> None:
    """Executa backup assíncrono do banco SQLite para o Cloudflare R2."""
    try:
        process = await asyncio.create_subprocess_exec(
            sys.executable, "scripts/maintenance/r2_manager.py", "backup",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        # Add timeout to avoid hanging indefinitely
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=60.0)
            if process.returncode == 0:
                logger.info("[R2 Backup] %s", stdout.decode().strip())
            else:
                logger.warning("[R2 Backup] Falha: %s", stderr.decode().strip())
        except asyncio.TimeoutError:
            process.kill()
            await process.communicate()
            logger.error("[R2 Backup] Timeout após 60 segundos.")
    except Exception as exc:
        logger.error("[R2 Backup] Erro inesperado: %s", exc)


async def token_cleanup_task() -> None:
    """Executa a limpeza de tokens expirados a cada hora."""
    from app.bootstrap.database import get_session_factory
    from app.modules.auth.service import limpar_tokens_expirados
    
    while True:
        try:
            async with get_session_factory()() as session:
                await limpar_tokens_expirados(session)
                await session.commit()
            logger.info("[Token Cleanup] Limpeza de tokens executada com sucesso.")
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("[Token Cleanup] Erro na limpeza: %s", exc)
        await asyncio.sleep(3600)  # Roda a cada 1 hora


async def anexos_travados_cleanup_task() -> None:
    """Marca anexos presos em 'processando' há mais de 30min como ERRO.

    Mitigação mínima para a falta de durabilidade do BackgroundTasks do
    FastAPI (relatorio_panes_service.md, item #5): sem isso, um anexo cuja
    task de processamento não rodou (reinício/crash do processo) fica
    eternamente como "processando" e trava a UI.
    """
    from app.bootstrap.database import get_session_factory
    from app.modules.panes.service import limpar_anexos_processando_antigos

    while True:
        try:
            async with get_session_factory()() as session:
                quantidade = await limpar_anexos_processando_antigos(session)
                await session.commit()
            if quantidade:
                logger.warning(
                    "[Anexos Travados] %d anexo(s) preso(s) em 'processando' marcado(s) como ERRO.",
                    quantidade,
                )
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("[Anexos Travados] Erro na limpeza: %s", exc)
        await asyncio.sleep(900)  # Roda a cada 15 minutos


async def recuperar_jobs_upload_interrompidos(session: Optional[AsyncSession] = None) -> int:
    """
    Verifica se há jobs de upload em status PROCESSANDO ou ENVIANDO cujos processos ou conexões
    foram interrompidos (crash/restart). Marca o status como FALHOU para liberar o bloqueio e permitir
    que o usuário tente novamente.
    """
    from sqlalchemy import select
    from app.bootstrap.database import get_session_factory
    from app.modules.publicacoes.models import PublicacoesUploadJob
    from app.shared.core.enums import StatusUploadJob
    from app.shared.core.processo import processo_esta_ativo
    from app.shared.core.storage import get_storage_service

    async def _executar_recuperacao(sess: AsyncSession) -> int:
        recuperados = 0
        jobs = (
            await sess.execute(
                select(PublicacoesUploadJob).where(
                    PublicacoesUploadJob.status.in_([StatusUploadJob.PROCESSANDO, StatusUploadJob.ENVIANDO])
                )
            )
        ).scalars().all()

        storage = None

        for job in jobs:
            if job.status == StatusUploadJob.PROCESSANDO:
                processo_ativo = False
                if job.processo_pid:
                    processo_ativo = processo_esta_ativo(job.processo_pid)

                if not processo_ativo:
                    job.status = StatusUploadJob.FALHOU
                    job.etapa = "Processo interrompido"
                    job.erro = "Processo de tratamento interrompido pelo servidor (crash/restart). Reenvie a edição."
                    recuperados += 1
            elif job.status == StatusUploadJob.ENVIANDO:
                # Todo job em ENVIANDO encontrado no startup teve a conexão cortada pelo restart
                job.status = StatusUploadJob.FALHOU
                job.etapa = "Envio interrompido"
                job.erro = "Sessão de upload interrompida pela reinicialização do servidor. Reenvie o arquivo."
                recuperados += 1

                if job.upload_id_r2 and job.file_key:
                    try:
                        if storage is None:
                            storage = get_storage_service()
                        await storage.abortar_multipart(job.file_key, job.upload_id_r2)
                    except Exception as exc_st:
                        logger.warning("[Uploads] Falha ao abortar multipart para job órfão %s: %s", job.id, exc_st)

        if recuperados:
            await sess.commit()
            logger.warning(
                "[Uploads] %d job(s) de upload interrompido(s) recuperado(s) e marcado(s) como FALHOU.",
                recuperados,
            )
        return recuperados

    try:
        if session is not None:
            return await _executar_recuperacao(session)
        else:
            session_factory = get_session_factory()
            async with session_factory() as sess:
                return await _executar_recuperacao(sess)
    except Exception as exc:
        logger.error("[Uploads] Erro na verificação de jobs interrompidos: %s", exc)
        return 0


def recuperar_atualizacao_dos_manuais() -> None:
    """Se o servidor caiu no meio de uma atualização dos manuais, devolve o acervo a um
    estado inteiro e refaz a busca. Nunca impede a partida."""
    try:
        from app.bootstrap.config import get_settings
        from app.modules.manuais import atualizacao

        s = get_settings()
        atualizacao.recuperar_na_partida(
            atualizacao.Lugar.de(s.manuais_acervo_dir, s.manuais_indice_dir),
            atualizacao.disparar_processo,
        )
    except Exception:
        logger.exception("[Manuais] Falha ao recuperar uma atualização interrompida.")


async def processamento_noturno_task() -> None:
    """
    Loop que dispara o processamento de jobs de upload com
    modo_processamento=AGENDADO no horário configurado (publicacoes_processamento_hora_utc).

    Não precisa controlar "já disparei hoje": o índice único parcial
    `uq_publicacoes_upload_jobs_ativo_unico` garante no máximo 1 job em
    ENVIANDO/AGUARDANDO_PROCESSAMENTO/PROCESSANDO por vez, então assim que
    este loop dispara o job encontrado, ele sai de AGUARDANDO_PROCESSAMENTO
    e a checagem seguinte (ainda dentro da mesma hora) não encontra mais nada.
    """
    from datetime import datetime, timezone
    from sqlalchemy import select
    from app.bootstrap.config import get_settings
    from app.bootstrap.database import get_session_factory
    from app.modules.publicacoes import service
    from app.modules.publicacoes.models import PublicacoesUploadJob
    from app.shared.core.enums import StatusUploadJob

    while True:
        try:
            hora_alvo = get_settings().publicacoes_processamento_hora_utc
            if datetime.now(timezone.utc).hour == hora_alvo:
                async with get_session_factory()() as session:
                    job = (
                        await session.execute(
                            select(PublicacoesUploadJob).where(
                                PublicacoesUploadJob.status == StatusUploadJob.AGUARDANDO_PROCESSAMENTO
                            )
                        )
                    ).scalar_one_or_none()
                    if job is not None:
                        logger.info(
                            "[Processamento Noturno] Disparando job %s (rótulo %s).", job.id, job.rotulo
                        )
                        try:
                            await service.disparar_worker_processamento(session, job)
                        except service.DisparoWorkerError as exc:
                            logger.error(
                                "[Processamento Noturno] Falha ao disparar job %s: %s", job.id, exc
                            )
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("[Processamento Noturno] Erro no loop: %s", exc)
        await asyncio.sleep(900)  # checa a cada 15 minutos


def is_db_dirty() -> bool:
    """Retorna se há alterações pendentes de backup."""
    return _db_dirty

def get_backup_debounce_seconds() -> int:
    """Retorna o tempo de debounce configurado."""
    return _BACKUP_DEBOUNCE_SECONDS

