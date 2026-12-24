"""Consulta das edições antigas: os manuais que saíram do acervo e ficaram guardados.

São só para leitura: não entram na busca, nos favoritos nem nas anotações, e toda tela avisa
que a edição não é a que está em uso.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from . import catalogo, edicoes, service
from .comum import AcervoAtual, tela
from .config import PREFIXO

router = APIRouter(prefix="/edicoes/{edicao}")


def _nao_guardada(request: Request, caminho: str) -> HTMLResponse:
    return tela(request, "erro", 404, caminho=caminho, tipo="edição antiga")


@router.get("/manual/{pasta}", response_class=HTMLResponse)
@router.get("/manual/{pasta}/{capitulo:path}", response_class=HTMLResponse)
def manual(request: Request, ac: AcervoAtual, edicao: str, pasta: str, capitulo: str = ""):
    """Capítulos e documentos de uma edição antiga, lidos da pasta guardada."""
    antiga = edicoes.abrir(ac, edicao)
    conteudo = edicoes.conteudo(antiga, ac.data, pasta, capitulo.strip("/")) if antiga else None
    if conteudo is None:
        return _nao_guardada(request, f"{pasta}/{capitulo}".strip("/"))
    return tela(
        request, "edicao", edicao=edicao, base=f"{PREFIXO}/edicoes/{edicao}",
        em_uso=(ac.data / pasta).is_dir(), anterior=antiga.revisao_anterior, **conteudo,
    )  # fmt: skip


@router.get("/doc/{caminho:path}", response_class=HTMLResponse)
def documento(request: Request, ac: AcervoAtual, edicao: str, caminho: str) -> Response:
    antiga = edicoes.abrir(ac, edicao)
    achado = antiga.localizar_pdf(caminho) if antiga else None
    if achado is None:
        # link da edição antiga para outro manual: só há o que está em uso
        em_uso = ac.localizar_pdf(caminho)
        if em_uso:
            return RedirectResponse(service.url_doc(em_uso), status_code=307)
        return _nao_guardada(request, caminho)
    pasta, nome = achado.split("/", 1)[0], achado.rsplit("/", 1)[-1]
    pdf = antiga.arquivo(achado)
    revisao = antiga.revisao_anterior(achado) or edicoes.revisao(antiga.data, pasta)
    return tela(
        request, "edicao_doc", edicao=edicao, base=f"{PREFIXO}/edicoes/{edicao}",
        caminho=achado, nome=nome, titulo=catalogo.titulo(pdf, catalogo.ler_auxiliar(pdf)),
        pasta=pasta, nome_curto=edicoes.nome_curto(pasta), revisao_texto=revisao,
        capitulo="/".join(achado.split("/")[1:-1]),
        em_uso=ac.localizar_pdf(achado), rodape=ac.impressao.aviso if ac.impressao.rodape else "",
    )  # fmt: skip


def acervo_ou_edicao(ac: AcervoAtual, edicao: str = "") -> service.Acervo:
    """O acervo em uso ou, com `?edicao=`, a pasta de uma edição antiga."""
    if not edicao:
        return ac
    antiga = edicoes.abrir(ac, edicao)
    if antiga is None:
        raise HTTPException(404, "Esta edição não está mais guardada.")
    return antiga
