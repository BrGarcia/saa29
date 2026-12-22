"""Sessão: sair, renovar e voltar à página (LC-27, LC-28 e LC-29)."""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.bootstrap.config import get_settings
from app.modules.auth.models import TokenBlacklist, TokenRefresh, Usuario
from app.modules.auth.security import decodificar_token, hash_senha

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
        "usuario": usuario,
        "acesso": resposta.cookies["saa29_token"],
        "renovacao": resposta.cookies["saa29_refresh_token"],
    }


def _cookie(**valores) -> dict[str, str]:
    return {"Cookie": "; ".join(f"{k}={v}" for k, v in valores.items())}


async def _ativos(db, usuario) -> int:
    await db.flush()  # a sessão de teste não grava sozinha entre pedidos
    linhas = await db.execute(
        select(TokenRefresh).where(TokenRefresh.usuario_id == usuario.id, TokenRefresh.revogado_em.is_(None))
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
    assert await _ativos(db, sessao["usuario"]) == 0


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
    client.cookies.clear()
    segunda = await client.post("/auth/refresh", headers=cabecalho)
    assert segunda.status_code == 409
    assert "saa29_token" not in segunda.cookies
    assert await _ativos(db, sessao["usuario"]) == 1


@pytest.mark.asyncio
async def test_login_recebe_a_pagina_pedida(client):
    resposta = await client.get("/publicacoes/viewer/abc?pagina=3&q=a b", headers={"Accept": "text/html"})
    assert resposta.headers["location"] == "/login?voltar=/publicacoes/viewer/abc%3Fpagina%3D3%26q%3Da%2520b"
