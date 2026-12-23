"""Fixtures do módulo de manuais. Só PDFs sintéticos, gerados na hora."""

import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import fabrica_pdf  # noqa: E402


@pytest.fixture(scope="session")
def acervo(tmp_path_factory) -> Path:
    """Acervo sintético, somente leitura para os testes."""
    return fabrica_pdf.criar_acervo(tmp_path_factory.mktemp("data"))


@pytest.fixture(scope="session")
def midia(tmp_path_factory) -> Path:
    """Mídia sintética com as três gerações de manuais."""
    return fabrica_pdf.criar_midia_legada(tmp_path_factory.mktemp("midia"))


@pytest.fixture(scope="session")
def indice_pronto(acervo, tmp_path_factory) -> Path:
    """Índice completo do acervo sintético, somente leitura para os testes."""
    from app.modules.manuais import varredura

    pasta = tmp_path_factory.mktemp("indice")
    varredura.varrer(acervo, pasta)
    return pasta


@pytest.fixture()
def abrir_telas():
    """`abrir_telas(acervo, indice)` → cliente das telas, já com login."""
    from fastapi.testclient import TestClient

    from app.bootstrap.dependencies import get_current_user
    from app.bootstrap.main import app
    from app.modules.manuais.router import obter_acervo
    from app.modules.manuais.service import Acervo
    from app.shared.middleware.csrf import TESTING_CSRF_BYPASS_SECRET

    def abrir(data, indice, impressao=None):
        ac = Acervo.abrir(data, indice, impressao)
        app.dependency_overrides[obter_acervo] = lambda: ac
        app.dependency_overrides[get_current_user] = lambda: None
        return TestClient(
            app, follow_redirects=False, headers={"X-Skip-CSRF": TESTING_CSRF_BYPASS_SECRET}
        )

    yield abrir
    app.dependency_overrides.pop(obter_acervo, None)
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture()
def cliente(abrir_telas, acervo, indice_pronto):
    return abrir_telas(acervo, indice_pronto)


# ----------------------------------------------------------------------------- navegador
# Precisam do Playwright (fora do requirements-dev) e do Chrome; sem eles, são pulados:
#   pip install playwright && python -m pytest tests/manuais/navegador

RAIZ = Path(__file__).resolve().parents[2]
SENHA = "Senha-de-teste-1"
PREPARO = """
import asyncio
import app.bootstrap.main
from app.bootstrap.database import Base, dispose_engine, get_engine, get_session_factory
from app.modules.auth.models import Usuario
from app.modules.auth.security import hash_senha

async def preparar():
    async with get_engine().begin() as con:
        await con.run_sync(Base.metadata.create_all)
    async with get_session_factory()() as s:
        s.add(Usuario(nome="Leitor", posto="3S", funcao="MANTENEDOR", username="leitor",
                      trigrama="LEI", senha_hash=hash_senha("%s")))
        await s.commit()
    await dispose_engine()

asyncio.run(preparar())
""" % SENHA


@pytest.fixture(scope="session")
def subir_saa29(tmp_path_factory):
    """`subir_saa29(acervo, indice)` → endereço de um SAA29 de verdade, em outro processo,
    com banco próprio e um militar cadastrado."""
    processos = []

    def subir(data, indice) -> str:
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
        }
        subprocess.run([sys.executable, "-c", PREPARO], cwd=RAIZ, env=ambiente, check=True)  # noqa: S603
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
def servidor(subir_saa29, acervo, indice_pronto):
    return subir_saa29(acervo, indice_pronto)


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


def entrar(pagina, endereco):
    """Login pela tela."""
    pagina.goto(endereco + "/login")
    pagina.fill("#username", "leitor")
    pagina.fill("#password", SENHA)
    pagina.click("button[type=submit]")
    pagina.wait_for_url("**/dashboard")


@pytest.fixture(scope="session")
def sessao(navegador, servidor):
    """Cookies e dados locais de um login: a tela de login limita as tentativas por minuto."""
    contexto = navegador.new_context()
    entrar(contexto.new_page(), servidor)
    estado = contexto.storage_state()
    contexto.close()
    return estado


@pytest.fixture()
def pagina(navegador, sessao):
    """Uma aba já com login. Falha se a CSP ou a regra de moldura barrar alguma coisa."""
    contexto = navegador.new_context(locale="pt-BR", storage_state=sessao)
    pag = contexto.new_page()
    pag.set_default_timeout(10000)
    barrados = []
    contexto.on(
        "console",
        lambda m: barrados.append(m.text)
        if re.search("Content Security Policy|X-Frame-Options", m.text)
        else None,
    )
    yield pag
    contexto.close()
    assert barrados == []


@pytest.fixture()
def acesso_vence(pagina, servidor):
    """`acesso_vence()` deixa a aba como depois de 15 minutos: sem o cookie de acesso, só com o
    de renovação. O login é próprio porque cada token de renovação vale uma vez."""
    pagina.context.clear_cookies()
    entrar(pagina, servidor)
    return lambda: pagina.context.clear_cookies(name="saa29_token")
