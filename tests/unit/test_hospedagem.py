"""Servidor: backup por gravação, limpezas em um processo só, endereço atrás do proxy e partida."""

import asyncio
import re
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.bootstrap import tasks

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _estado_limpo(monkeypatch):
    monkeypatch.setattr(tasks, "_db_dirty", False)
    monkeypatch.setattr(tasks, "_backup_task", None)
    monkeypatch.setattr(tasks, "_main_loop", None)
    monkeypatch.setattr(tasks, "_BACKUP_DEBOUNCE_SECONDS", 0.02)
    monkeypatch.setattr(tasks, "_BACKUP_RETRY_SECONDS", 0.02)


# ---- LC-05: backup ----

async def test_so_gravacao_confirmada_pede_backup(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'a.db').as_posix()}")
    tasks.observar_gravacoes(engine.sync_engine)

    async def pediu(*comandos: str, confirmar: bool = True) -> bool:
        tasks._db_dirty = False
        async with engine.connect() as conexao:
            for comando in comandos:
                await conexao.execute(text(comando))
            await (conexao.commit() if confirmar else conexao.rollback())
        return tasks._db_dirty

    assert await pediu("CREATE TABLE t (v TEXT)")
    assert await pediu("INSERT INTO t VALUES ('a')")
    assert not await pediu("SELECT * FROM t"), "Leitura não pede backup."
    assert not await pediu("UPDATE t SET v = 'b' WHERE v = 'z'"), "Nenhuma linha mudou."
    assert not await pediu("INSERT INTO t VALUES ('c')", confirmar=False)
    assert not await pediu("SELECT * FROM t"), "A escrita desfeita não sobra para a próxima transação."
    assert await pediu("DELETE FROM t")
    await engine.dispose()


async def test_uso_continuo_nao_adia_o_backup(monkeypatch):
    enviados = []

    async def enviar():
        enviados.append(1)
        return True

    monkeypatch.setattr(tasks, "run_r2_backup", enviar)
    monkeypatch.setattr(tasks, "_BACKUP_DEBOUNCE_SECONDS", 0.05)
    tasks.set_main_loop(asyncio.get_running_loop())
    for _ in range(20):
        tasks.mark_db_dirty()
        await asyncio.sleep(0.01)
    assert enviados, "Uma gravação a cada instante adiava o envio para sempre."
    await tasks._backup_task
    assert not tasks._db_dirty


async def test_falha_e_tentada_de_novo_e_gravacao_durante_o_envio_conta(monkeypatch):
    respostas = [False, True, True]

    async def enviar():
        if len(respostas) == 2:
            tasks.mark_db_dirty()  # alguém grava enquanto a cópia sobe
        return respostas.pop(0)

    monkeypatch.setattr(tasks, "run_r2_backup", enviar)
    tasks.set_main_loop(asyncio.get_running_loop())
    tasks.mark_db_dirty()
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await tasks._backup_task
    assert respostas == [] and not tasks._db_dirty


async def test_desligar_envia_o_que_falta(monkeypatch):
    enviados = []

    async def enviar():
        enviados.append(1)
        return True

    monkeypatch.setattr(tasks, "run_r2_backup", enviar)
    monkeypatch.setattr(tasks, "_BACKUP_DEBOUNCE_SECONDS", 60)
    tasks.set_main_loop(asyncio.get_running_loop())
    tasks.mark_db_dirty()
    await asyncio.sleep(0.01)
    await tasks.encerrar_backup()
    assert enviados == [1] and tasks._backup_task.done()


async def test_backup_em_outro_processo_diz_se_deu_certo(monkeypatch):
    """Sem as credenciais, o programa de verdade sai com erro e nada é dado como feito."""
    for nome in ("R2_ENDPOINT", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"):
        monkeypatch.setenv(nome, "")
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///./nao_existe.db")
    assert await tasks.run_r2_backup() is False


# ---- LC-19: limpezas ----

async def test_so_um_processo_faz_as_limpezas(monkeypatch, tmp_path):
    fazendo = []
    url = f"sqlite+aiosqlite:///{(tmp_path / 'saa29.db').as_posix()}"

    def limpeza(quem):
        async def _limpar():
            fazendo.append(quem)
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                pass
        return _limpar

    monkeypatch.setattr(tasks, "_ESPERA_DA_VEZ_SECONDS", 0.02)
    monkeypatch.setattr(tasks, "anexos_travados_cleanup_task", limpeza("anexos"))
    monkeypatch.setattr(tasks, "token_cleanup_task", limpeza("a"))
    a = asyncio.create_task(tasks.limpezas_periodicas(url))
    await asyncio.sleep(0.05)
    monkeypatch.setattr(tasks, "token_cleanup_task", limpeza("b"))
    b = asyncio.create_task(tasks.limpezas_periodicas(url))
    await asyncio.sleep(0.08)
    assert [q for q in fazendo if q != "anexos"] == ["a"]

    # O primeiro é reciclado: o outro assume.
    a.cancel()
    await asyncio.gather(a, return_exceptions=True)
    await asyncio.sleep(0.08)
    assert [q for q in fazendo if q != "anexos"] == ["a", "b"]

    # Outro banco tem a própria trava, e sem poder criá-la a limpeza roda assim mesmo.
    monkeypatch.setattr(tasks, "token_cleanup_task", limpeza("outro"))
    outro = asyncio.create_task(tasks.limpezas_periodicas(url.replace("saa29.db", "outro.db")))
    (tmp_path / "arquivo").touch()
    sem_trava = asyncio.create_task(tasks.limpezas_periodicas(url.replace("saa29.db", "arquivo/saa29.db")))
    await asyncio.sleep(0.08)
    assert fazendo.count("outro") == 2
    for tarefa in (b, outro, sem_trava):
        tarefa.cancel()
    await asyncio.gather(b, outro, sem_trava, return_exceptions=True)


# ---- LC-18: endereço real ----

@pytest.mark.parametrize(("vem_de", "encaminhado", "visto"), [
    ("172.18.0.1", "203.0.113.7", "203.0.113.7"),
    # O que o próprio visitante inventou fica à esquerda e não vale.
    ("172.18.0.1", "1.2.3.4, 203.0.113.7", "203.0.113.7"),
    ("203.0.113.9", "1.2.3.4", "203.0.113.9"),
])
async def test_endereco_de_quem_pediu(monkeypatch, vem_de, encaminhado, visto):
    from fastapi import Request

    from app.bootstrap.config import get_settings
    from app.bootstrap.main import create_app

    monkeypatch.setattr(get_settings(), "trusted_proxies", "127.0.0.1,172.16.0.0/12")
    app = create_app()

    @app.get("/teste-endereco")
    async def _endereco(request: Request):
        return {"visto": request.client.host}

    async with AsyncClient(transport=ASGITransport(app, client=(vem_de, 1234)), base_url="http://test") as c:
        r = await c.get("/teste-endereco", headers={"X-Forwarded-For": encaminhado})
    assert r.json() == {"visto": visto}


# ---- LC-17: partida ----

def test_partida_do_servidor():
    script = (RAIZ / "scripts" / "start.sh").read_text(encoding="utf-8")
    assert 'export APP_ENV="${APP_ENV:-production}"' in script
    assert "pip install" not in script
    assert re.findall(r"r2_manager\.py (restore.*)", script) == ["restore --se-ausente"]
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    assert '"${APP_BIND:-127.0.0.1}:8000:8000"' in compose and "TRUSTED_PROXIES=" in compose
