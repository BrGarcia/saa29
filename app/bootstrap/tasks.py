"""
app/bootstrap/tasks.py
Gerenciamento de tarefas em segundo plano e backups (R2).
"""

import asyncio
import logging
import sys
from pathlib import Path

from sqlalchemy import Engine, event, make_url

from app.shared.core.trava import Trava

logger = logging.getLogger(__name__)


# --- Backup do banco no R2 ---
_db_dirty: bool = False          # True quando há escrita não salva no R2
_backup_task: asyncio.Task | None = None
_BACKUP_DEBOUNCE_SECONDS = 120   # do primeiro registro não salvo até o envio
_BACKUP_RETRY_SECONDS = 300      # depois de uma falha
_main_loop: asyncio.AbstractEventLoop | None = None

_COMANDOS_DE_ESCRITA = ("INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "ALTER", "DROP")


def set_main_loop(loop: asyncio.AbstractEventLoop) -> None:
    """Define o event loop principal para agendamento de tarefas."""
    global _main_loop
    _main_loop = loop


def observar_gravacoes(engine: Engine) -> None:
    """Agenda o backup só quando uma transação que mudou alguma linha é confirmada (LC-05)."""

    @event.listens_for(engine, "after_cursor_execute")
    def _anotar(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip()[:7].upper().startswith(_COMANDOS_DE_ESCRITA) and cursor.rowcount != 0:
            conn.info["gravou"] = True

    @event.listens_for(engine, "commit")
    def _confirmar(conn):
        if conn.info.pop("gravou", False):
            mark_db_dirty()

    @event.listens_for(engine, "rollback")
    def _descartar(conn):
        conn.info.pop("gravou", None)


def mark_db_dirty() -> None:
    """
    Agenda o backup. Quem já está esperando não recomeça a contagem: com uso contínuo, o
    envio nunca aconteceria.
    """
    global _db_dirty
    _db_dirty = True
    if _main_loop is None or _main_loop.is_closed():
        return

    def _agendar():
        global _backup_task
        if _backup_task is None or _backup_task.done():
            _backup_task = _main_loop.create_task(_backup_pendente())

    _main_loop.call_soon_threadsafe(_agendar)


async def _backup_pendente() -> None:
    """Espera e envia, até não restar escrita sem cópia. A falha é tentada de novo."""
    global _db_dirty
    espera = _BACKUP_DEBOUNCE_SECONDS
    while _db_dirty:
        await asyncio.sleep(espera)
        # O que for gravado durante o envio volta a marcar e entra na próxima volta.
        _db_dirty = False
        feito = False
        try:
            feito = await run_r2_backup()
        finally:
            if not feito:
                _db_dirty = True
        espera = _BACKUP_DEBOUNCE_SECONDS if feito else _BACKUP_RETRY_SECONDS


async def encerrar_backup() -> None:
    """No desligamento: cancela a espera e envia o que faltar."""
    if _backup_task and not _backup_task.done():
        _backup_task.cancel()
        await asyncio.gather(_backup_task, return_exceptions=True)
    if _db_dirty:
        logger.info("[R2 Backup] Encerrando com dados não salvos: enviando a cópia final.")
        await run_r2_backup()


async def run_r2_backup() -> bool:
    """Envia o banco ao R2 em outro processo. True só com a confirmação do R2."""
    try:
        process = await asyncio.create_subprocess_exec(
            sys.executable, "scripts/maintenance/r2_manager.py", "backup",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=60.0)
        except asyncio.TimeoutError:
            process.kill()
            await process.communicate()
            logger.error("[R2 Backup] Sem resposta após 60 segundos. Nova tentativa mais tarde.")
            return False
        if process.returncode == 0:
            logger.info("[R2 Backup] %s", stdout.decode(errors="replace").strip())
            return True
        logger.error("[R2 Backup] Falha, nova tentativa mais tarde: %s", stderr.decode(errors="replace").strip())
    except Exception as exc:
        logger.error("[R2 Backup] Erro inesperado: %s", exc)
    return False


# --- Limpezas periódicas ---

_ESPERA_DA_VEZ_SECONDS = 60


async def limpezas_periodicas(database_url: str) -> None:
    """
    As limpezas rodam em um processo só por servidor (LC-19): quem pega a trava. Se ele
    cair ou for reciclado, o sistema operacional a solta e outro assume. A trava fica ao lado
    do banco: cada banco tem a sua, e quem grava nele também grava nela.
    """
    trava = Trava(Path(f"{make_url(database_url).database}.limpezas.lock"))
    presa = False
    try:
        while not (presa := trava.acquire(blocking=False)):  # noqa: ASYNC110  (a trava é de outro processo)
            await asyncio.sleep(_ESPERA_DA_VEZ_SECONDS)
    except OSError as erro:
        # Repetir a limpeza em cada processo é melhor do que não limpar.
        logger.error("[Limpezas] Sem a trava %s: %s. Este processo limpa assim mesmo.", trava.arquivo, erro)
    try:
        await asyncio.gather(token_cleanup_task(), anexos_travados_cleanup_task())
    finally:
        if presa:
            trava.release()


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
