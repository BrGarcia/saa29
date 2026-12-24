"""Fixtures do módulo de manuais. Só PDFs sintéticos, gerados na hora."""

import os
import re
import shutil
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


@pytest.fixture(scope="session")
def _banco_pronto(tmp_path_factory):
    """Banco com as tabelas e militares de cada perfil, copiado para cada teste."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    import app.bootstrap.main  # noqa: F401 (registra todos os modelos)
    from app.bootstrap.database import Base
    from app.modules.auth.models import Usuario

    arquivo = tmp_path_factory.mktemp("banco") / "modelo.db"
    engine = create_engine(f"sqlite:///{arquivo.as_posix()}")
    Base.metadata.create_all(engine)
    militares = {
        tri: Usuario(
            nome=tri, posto="3S", funcao=funcao, username=tri.lower(), trigrama=tri,
            senha_hash="x",
        )
        for tri, funcao in (
            ("ANA", "MANTENEDOR"), ("BIA", "MANTENEDOR"),
            ("ENC", "ENCARREGADO"), ("INS", "INSPETOR"), ("ADM", "ADMINISTRADOR"),
        )
    }
    with Session(engine, expire_on_commit=False) as sessao:
        sessao.add_all(militares.values())
        sessao.commit()
    engine.dispose()
    return arquivo, militares


@pytest.fixture()
def abrir_telas(_banco_pronto, tmp_path_factory):
    """`abrir_telas(acervo, indice)` → cliente das telas, já com login de ANA.

    `cliente.entrar("BIA")` troca o militar da sessão.
    """
    from fastapi.testclient import TestClient
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.pool import NullPool

    from app.bootstrap.database import _register_sqlite_pragmas
    from app.bootstrap.dependencies import get_current_user, get_db
    from app.bootstrap.main import app
    from app.modules.manuais.comum import obter_acervo
    from app.modules.manuais.service import Acervo
    from app.shared.middleware.csrf import TESTING_CSRF_BYPASS_SECRET

    modelo, militares = _banco_pronto
    banco = tmp_path_factory.mktemp("telas") / "banco.db"
    shutil.copyfile(modelo, banco)
    # cada pedido abre e fecha a sua conexão: o cliente de teste usa outro laço de eventos
    engine = create_async_engine(f"sqlite+aiosqlite:///{banco.as_posix()}", poolclass=NullPool)
    _register_sqlite_pragmas(engine)
    atual = {"usuario": militares["ANA"]}

    async def sessao():
        async with AsyncSession(engine, expire_on_commit=False, autoflush=False) as s:
            yield s
            await s.commit()

    def abrir(data, indice, impressao=None):
        ac = Acervo.abrir(data, indice, impressao)
        app.dependency_overrides[obter_acervo] = lambda: ac
        app.dependency_overrides[get_current_user] = lambda: atual["usuario"]
        app.dependency_overrides[get_db] = sessao
        cliente = TestClient(
            app, follow_redirects=False, headers={"X-Skip-CSRF": TESTING_CSRF_BYPASS_SECRET}
        )
        cliente.militares = militares
        cliente.banco = banco
        cliente.entrar = lambda tri: atual.update(usuario=militares[tri])
        return cliente

    yield abrir
    for dependencia in (obter_acervo, get_current_user, get_db):
        app.dependency_overrides.pop(dependencia, None)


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
from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.auth.security import hash_senha
from app.modules.panes.models import SistemaAta

async def preparar():
    async with get_engine().begin() as con:
        await con.run_sync(Base.metadata.create_all)
    async with get_session_factory()() as s:
        for nome, funcao in (
            ("leitor", "MANTENEDOR"), ("outro", "MANTENEDOR"), ("chefe", "ENCARREGADO"),
            ("admin", "ADMINISTRADOR"),
        ):
            s.add(Usuario(nome=nome, posto="3S", funcao=funcao, username=nome,
                          trigrama=nome[:3].upper(), senha_hash=hash_senha("%s")))
        s.add(SistemaAta(codigo="34", descricao="Navegação"))
        s.add_all(Aeronave(serial_number=m, matricula=m, modelo="A-29") for m in ("5900", "5901"))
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


@pytest.fixture(scope="session")
def sessao(navegador, servidor):
    """Cookies e dados locais de um login: a tela de login limita as tentativas por minuto."""
    return _sessao(navegador, servidor, "leitor")


@pytest.fixture(scope="session")
def sessao_do_outro(navegador, servidor):
    return _sessao(navegador, servidor, "outro")


def _esvaziar(contexto, servidor):
    """O servidor é o mesmo para todos os testes: apaga o que o anterior deixou."""
    api = contexto.request
    csrf = lambda: {  # noqa: E731
        "X-CSRF-Token": re.search(
            r'name="csrf-token" content="([^"]+)"', api.get(servidor + "/manuais/favoritos").text()
        ).group(1)
    }
    assert api.delete(servidor + "/manuais/api/leituras", headers=csrf()).ok
    favoritos = api.get(servidor + "/manuais/api/favoritos/exportar").json()["favoritos"]
    for x in favoritos:
        qual = {"tipo": x["tipo"], "caminho": x["id"]}
        assert api.delete(
            servidor + "/manuais/api/favoritos", params=qual, headers=csrf()
        ).ok
    for doc in api.get(servidor + "/manuais/api/anotacoes/exportar").json()["anotacoes"]:
        assert api.delete(
            servidor + "/manuais/api/anotacoes", params={"doc": doc}, headers=csrf()
        ).ok


@pytest.fixture()
def trocar_de_militar(pagina, sessao_do_outro):
    """`trocar_de_militar()`: no mesmo navegador, sai um e entra outro."""

    def trocar():
        pagina.context.clear_cookies()
        pagina.context.add_cookies(sessao_do_outro["cookies"])

    return trocar


@pytest.fixture()
def pagina(navegador, servidor, sessao):
    """Uma aba já com login e sem nada guardado. Falha se a CSP barrar alguma coisa."""
    contexto = navegador.new_context(locale="pt-BR", storage_state=sessao)
    _esvaziar(contexto, servidor)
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
