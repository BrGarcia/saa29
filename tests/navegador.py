"""
Navegador e servidor de verdade para os testes de tela. As fixtures ficam disponíveis em
toda a suíte por tests/conftest.py: um só Playwright por execução.
"""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
SENHA = "Senha-de-teste-1"
PREPARO = """
import asyncio
import app.bootstrap.main
from app.bootstrap.database import Base, dispose_engine, get_engine, get_session_factory
from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario, UsuarioOficina
from app.modules.auth.security import hash_senha
from app.modules.panes.models import SistemaAta
from scripts.seed import seed_oficinas

async def preparar():
    async with get_engine().begin() as con:
        await con.run_sync(Base.metadata.create_all)
    async with get_session_factory()() as s:
        await seed_oficinas.run(s)
        for nome, funcao in (
            ("leitor", "MANTENEDOR"), ("outro", "MANTENEDOR"), ("chefe", "ENCARREGADO"),
            ("admin", "ADMINISTRADOR"),
        ):
            s.add(Usuario(nome=nome, posto="3S", funcao=funcao, username=nome,
                          trigrama=nome[:3].upper(), senha_hash=hash_senha("%s"),
                          vinculos_oficina=[UsuarioOficina(oficina="ELT")]))
        s.add(SistemaAta(codigo="34", descricao="Navegação"))
        s.add_all(Aeronave(serial_number=m, matricula=m, modelo="A-29") for m in ("5900", "5901"))
        await s.commit()
    await dispose_engine()

asyncio.run(preparar())
""" % SENHA


@pytest.fixture(scope="session")
def subir_saa29(tmp_path_factory):
    """`subir_saa29(acervo, indice)` → endereço de um SAA29 de verdade, em outro processo,
    com banco próprio e um militar cadastrado. `preparo` troca o que entra no banco."""
    processos = []

    def subir(data, indice, preparo=PREPARO, **extra) -> str:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            porta = s.getsockname()[1]
        pasta = tmp_path_factory.mktemp("servidor")
        ambiente = {
            **os.environ,
            "APP_ENV": "development",
            "APP_SECRET_KEY": "suite-de-navegador-chave-fixa-sem-valor-de-producao",
            "DATABASE_URL": f"sqlite+aiosqlite:///{(pasta / 'banco.db').as_posix()}",
            "MANUAIS_ACERVO_DIR": str(data),
            "MANUAIS_INDICE_DIR": str(indice),
            "PYTHONUTF8": "1",
            **extra,
        }
        subprocess.run([sys.executable, "-c", preparo], cwd=RAIZ, env=ambiente, check=True)  # noqa: S603
        with open(pasta / "servidor.log", "w", encoding="utf-8") as saida:
            processos.append(
                subprocess.Popen(  # noqa: S603
                    [sys.executable, "-m", "uvicorn", "app.bootstrap.main:app", "--port", str(porta)],
                    cwd=RAIZ, env=ambiente, stdout=saida, stderr=subprocess.STDOUT,
                )
            )
        limite = time.time() + 30
        while True:
            try:
                socket.create_connection(("127.0.0.1", porta), 1).close()
                return f"http://127.0.0.1:{porta}"
            except OSError:
                assert time.time() < limite, (pasta / "servidor.log").read_text("utf-8")
                time.sleep(0.1)

    yield subir
    for p in processos:
        p.terminate()
        p.wait(10)


@pytest.fixture(scope="session")
def navegador():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        try:
            nav = p.chromium.launch(channel="chrome", headless=True)
        except Exception as erro:  # sem o Chrome
            pytest.skip(f"navegador indisponível: {str(erro).splitlines()[0]}")
        yield nav
        nav.close()


def entrar(pagina, endereco, usuario="leitor"):
    """Login pela tela."""
    pagina.goto(endereco + "/login")
    pagina.fill("#username", usuario)
    pagina.fill("#password", SENHA)
    pagina.click("button[type=submit]")
    pagina.wait_for_url("**/dashboard")


def _sessao(navegador, servidor, usuario):
    contexto = navegador.new_context()
    entrar(contexto.new_page(), servidor, usuario)
    estado = contexto.storage_state()
    contexto.close()
    return estado


@pytest.fixture(scope="session")
def abrir_sessao(navegador):
    """`abrir_sessao(endereco, usuario)`: o login, para um teste com servidor próprio."""
    return lambda endereco, usuario: _sessao(navegador, endereco, usuario)
