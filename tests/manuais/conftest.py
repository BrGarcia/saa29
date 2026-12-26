"""Fixtures do módulo de manuais. Só PDFs sintéticos, gerados na hora."""

import re
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import fabrica_pdf  # noqa: E402

from tests.navegador import _sessao, entrar  # noqa: E402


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
    from app.modules.oficinas.models import Oficina
    from scripts.seed.seed_oficinas import OFICINAS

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
        sessao.add_all(Oficina(**dados) for dados in OFICINAS)
        sessao.flush()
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

@pytest.fixture(scope="session")
def servidor(subir_saa29, acervo, indice_pronto):
    return subir_saa29(acervo, indice_pronto)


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
