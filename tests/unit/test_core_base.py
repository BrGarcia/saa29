"""
tests/unit/test_core_base.py
Bases comuns do sistema: fuso, busca sem acento, erros, versão e configuração.
"""
import io
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from dotenv import dotenv_values
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import literal, select

from app.bootstrap.config import Settings, get_settings
from app.shared.core import tempo
from app.shared.core.db_utils import contem_texto


# --- LC-93: fuso ---------------------------------------------------------- #

def test_hoje_local_usa_o_dia_da_unidade(monkeypatch):
    """23h de 31/12 em Brasília já é 1º de janeiro em UTC."""
    monkeypatch.setattr(tempo, "agora_utc", lambda: datetime(2027, 1, 1, 2, 0, tzinfo=timezone.utc))
    assert tempo.hoje_local() == date(2026, 12, 31)
    assert tempo.inicio_do_mes_utc() == datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)


def test_para_local_le_data_sem_fuso_como_utc():
    local = tempo.para_local(datetime(2026, 12, 22, 15, 30))
    assert (local.hour, local.minute) == (12, 30)
    assert local == tempo.para_local(datetime(2026, 12, 22, 15, 30, tzinfo=timezone.utc))


def test_fuso_invalido_impede_a_partida():
    with pytest.raises(ValidationError, match="APP_TIMEZONE"):
        Settings(app_secret_key="x" * 40, app_timezone="Brasil/Lugar_Nenhum")  # noqa: S106


# --- LC-94: busca sem acento ---------------------------------------------- #

@pytest.mark.asyncio
@pytest.mark.parametrize(("texto", "termo", "esperado"), [
    ("Painel ELÉTRICO", "elétrico", True),
    ("Painel elétrico", "ELETRICO", True),
    ("Inspeção", "inspecao", True),
    ("Desgaste de 50%", "50%", True),
    ("Desgaste de 500 h", "50%", False),
    (None, "x", None),
])
async def test_busca_ignora_acento_e_maiusculas(db, texto, termo, esperado):
    resultado = (await db.execute(select(contem_texto(literal(texto), termo)))).scalar_one()
    assert resultado == esperado


@pytest.mark.asyncio
async def test_aplicacao_registra_a_busca_sem_acento(tmp_path):
    """A engine da aplicação é outra: confere que ela também publica a função."""
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.bootstrap.database import _register_sqlite_pragmas

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'b.db'}")
    _register_sqlite_pragmas(engine)
    async with engine.connect() as conexao:
        assert (await conexao.execute(select(contem_texto(literal("Ação"), "ACAO")))).scalar_one()
    await engine.dispose()


# --- LC-11: CSP também nas respostas de erro ------------------------------- #

def _app_com_erro():
    """App nova, para não alterar a global usada pelo resto da suíte."""
    from app.bootstrap.main import create_app

    app = create_app()

    @app.get("/erro-de-teste")
    async def erro():
        raise RuntimeError("falha proposital")

    return app


@pytest.mark.asyncio
@pytest.mark.parametrize(("metodo", "url", "esperado"), [
    ("POST", "/auth/login", 403),        # recusada pelo CSRF, antes da rota
    ("GET", "/erro-de-teste", 500),      # exceção não tratada
    ("GET", "/rota-que-nao-existe", 404),
    ("GET", "/login", 200),
])
async def test_toda_resposta_leva_a_csp(metodo, url, esperado):
    transporte = ASGITransport(app=_app_com_erro(), raise_app_exceptions=False)
    async with AsyncClient(transport=transporte, base_url="https://testserver") as cliente:
        resposta = await cliente.request(metodo, url)
    assert resposta.status_code == esperado
    assert "script-src 'self'" in resposta.headers["content-security-policy"]
    assert resposta.headers["x-frame-options"] == "DENY"


# --- LC-12: documentação automática desativada ----------------------------- #

@pytest.mark.asyncio
@pytest.mark.parametrize("url", ["/docs", "/redoc", "/openapi.json"])
async def test_documentacao_automatica_desativada(client, url):
    assert (await client.get(url)).status_code == 404


# --- LC-15: página sem sessão vai para o login ----------------------------- #

@pytest.mark.asyncio
@pytest.mark.parametrize(("url", "esperado"), [
    ("/panes/00000000-0000-0000-0000-000000000000/detalhes", 307),
    ("/inspecoes/00000000-0000-0000-0000-000000000000/detalhes", 307),
    ("/dashboard", 307),
    ("/panes/", 401),                    # API continua respondendo em JSON
    ("/inspecoes/", 401),
])
async def test_sem_sessao_pagina_redireciona_e_api_responde_401(client, url, esperado):
    resposta = await client.get(url, headers={"Accept": "text/html"})
    assert resposta.status_code == esperado
    if esperado == 307:
        assert resposta.headers["location"] == f"/login?voltar={url}"


# --- LC-16: .env.example igual aos padrões reais --------------------------- #

def test_env_example_segue_os_padroes_da_aplicacao():
    exemplo = dotenv_values(".env.example")
    campos = Settings.model_fields
    assert [k for k in exemplo if k.lower() not in campos] == []
    for chave in (
        "DATABASE_URL", "APP_TIMEZONE", "JWT_ALGORITHM", "JWT_EXPIRE_MINUTES",
        "UPLOAD_DIR", "MAX_UPLOAD_SIZE_MB", "STORAGE_BACKEND", "AUTH_LOGIN_RATE_LIMIT",
    ):
        assert exemplo[chave] == str(campos[chave.lower()].default), chave


# --- LC-21: versão --------------------------------------------------------- #

def test_versao_da_api_e_a_ultima_do_changelog():
    from app import __version__
    from app.bootstrap.main import app

    changelog = Path("docs/methodology/CHANGELOG.md").read_text(encoding="utf-8")
    assert app.version == __version__ == re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.M).group(1)


# --- LC-23: direção das dependências --------------------------------------- #

def test_shared_nao_depende_dos_modulos():
    culpados = [
        str(p) for p in Path("app/shared").rglob("*.py")
        if re.search(r"^\s*(from|import) app\.modules", p.read_text(encoding="utf-8"), re.M)
    ]
    assert culpados == []


# --- LC-24: tokens com PyJWT ----------------------------------------------- #

def _token(**mudancas) -> str:
    agora = datetime.now(timezone.utc)
    dados = {"sub": "fulano", "jti": "1", "type": "access", "exp": agora + timedelta(minutes=5), **mudancas}
    return jwt.encode(dados, get_settings().app_secret_key, algorithm="HS256")


def _sem_assinatura() -> str:
    return jwt.encode({"sub": "admin", "jti": "1", "type": "access"}, "", algorithm="none")


def _outra_chave() -> str:
    return jwt.encode({"sub": "admin", "jti": "1", "type": "access"}, "y" * 40, algorithm="HS256")


@pytest.mark.asyncio
@pytest.mark.parametrize("gerar", [
    lambda: _token(exp=datetime.now(timezone.utc) - timedelta(seconds=5)),
    _sem_assinatura,
    _outra_chave,
    lambda: _token()[:-4] + "AAAA",
    lambda: "isto.nao.e-um-token",
], ids=["vencido", "sem_assinatura", "outra_chave", "adulterado", "malformado"])
async def test_token_invalido_recebe_401_e_nao_500(client, gerar):
    resposta = await client.get("/auth/me", headers={"Authorization": f"Bearer {gerar()}"})
    assert resposta.status_code == 401


# --- LC-25: gravação antes da tarefa de fundo ------------------------------ #

@pytest.mark.asyncio
async def test_anexo_e_gravado_antes_de_processar_a_imagem(client, db, usuario_e_token, monkeypatch):
    from app.modules.aeronaves.models import Aeronave
    from app.modules.panes import service as panes_service
    from app.modules.panes.models import Pane

    sufixo = uuid.uuid4().hex[:6]
    aeronave = Aeronave(
        serial_number=f"BG-{sufixo}", matricula=f"B{sufixo}", modelo="A-29",
        data_inicio_operacao=date(2020, 1, 1),
    )
    db.add(aeronave)
    await db.flush()
    pane = Pane(
        aeronave_id=aeronave.id, descricao="Teste", criado_por_id=usuario_e_token["usuario"].id,
    )
    db.add(pane)
    await db.flush()

    ordem = []
    commit_real = db.commit

    async def commit():
        ordem.append("commit")
        await commit_real()

    async def processar(*_args):
        ordem.append("tarefa")

    monkeypatch.setattr(db, "commit", commit)
    monkeypatch.setattr(panes_service, "processar_imagem_background", processar)

    imagem = io.BytesIO()
    Image.new("RGB", (20, 20), "blue").save(imagem, "PNG")
    resposta = await client.post(
        f"/panes/{pane.id}/anexos", headers=usuario_e_token["headers"],
        files={"arquivo": ("foto.png", imagem.getvalue(), "image/png")},
    )
    assert resposta.status_code == 201, resposta.text
    assert ordem == ["commit", "tarefa"]


def test_nenhum_texto_corrompido_no_codigo():
    """Arquivo UTF-8 aberto e salvo em outra codificação deixa sequências como
    "Ã£" no lugar de "ã" (LC-71)."""
    raiz = Path(__file__).resolve().parents[2]
    corrompido = re.compile("[\u00c3\u00c2\u00e2][\u0080-\u00bf\u20ac\u201a-\u203a\u0152-\u0192\u02c6\u02dc\u2122]|\ufffd")
    arquivos = [
        a for pasta in ("app", "scripts") for a in (raiz / pasta).rglob("*")
        if a.suffix in {".py", ".js", ".html", ".css"} and "pdfjs" not in a.parts
    ]
    assert len(arquivos) > 100
    assert [str(a) for a in arquivos if corrompido.search(a.read_text(encoding="utf-8"))] == []
