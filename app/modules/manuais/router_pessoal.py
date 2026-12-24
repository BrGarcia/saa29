"""Favoritos, recentes, histórico e anotações: telas e API, sempre do militar da sessão."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Header, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field, StringConstraints

from app.bootstrap.dependencies import CurrentUser, DBSession
from app.modules.auth import roles
from app.modules.auth.models import Usuario
from app.shared.core import exceptions as domain_exc

from . import indice, pessoal
from .comum import AcervoAtual, tela

router = APIRouter()

MAX_ARQUIVO = 20 * 1024 * 1024

Uid = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
Caminho = Annotated[str, StringConstraints(min_length=1, max_length=500)]


# ----------------------------------------------------------------------------- dependências


@dataclass
class DadosPessoais:
    """O que as telas de manuais mostram do militar: estrelas acesas e contagem das abas."""

    usuario_id: str
    favoritos: set[tuple[str, str]]
    recentes: int
    atualiza: bool  # vê o atalho para atualizar os manuais


async def _dados_pessoais(db: DBSession, usuario: CurrentUser) -> DadosPessoais:
    return DadosPessoais(
        str(usuario.id),
        await pessoal.chaves_dos_favoritos(db, usuario.id),
        await pessoal.contar_recentes(db, usuario.id),
        usuario.funcao in (roles.ADMINISTRADOR, roles.INSPETOR, roles.ENCARREGADO),
    )


async def _posicao_guardada(caminho: str, db: DBSession, usuario: CurrentUser) -> str:
    return await pessoal.posicao_guardada(db, usuario.id, caminho)


Pessoais = Annotated[DadosPessoais, Depends(_dados_pessoais)]
PosicaoGuardada = Annotated[str, Depends(_posicao_guardada)]


def _militar_da_pagina(
    usuario: CurrentUser, x_manuais_usuario: Annotated[str | None, Header()] = None
) -> Usuario:
    """Recusa a página aberta por um militar depois que outro entrou no mesmo navegador.

    Os cookies são os mesmos para todas as abas: sem isto, a anotação de um seria gravada no
    nome do outro.
    """
    if x_manuais_usuario is not None and x_manuais_usuario != str(usuario.id):
        raise domain_exc.ConflitoNegocioError(
            "Outro militar entrou neste navegador. Recarregue a página para continuar."
        )
    return usuario


Militar = Annotated[Usuario, Depends(_militar_da_pagina)]


# ----------------------------------------------------------------------------- telas


def contagem_das_colecoes(ac: AcervoAtual) -> dict[str, int]:
    with ac.conexao() as con:
        return indice.contagem_por_colecao(con)


Contagem = Annotated[dict[str, int], Depends(contagem_das_colecoes)]


@router.get("/favoritos", response_class=HTMLResponse)
async def favoritos(
    request: Request, ac: AcervoAtual, db: DBSession, usuario: CurrentUser,
    eu: Pessoais, contagem: Contagem,
):
    lista = await pessoal.listar_favoritos(db, ac, usuario.id)
    return tela(request, "favoritos", eu=eu, contagem=contagem, atual="favoritos", f=lista)


@router.get("/recentes", response_class=HTMLResponse)
async def recentes(
    request: Request, ac: AcervoAtual, db: DBSession, usuario: CurrentUser,
    eu: Pessoais, contagem: Contagem,
):
    lista = await pessoal.listar_recentes(db, ac, usuario.id)
    return tela(
        request, "recentes", eu=eu, contagem=contagem, atual="recentes",
        lista=lista, MAX_RECENTES=pessoal.MAX_RECENTES,
    )


@router.get("/historico", response_class=HTMLResponse)
async def historico(
    request: Request, ac: AcervoAtual, db: DBSession, usuario: CurrentUser, eu: Pessoais
):
    grupos = await pessoal.listar_historico(db, ac, usuario.id)
    return tela(request, "historico", eu=eu, grupos=grupos, MAX_LEITURAS=pessoal.MAX_LEITURAS)


@router.get("/anotacoes", response_class=HTMLResponse)
async def anotacoes(
    request: Request, ac: AcervoAtual, db: DBSession, usuario: CurrentUser, eu: Pessoais
):
    lista = await pessoal.listar_anotacoes(db, ac, usuario.id)
    return tela(request, "anotacoes", eu=eu, lista=lista)


# ----------------------------------------------------------------------------- arquivos


def _para_baixar(dados: dict, nome: str) -> Response:
    return Response(
        json.dumps(dados, ensure_ascii=False, indent=1),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{nome}"',
            "Cache-Control": "private, no-store",
        },
    )


async def _conteudo(arquivo: UploadFile) -> bytes:
    conteudo = await arquivo.read(MAX_ARQUIVO + 1)
    if len(conteudo) > MAX_ARQUIVO:
        raise domain_exc.SAA29BaseException("Arquivo grande demais.", status_code=413)
    return conteudo


# ----------------------------------------------------------------------------- API: favoritos


class PedidoDeFavorito(BaseModel):
    tipo: Literal["manual", "capitulo", "doc"]
    caminho: Caminho


@router.put("/api/favoritos")
async def api_favoritar(pedido: PedidoDeFavorito, ac: AcervoAtual, db: DBSession, eu: Militar):
    await pessoal.favoritar(db, ac, eu.id, pedido.tipo, pedido.caminho)
    return {"favorito": True}


@router.delete("/api/favoritos")
async def api_desfavoritar(
    db: DBSession, eu: Militar, tipo: str = Query(...), caminho: str = Query(...)
):
    await pessoal.desfavoritar(db, eu.id, tipo, caminho)
    return {"favorito": False}


@router.get("/api/favoritos/exportar")
async def api_exportar_favoritos(db: DBSession, usuario: CurrentUser):
    return _para_baixar(
        await pessoal.exportar_favoritos(db, usuario.id), "favoritos-manuais-a29.json"
    )


@router.post("/api/favoritos/importar")
async def api_importar_favoritos(
    ac: AcervoAtual, db: DBSession, eu: Militar, arquivo: Annotated[UploadFile, File()]
):
    return await pessoal.importar_favoritos(db, ac, eu.id, await _conteudo(arquivo))


# ----------------------------------------------------------------------------- API: leituras


class PedidoDeLeitura(BaseModel):
    doc: Caminho
    posicao: str | None = Field(None, max_length=300)  # None: o documento acabou de ser aberto


@router.put("/api/leituras", status_code=204)
async def api_registrar_leitura(
    pedido: PedidoDeLeitura, ac: AcervoAtual, db: DBSession, eu: Militar
):
    if pedido.posicao is None:
        await pessoal.registrar_abertura(db, ac, eu.id, pedido.doc)
    else:
        await pessoal.guardar_posicao(db, eu.id, pedido.doc, pedido.posicao)


@router.delete("/api/leituras", status_code=204)
async def api_esquecer_leitura(
    db: DBSession, eu: Militar, doc: str | None = Query(None, description="vazio: todas")
):
    await pessoal.esquecer_leitura(db, eu.id, doc)


# ----------------------------------------------------------------------------- API: anotações


class PedidoDeAnotacoes(BaseModel):
    """Só o que mudou desde a última gravação desta aba."""

    doc: Caminho
    fingerprint: str = Field("", max_length=100)
    novas: dict[Uid, dict] = Field(default_factory=dict, max_length=2000)
    mudadas: dict[Uid, dict] = Field(default_factory=dict, max_length=2000)
    apagadas: list[Uid] = Field(default_factory=list, max_length=2000)


@router.get("/api/anotacoes")
async def api_anotacoes(db: DBSession, eu: Militar, doc: str = Query(...)):
    return await pessoal.anotacoes_do_documento(db, eu.id, doc)


@router.put("/api/anotacoes")
async def api_gravar_anotacoes(
    pedido: PedidoDeAnotacoes, ac: AcervoAtual, db: DBSession, eu: Militar
):
    total = await pessoal.gravar_anotacoes(
        db, ac, eu.id, pedido.doc, pedido.fingerprint,
        pedido.novas, pedido.mudadas, pedido.apagadas,
    )
    return {"total": total}


@router.delete("/api/anotacoes", status_code=204)
async def api_apagar_anotacoes(db: DBSession, eu: Militar, doc: str = Query(...)):
    await pessoal.apagar_anotacoes(db, eu.id, doc)


@router.get("/api/anotacoes/exportar")
async def api_exportar_anotacoes(db: DBSession, usuario: CurrentUser):
    return _para_baixar(
        await pessoal.exportar_anotacoes(db, usuario.id), "anotacoes-manuais-a29.json"
    )


@router.post("/api/anotacoes/importar")
async def api_importar_anotacoes(
    ac: AcervoAtual, db: DBSession, eu: Militar, arquivo: Annotated[UploadFile, File()]
):
    return await pessoal.importar_anotacoes(db, ac, eu.id, await _conteudo(arquivo))
