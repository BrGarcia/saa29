"""
app/bootstrap/events.py
Gerenciamento de eventos de ciclo de vida (Lifespan) da aplicação.
"""

import os
import logging
import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI

from app.bootstrap.config import get_settings
from app.bootstrap import tasks

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Gerenciador de ciclo de vida da aplicação.
    - startup: inicializar conexões, registrar listener de backup, criar uploads/
    - shutdown: backup final (se houver dados não salvos) + fechar conexões
    """
    # 1. Configurar loop para as tarefas de background
    tasks.set_main_loop(asyncio.get_running_loop())
    
    current_settings = get_settings()

    # 2. Startup: Criar diretórios de infraestrutura
    os.makedirs(current_settings.upload_dir, exist_ok=True)
    
    # 3. Configurar Event-Driven Backup (R2)
    com_r2 = current_settings.storage_backend.lower() == "r2" and bool(current_settings.r2_bucket_name)
    if com_r2:
        from app.bootstrap.database import get_engine
        tasks.observar_gravacoes(get_engine().sync_engine)
        logger.info("[R2 Backup] Backup a cada gravação ativo.")

    # 4. Iniciar Tarefas em Segundo Plano
    limpezas = asyncio.create_task(tasks.limpezas_periodicas(current_settings.database_url))
    await asyncio.to_thread(tasks.recuperar_atualizacao_dos_manuais)

    yield

    # 5. Shutdown: Cancelar tasks de background e aguardar o cancelamento
    # efetivo antes de seguir — `.cancel()` sozinho só sinaliza; sem o
    # `await`, dispose_engine() (passo 8) podia rodar enquanto uma task
    # ainda estava no meio de uma query, gerando erros ruidosos no shutdown
    # e, no pior caso, uma transação interrompida. As tasks já tratam
    # `CancelledError` internamente, então aguardá-las aqui é seguro.
    limpezas.cancel()
    await asyncio.gather(limpezas, return_exceptions=True)

    # 6. Shutdown: Backup final se houver dados não persistidos no R2
    if com_r2:
        await tasks.encerrar_backup()

    # 7. Shutdown: Fechar engine de banco de dados
    from app.bootstrap.database import dispose_engine
    await dispose_engine()
