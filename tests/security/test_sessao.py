"""Sessão, bloqueio e senha (LC-27 a LC-31)."""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import pytest_asyncio
from pydantic import ValidationError
from sqlalchemy import select

from app.bootstrap.config import get_settings
from app.modules.auth import service
from app.modules.auth.models import TokenBlacklist, TokenRefresh, Usuario
from app.modules.auth.schemas import UsuarioUpdate
from app.modules.auth.security import decodificar_token, hash_senha
from app.shared.core.limiter import limiter

SENHA = "senha-de-teste"


@pytest_asyncio.fixture
async def sessao(client, db):
    """Usuário que entrou pela rota de login; os cookies vêm no retorno."""
    usuario = Usuario(
        nome="Teste Sessão", posto="Sgt", funcao="MANTENEDOR",
        username=f"sessao_{uuid.uuid4().hex[:8]}", senha_hash=hash_senha(SENHA),
    )
    db.add(usuario)
    await db.flush()
    resposta = await client.post("/auth/login", data={"username": usuario.username, "password": SENHA})
    assert resposta.status_code == 200, resposta.text
    client.cookies.clear()
    return {
        "usuario": usuario, "id": usuario.id,
        "acesso": resposta.cookies["saa29_token"],
        "renovacao": resposta.cookies["saa29_refresh_token"],
    }


def _cookie(**valores) -> dict[str, str]:
    return {"Cookie": "; ".join(f"{k}={v}" for k, v in valores.items())}


async def _ativos(db, usuario_id) -> int:
    linhas = await db.execute(
        select(TokenRefresh).where(TokenRefresh.usuario_id == usuario_id, TokenRefresh.revogado_em.is_(None))
    )
    return len(linhas.scalars().all())


def _vencido(token: str) -> str:
    dados = jwt.decode(token, options={"verify_signature": False})
    dados["exp"] = datetime.now(timezone.utc) - timedelta(minutes=1)
    return jwt.encode(dados, get_settings().app_secret_key, algorithm="HS256")


@pytest.mark.asyncio
@pytest.mark.parametrize("acesso", ["ausente", "vencido"])
async def test_sair_com_acesso_vencido_revoga_a_renovacao(client, db, sessao, acesso):
    cookies = {"saa29_refresh_token": sessao["renovacao"]}
    if acesso == "vencido":
        cookies["saa29_token"] = _vencido(sessao["acesso"])
    resposta = await client.post("/auth/logout", headers=_cookie(**cookies))
    assert resposta.status_code == 204
    apagados = " ".join(resposta.headers.get_list("set-cookie"))
    assert 'saa29_token=""' in apagados and 'saa29_refresh_token=""' in apagados
    assert await _ativos(db, sessao["id"]) == 0


@pytest.mark.asyncio
async def test_sair_duas_vezes_e_sem_cookie_nao_da_erro(client, db, sessao):
    cabecalho = _cookie(saa29_token=sessao["acesso"], saa29_refresh_token=sessao["renovacao"])
    for _ in range(2):
        assert (await client.post("/auth/logout", headers=cabecalho)).status_code == 204
    assert await db.get(TokenBlacklist, decodificar_token(sessao["acesso"])["jti"]) is not None
    assert (await client.get("/auth/me", headers=cabecalho)).status_code == 401
    assert (await client.post("/auth/logout")).status_code == 204


@pytest.mark.asyncio
async def test_segunda_aba_nao_derruba_a_sessao(client, db, sessao):
    cabecalho = _cookie(saa29_refresh_token=sessao["renovacao"])
    primeira = await client.post("/auth/refresh", headers=cabecalho)
    assert primeira.status_code == 200
    await db.commit()  # a aplicação grava ao fim de cada pedido; a sessão de teste, não
    client.cookies.clear()
    segunda = await client.post("/auth/refresh", headers=cabecalho)
    assert segunda.status_code == 409
    assert "saa29_token" not in segunda.cookies
    assert await _ativos(db, sessao["id"]) == 1


@pytest.mark.asyncio
async def test_login_recebe_a_pagina_pedida(client):
    resposta = await client.get("/publicacoes/viewer/abc?pagina=3&q=a b", headers={"Accept": "text/html"})
    assert resposta.headers["location"] == "/login?voltar=/publicacoes/viewer/abc%3Fpagina%3D3%26q%3Da%2520b"


# --- LC-30: bloqueio por tentativas ---------------------------------------- #

async def _entrar(client, username, senha):
    return await client.post("/auth/login", data={"username": username, "password": senha})


@pytest.mark.asyncio
async def test_bloqueio_nao_revela_a_conta_e_recomeca_do_zero(client, db, sessao, monkeypatch):
    monkeypatch.setattr(limiter, "enabled", False)
    usuario = sessao["usuario"]
    for _ in range(5):
        errada = await _entrar(client, usuario.username, "errada")
    assert usuario.locked_until is not None

    bloqueada = await _entrar(client, usuario.username, SENHA)
    inexistente = await _entrar(client, "ninguem", "errada")
    for resposta in (bloqueada, inexistente):
        assert (resposta.status_code, resposta.json()) == (401, errada.json())

    # Cumprido o bloqueio, um erro sozinho não bloqueia de novo.
    usuario.locked_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    await _entrar(client, usuario.username, "errada")
    assert (usuario.failed_login_attempts, usuario.locked_until) == (1, None)
    assert (await _entrar(client, usuario.username, SENHA)).status_code == 200


# --- LC-31: troca de senha e trigrama -------------------------------------- #

@pytest.mark.asyncio
async def test_trocar_a_senha_invalida_o_acesso_na_hora(client, db, sessao):
    usuario = sessao["usuario"]
    usuario.failed_login_attempts, usuario.locked_until = 5, datetime.now(timezone.utc) + timedelta(minutes=9)
    cabecalho = {"Authorization": f"Bearer {sessao['acesso']}"}
    assert (await client.get("/auth/me", headers=cabecalho)).status_code == 200
    await service.admin_resetar_senha(db, usuario.id, "senha-nova-123")
    await db.commit()
    assert (await client.get("/auth/me", headers=cabecalho)).status_code == 401
    await db.refresh(usuario)
    assert (usuario.failed_login_attempts, usuario.locked_until) == (0, None)
    assert (await _entrar(client, usuario.username, "senha-nova-123")).status_code == 200


@pytest.mark.parametrize(("valor", "gravado"), [("jfs", "JFS"), (None, None), ("AB", ""), ("A1B", ""), ("", "")])
def test_trigrama_tem_tres_letras(valor, gravado):
    if gravado == "":
        with pytest.raises(ValidationError):
            UsuarioUpdate(trigrama=valor)
    else:
        assert UsuarioUpdate(trigrama=valor).trigrama == gravado


# --- LC-100: script de emergência ------------------------------------------ #

@pytest.mark.asyncio
async def test_reset_admin_altera_so_a_conta_indicada(db, sessao):
    from scripts.maintenance.reset_admin import redefinir

    usuario = sessao["usuario"]
    outro = Usuario(
        nome="Outro Admin", posto="Cap", funcao="ADMINISTRADOR",
        username=f"outro_{uuid.uuid4().hex[:8]}", senha_hash=hash_senha(SENHA),
    )
    db.add(outro)
    await db.flush()
    hash_do_outro = outro.senha_hash

    for login, senha in ((usuario.username, "senha-nova-123"), ("ninguem", "senha-nova-123"), (outro.username, "123")):
        with pytest.raises(ValueError):
            await redefinir(db, login, senha)  # mantenedor, inexistente e senha curta

    usuario.funcao, usuario.locked_until = "ADMINISTRADOR", datetime.now(timezone.utc) + timedelta(minutes=9)
    await db.flush()
    await redefinir(db, usuario.username.upper(), "senha-nova-123")
    assert usuario.locked_until is None
    assert await _ativos(db, usuario.id) == 0
    assert outro.senha_hash == hash_do_outro
