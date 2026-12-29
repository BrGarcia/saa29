"""Telas e API dos manuais do A-29, em /manuais. Exigem login e só leem o acervo; o que cada
militar guarda está em `router_pessoal`.

As funções são síncronas de propósito: leem o índice e os PDFs com `sqlite3` e bibliotecas
bloqueantes, e o FastAPI as executa fora do laço de eventos.
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel, Field

from app.bootstrap.config import get_settings
from app.bootstrap.dependencies import get_current_user

from . import (
    busca,
    catalogo,
    edicoes,
    falhas,
    indice,
    links,
    router_atualizacao,
    router_edicoes,
    router_pessoal,
    service,
)
from .comum import AcervoAtual, tela
from .config import COLECOES, PREFIXO
from .router_pessoal import Pessoais, PosicaoGuardada
from .service import Acervo

router = APIRouter(dependencies=[Depends(get_current_user)])
router.include_router(router_pessoal.router)
router.include_router(router_atualizacao.router)
router.include_router(router_edicoes.router)

# O acervo em uso ou, com `?edicao=`, uma edição antiga.
AcervoOuEdicao = Annotated[Acervo, Depends(router_edicoes.acervo_ou_edicao)]

COOKIE_COLECAO = "manuais_colecao"  # a última aba usada na página inicial
PASSO_DA_BUSCA = 20


class PedidoDeItens(BaseModel):
    documentos: list[str] = Field(default_factory=list, max_length=service.MAX_ITENS)


def _mudou_para(endereco: str) -> RedirectResponse:
    """O mesmo item, com a caixa real do acervo no endereço."""
    return RedirectResponse(endereco, status_code=301)


# ----------------------------------------------------------------------------- não encontrado


def _origem_do_link(request: Request, ac: Acervo) -> dict | None:
    """De onde veio o link: a página de manuais que o navegador informa."""
    ref = urllib.parse.urlsplit(request.headers.get("referer", ""))
    if ref.netloc != request.url.netloc:
        return None
    caminho = ref.path
    if caminho.endswith("/pdfjs/web/viewer.html"):
        # Link clicado dentro da moldura: quem chama é o visualizador, com ?file=.
        caminho = urllib.parse.parse_qs(ref.query).get("file", [""])[0]
    for prefixo in (f"{PREFIXO}/doc/", f"{PREFIXO}/arquivo/"):
        if caminho.startswith(prefixo):
            caminho = urllib.parse.unquote(caminho[len(prefixo) :])
            break
    else:
        return None
    with ac.conexao() as con:
        d = indice.documento(con, caminho)
    return {
        "url": service.url_doc(caminho) + (f"#{ref.fragment}" if ref.fragment else ""),
        "titulo": d.titulo if d else caminho.rsplit("/", 1)[-1],
    }


def _nao_encontrado(
    request: Request, ac: Acervo, caminho: str, tipo: str = "documento"
) -> HTMLResponse:
    """O caminho pedido, de onde veio o link e os documentos com o mesmo código."""
    codigo = service.codigo_sugerido(caminho)
    sugeridos: list[indice.Documento] = []
    manual_do_link = None
    if tipo == "documento" and re.fullmatch(r"\d{2}-\d{2}(-\d{2})?", codigo):
        with ac.conexao() as con:
            manual_do_link = indice.manual(con, ac.categorias, caminho.split("/", 1)[0])
            sugeridos = indice.com_codigo(
                con, codigo, manual_do_link.id if manual_do_link else None
            )
        if manual_do_link and sugeridos and sugeridos[0].manual_id != manual_do_link.id:
            manual_do_link = None  # nenhum no manual do link: vieram de outros
    return tela(
        request,
        "erro",
        404,
        caminho=caminho,
        sugestao=codigo,
        tipo=tipo,
        origem=_origem_do_link(request, ac) if tipo == "documento" else None,
        sugeridos=sugeridos,
        manual_do_link=manual_do_link,
    )


# ----------------------------------------------------------------------------- navegação


@router.get("", response_class=HTMLResponse)
def inicio(request: Request, ac: AcervoAtual, eu: Pessoais, colecao: str | None = None):
    """As três coleções. A aba vem de ?colecao=, senão é a última usada."""
    pedida = colecao if colecao in COLECOES else None
    lembrada = request.cookies.get(COOKIE_COLECAO)
    atual = pedida or (lembrada if lembrada in COLECOES else COLECOES[0])
    with ac.conexao() as con:
        contagem = indice.contagem_por_colecao(con)
        lista = indice.manuais(con, ac.categorias, atual)
        andamento = service.andamento(con)
    resposta = tela(
        request,
        "inicio",
        eu=eu,
        atual=atual,
        contagem=contagem,
        total=sum(contagem.values()),
        grupos=service.agrupar_por_categoria(lista),
        tem_aprox=any(m.revisao.aprox for m in lista),
        andamento=andamento,
    )
    if pedida:
        resposta.set_cookie(
            COOKIE_COLECAO,
            pedida,
            max_age=365 * 86400,
            path=PREFIXO,
            samesite="lax",
            httponly=True,
            secure=get_settings().force_secure_cookies,
        )
    return resposta


@router.get("/manual/{pasta}", response_class=HTMLResponse)
def manual(request: Request, ac: AcervoAtual, eu: Pessoais, pasta: str):
    """Capítulos do manual, com o nome por extenso."""
    with ac.conexao() as con:
        m = indice.manual(con, ac.categorias, pasta)
        if m is not None:
            capitulos = indice.capitulos(con, m.id)
            docs = indice.documentos(con, m.id, None)
    if m is None:
        return _nao_encontrado(request, ac, pasta, "manual")
    if m.pasta != pasta:
        return _mudou_para(service.url_manual(m.pasta))
    return tela(
        request, "manual", eu=eu, m=m, capitulos=capitulos, documentos=docs, trilha=[],
        anterior=ac.revisao_anterior, antigas=edicoes.do_manual(ac, m.pasta),
    )


@router.get("/manual/{pasta}/{caminho:path}", response_class=HTMLResponse)
def capitulo(request: Request, ac: AcervoAtual, eu: Pessoais, pasta: str, caminho: str):
    """Subcapítulos e documentos do capítulo, com título oficial e selo de revisão."""
    caminho = caminho.strip("/")
    with ac.conexao() as con:
        m = indice.manual(con, ac.categorias, pasta)
        cap = indice.capitulo(con, m.id, caminho) if m else None
        if m is not None and cap is not None:
            trilha = indice.trilha_do_capitulo(con, m.id, cap.caminho)
            subcapitulos = indice.capitulos(con, m.id, cap.caminho)
            docs = indice.documentos(con, m.id, cap.id)
    if m is None or cap is None:
        return _nao_encontrado(request, ac, f"{pasta}/{caminho}", "capítulo")
    if (m.pasta, cap.caminho) != (pasta, caminho):
        return _mudou_para(service.url_manual(m.pasta, cap.caminho))
    return tela(
        request,
        "manual",
        eu=eu,
        m=m,
        cap=cap,
        capitulos=subcapitulos,
        documentos=docs,
        trilha=trilha,
        anterior=ac.revisao_anterior,
    )


# ----------------------------------------------------------------------------- leitura


@router.get("/doc/{caminho:path}", response_class=HTMLResponse)
def documento(
    request: Request, ac: AcervoAtual, eu: Pessoais, posicao: PosicaoGuardada, caminho: str
):
    achado = ac.localizar_pdf(caminho)
    if achado is None:
        return _nao_encontrado(request, ac, caminho)
    if achado != caminho:
        return _mudou_para(service.url_doc(achado))
    m = None
    trilha: list[indice.Capitulo] = []
    with ac.conexao() as con:  # o documento abre mesmo fora do índice
        d = indice.documento(con, achado)
        if d is not None:
            m = indice.manual_por_id(con, ac.categorias, d.manual_id)
            partes = d.caminho.split("/")
            if m is not None and len(partes) > 2:
                trilha = indice.trilha_do_capitulo(con, m.id, "/".join(partes[1:-1]))
    nome = achado.rsplit("/", 1)[-1]
    anterior = ac.revisao_anterior(achado)
    return tela(
        request,
        "doc",
        eu=eu,
        posicao=posicao,
        caminho=achado,
        nome=nome,
        titulo=d.titulo if d else catalogo.titulo_pelo_nome(nome),
        m=m,
        trilha=trilha,
        rodape=ac.impressao.aviso if ac.impressao.rodape else "",
        anterior=anterior,
        revisao_texto=anterior or (service.revisao(m.revisao) if m else "revisão não informada"),
    )


@router.get("/arquivo/{caminho:path}")
def arquivo(ac: AcervoOuEdicao, caminho: str) -> Response:
    """O PDF. Atende pedido parcial (Range): o visualizador abre o documento aos poucos."""
    achado = ac.localizar_pdf(caminho)
    if achado is None:
        raise HTTPException(404, "Arquivo não encontrado.")
    return FileResponse(
        ac.arquivo(achado),
        media_type="application/pdf",
        filename=achado.rsplit("/", 1)[-1],
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-cache"},
    )


@router.get("/lado", response_class=HTMLResponse)
def lado(request: Request, a: str = PREFIXO, b: str = PREFIXO):
    """Duas telas de manuais lado a lado, cada uma numa moldura."""
    return tela(
        request, "lado", a=service.endereco_interno(a), b=service.endereco_interno(b)
    )


# ----------------------------------------------------------------------------- revisões


@router.get("/revisoes", response_class=HTMLResponse)
def revisoes(request: Request, ac: AcervoAtual):
    """A revisão vigente de cada manual e o que ela mudou, uma tabela por coleção."""
    with ac.conexao() as con:
        linhas = indice.revisoes(con, ac.categorias)
    por_colecao = [(c, [x for x in linhas if x.manual.colecao == c]) for c in COLECOES]
    return tela(
        request,
        "revisoes",
        por_colecao=[(c, lista) for c, lista in por_colecao if lista],
        totais={
            "manuais": len(linhas),
            "documentos": sum(x.documentos for x in linhas),
            "novos": sum(x.novos for x in linhas),
            "revisados": sum(x.revisados for x in linhas),
            "temporarias": sum(x.temporarias for x in linhas),
        },
    )


@router.get("/revisoes/{pasta}", response_class=HTMLResponse)
def revisoes_do_manual(request: Request, ac: AcervoAtual, pasta: str, selo: str | None = None):
    """O que mudou na revisão vigente do manual, por capítulo."""
    selo = selo if selo in indice.SELOS_DO_PAINEL else None
    with ac.conexao() as con:
        m = indice.manual(con, ac.categorias, pasta)
        if m is not None:
            situacao = next(x for x in indice.revisoes(con, ac.categorias) if x.manual.id == m.id)
            grupos = indice.alterados(con, m.id, selo)
    if m is None:
        return _nao_encontrado(request, ac, pasta, "manual")
    if m.pasta != pasta:
        return _mudou_para(
            f"{PREFIXO}/revisoes/{service.url(m.pasta)}" + (f"?selo={selo}" if selo else "")
        )
    return tela(request, "revisoes_manual", m=m, s=situacao, grupos=grupos, selo=selo)


# ----------------------------------------------------------------------------- busca


@router.get("/busca", response_class=HTMLResponse)
def pagina_busca(
    request: Request,
    ac: AcervoAtual,
    q: str = "",
    colecao: str | None = None,
    manual: str | None = None,
    capitulo: str | None = None,
    categoria: str | None = None,
    mais_docs: int = 0,
    mais_texto: int = 0,
):
    """Resultados em dois blocos (documentos e texto), 20 por vez com "carregar mais"."""
    cat = int(categoria) if categoria and categoria.isdigit() else None
    n_docs = min(max(mais_docs, 0), 180) + PASSO_DA_BUSCA
    n_texto = min(max(mais_texto, 0), 180) + PASSO_DA_BUSCA
    achados, sugestoes = service.falhas_da_consulta(ac, q)
    r = None
    with ac.conexao() as con:
        filtros, opcoes = service.opcoes_de_filtro(
            ac, con, service.filtros(colecao, manual, capitulo, cat)
        )
        if q.strip():
            r = busca.buscar(con, q, filtros, limite=n_docs, blocos=("documentos",))
            r2 = busca.buscar(con, q, filtros, limite=n_texto, blocos=("paginas",))
            r.paginas, r.total_paginas, r.ms = r2.paginas, r2.total_paginas, r.ms + r2.ms
        andamento = service.andamento(con)
    escolhidos = {
        "colecao": filtros.colecao,
        "manual": filtros.manual,
        "capitulo": filtros.capitulo,
        "categoria": filtros.categoria,
    }
    escolhidos = {k: v for k, v in escolhidos.items() if v is not None}
    return tela(
        request,
        "busca",
        q=q,
        r=r,
        filtros=filtros,
        opcoes=opcoes,
        com_filtro=bool(escolhidos),
        consulta_url=urllib.parse.urlencode({"q": q, **escolhidos}),
        n_docs=n_docs,
        n_texto=n_texto,
        passo=PASSO_DA_BUSCA,
        MAX_CONTAGEM=busca.MAX_CONTAGEM,
        fragmento=busca.fragmento,
        anterior=ac.revisao_anterior,
        varias_colecoes=not filtros.colecao and not filtros.manual,
        falhas=achados,
        sugestoes_falha=sugestoes,
        fontes_falhas=(ac.codigos_de_falha() or falhas.IndiceDeFalhas({})).fontes,
        andamento=andamento,
    )


# ----------------------------------------------------------------------------- API


def _documento_ou_404(ac: Acervo, caminho: str) -> str:
    achado = ac.localizar_pdf(caminho)
    if achado is None:
        raise HTTPException(404, "Documento não encontrado.")
    return achado


@router.get("/api/busca")
def api_busca(
    ac: AcervoAtual,
    q: str = "",
    colecao: str | None = None,
    manual: str | None = None,
    capitulo: str | None = None,
    categoria: int | None = None,
    limite: int = 20,
    inicio: int = 0,
):
    if not q.strip():
        raise HTTPException(400, "Informe o que buscar.")
    return service.buscar(
        ac, q, service.filtros(colecao, manual, capitulo, categoria), limite, inicio
    )


@router.get("/api/sugestoes")
def api_sugestoes(
    ac: AcervoAtual, q: str = "", colecao: str | None = None, manual: str | None = None
):
    return {"itens": service.sugerir(ac, q, colecao, manual)}


@router.get("/api/falhas")
def api_falhas(
    ac: AcervoAtual,
    q: Annotated[str, Query(max_length=80, description="mensagem ou código de falha")] = "",
    ata: Annotated[str, Query(pattern=r"^\d{2}$|^$", description="capítulo: 34")] = "",
):
    """Procedimentos do FIM de uma mensagem ou de um capítulo inteiro, para a tela da pane."""
    return service.procedimentos_do_fim(ac, q, ata)


@router.get("/api/publicacoes")
def api_publicacoes(
    ac: AcervoAtual,
    ata: Annotated[str, Query(pattern=r"^\d{2}$", description="capítulo: 34")],
):
    """Os manuais com capítulo do sistema, para a tela da pane no celular."""
    return service.publicacoes_do_ata(ac, ata)


@router.get("/api/andamento")
def api_andamento(ac: AcervoAtual):
    """Quantos documentos a busca no texto já lê; `null` quando lê todos."""
    with ac.conexao() as con:
        return service.andamento(con)


@router.get("/api/revisoes")
def api_revisoes(ac: AcervoAtual):
    with ac.conexao() as con:
        linhas = indice.revisoes(con, ac.categorias)
    return {"manuais": [service.situacao_de_revisao(x) for x in linhas]}


@router.get("/api/destino")
def api_destino(
    ac: AcervoOuEdicao,
    doc: str = Query(..., description="caminho do documento no acervo"),
    nome: str | None = Query(None, description="destino nomeado, como escrito no link"),
    pagina: int | None = Query(None, description="índice da página no PDF (0 = primeira)"),
):
    """Página e ponto a que um link entre PDFs leva."""
    achado = _documento_ou_404(ac, doc)
    try:
        if pagina is not None:
            d = links.resolver_pagina(ac.arquivo(achado), pagina)
        else:
            d = links.resolver_destino(ac.arquivo(achado), nome or "")
    except Exception as erro:  # PDF com defeito não derruba nada
        raise HTTPException(422, "Não foi possível ler o documento.") from erro
    return {"doc": achado, **d.como_dict()}


@router.get("/api/links")
def api_links(
    ac: AcervoAtual,
    doc: str = Query(..., description="caminho do documento no acervo"),
    pagina: int | None = Query(None, ge=1, description="só os links desta página"),
):
    return service.referencias(ac, _documento_ou_404(ac, doc), pagina)


@router.post("/api/itens")
def api_itens(ac: AcervoAtual, pedido: PedidoDeItens):
    """Título e revisão de cada documento pedido. Só leitura, apesar do POST: uma página de
    diagrama aponta para centenas de documentos, que não cabem num endereço."""
    return {"documentos": service.situacao_de_documentos(ac, pedido.documentos)}
