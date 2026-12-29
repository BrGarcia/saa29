"""
Telas das duas oficinas no Chrome (ADR-007). Precisam do Playwright e do Chrome; sem eles,
são pulados: pip install playwright && python -m pytest tests/navegador_oficinas
"""

import pytest

from tests.navegador import SENHA, _sessao

PREPARO = """
import asyncio
import app.bootstrap.main
from app.bootstrap.database import dispose_engine, get_session_factory
from scripts.db.init_db import init_db
from scripts.oficinas.registros_teste import preparar

async def main():
    await init_db()
    async with get_session_factory()() as s:
        await preparar(s, "%s")
        await s.commit()
    await dispose_engine()

asyncio.run(main())
""" % SENHA


@pytest.fixture(scope="session")
def servidor(subir_saa29, tmp_path_factory):
    """SAA29 com as duas oficinas ativas e os registros fictícios de scripts/oficinas."""
    vazia = tmp_path_factory.mktemp("sem-manuais")
    return subir_saa29(vazia, vazia, PREPARO, AUTH_LOGIN_RATE_LIMIT="200/minute", MAX_UPLOAD_SIZE_MB="5")


@pytest.fixture(scope="session")
def _sessoes():
    return {}


@pytest.fixture()
def abrir(navegador, servidor, _sessoes):
    """`abrir("t.enc", "/panes")` → página já com login. Falha se a tela acusar erro ou a CSP barrar algo."""
    contextos, erros = [], []

    def _abrir(usuario: str, caminho: str = "/dashboard", **opcoes):
        if usuario not in _sessoes:
            _sessoes[usuario] = _sessao(navegador, servidor, usuario)
        contexto = navegador.new_context(locale="pt-BR", storage_state=_sessoes[usuario], **opcoes)
        contextos.append(contexto)
        pagina = contexto.new_page()
        pagina.set_default_timeout(10000)
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        pagina.on("console", lambda m: erros.append(m.text) if "Content Security Policy" in m.text else None)
        pagina.goto(servidor + caminho)
        return pagina

    yield _abrir
    for contexto in contextos:
        contexto.close()
    assert erros == []
