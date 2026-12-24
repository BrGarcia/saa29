"""O que as rotas de manuais têm em comum: o acervo em uso e os templates."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates

from app.bootstrap.config import get_settings

from . import catalogo, indice, service
from .config import PREFIXO, ROTULO_COLECAO
from .service import Acervo

logger = logging.getLogger(__name__)

templates = Jinja2Templates(directory="app/web/templates")
templates.env.filters.update(
    url=service.url,
    revisao=service.revisao,
    milhar=service.milhar,
    data_br=catalogo.data_br,
)
templates.env.globals.update(
    selos=catalogo.selos,
    sigla=catalogo.sigla,
    ROTULO_COLECAO=ROTULO_COLECAO,
    TIPO_FALHA=service.TIPO_FALHA,
    PASTA_AVULSOS=indice.PASTA_AVULSOS,
)


@lru_cache
def _acervo_das_configuracoes() -> Acervo:
    s = get_settings()
    return Acervo.abrir(s.manuais_acervo_dir, s.manuais_indice_dir)


def obter_acervo() -> Acervo:
    return _acervo_das_configuracoes()


AcervoAtual = Annotated[Acervo, Depends(obter_acervo)]


async def responder_indice_danificado(request: Request, erro: Exception) -> Response:
    """503 com o que fazer, em vez de erro interno (LC-86)."""
    logger.error("[Manuais] Índice danificado: %s", erro)
    if request.url.path.startswith((f"{PREFIXO}/api/", f"{PREFIXO}/arquivo/")):
        detalhe = "O índice dos manuais está danificado. Use Atualizar → Verificar acervo."
        return JSONResponse({"detail": detalhe}, status_code=503)
    return tela(request, "danificado", 503)


def tela(request: Request, nome_da_tela: str, status: int = 200, /, **dados) -> HTMLResponse:
    return templates.TemplateResponse(
        request, f"manuais/{nome_da_tela}.html", {"request": request, **dados}, status_code=status
    )
