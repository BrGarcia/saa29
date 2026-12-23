"""Atualização dos manuais: tela e API, só para Administrador, Inspetor e Encarregado."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app.bootstrap.dependencies import EncarregadoInspetorOuAdmin
from app.shared.core import exceptions as domain_exc
from app.shared.core.tempo import para_local

from . import atualizacao, copia_r2, indice, origem, relatorio
from .comum import AcervoAtual, tela
from .router_pessoal import Pessoais

router = APIRouter()

MAX_LISTA = 30 * 1024 * 1024
MAX_TEXTO = 1024 * 1024
MAX_LOTE = 16 * 1024 * 1024
TAMANHO_DO_LOTE = 8 * 1024 * 1024  # o que o navegador manda por vez


# ----------------------------------------------------------------------------- dependências


def lugar_do_acervo(ac: AcervoAtual) -> atualizacao.Lugar:
    return atualizacao.Lugar(ac.data, ac.pasta_indice)


def obter_disparo():
    """Como uma operação começa a rodar; os testes trocam."""
    return atualizacao.disparar_processo


LugarAtual = Annotated[atualizacao.Lugar, Depends(lugar_do_acervo)]
Disparo = Annotated[object, Depends(obter_disparo)]


@contextmanager
def _erros() -> Iterator[None]:
    try:
        yield
    except atualizacao.Ocupado as erro:
        raise domain_exc.ConflitoNegocioError(str(erro)) from erro
    except atualizacao.NaoExiste as erro:
        raise domain_exc.EntidadeNaoEncontradaError(str(erro)) from erro
    except (atualizacao.ErroDeAtualizacao, origem.OrigemInvalida) as erro:
        raise domain_exc.SAA29BaseException(str(erro), status_code=422) from erro


def _quem(usuario) -> dict:
    return {"id": str(usuario.id), "nome": usuario.trigrama or usuario.username}


# ----------------------------------------------------------------------------- telas


def _data_hora(iso: str) -> str:
    try:
        return f"{para_local(dt.datetime.fromisoformat(iso)):%d/%m/%Y %H:%M}"
    except ValueError:
        return ""


def _mb(n: int) -> str:
    return "menos de 1 MB" if n < 1024 * 1024 else f"{round(n / 1048576):,} MB".replace(",", ".")


@router.get("/atualizar", response_class=HTMLResponse)
def pagina_de_atualizacao(
    request: Request, ac: AcervoAtual, lugar: LugarAtual, eu: Pessoais,
    disparar: Disparo, _usuario: EncarregadoInspetorOuAdmin,
):
    curso = atualizacao.situacao(lugar, disparar)
    try:
        with ac.conexao() as con:
            contagens = indice.contagens(con)
    except indice.IndiceDanificado:
        contagens = None
    r2 = copia_r2.balde_das_configuracoes() is not None
    return tela(
        request,
        "atualizar",
        eu=eu,
        em_curso=curso,
        historico=[r for r in atualizacao.historico(lugar) if r["estado"] in atualizacao.FIM],
        guardados=atualizacao.guardados(lugar),
        no_acervo=set(atualizacao.pastas_de_manual(lugar.data)),
        contagens=contagens,
        tem_relatorio=(lugar.index / relatorio.ARQUIVO).is_file(),
        r2_configurado=r2,
        r2_pendentes=len(copia_r2.pendentes(lugar)) if r2 else 0,
        data_hora=_data_hora,
        mb=_mb,
    )


@router.get("/atualizar/relatorio", response_class=PlainTextResponse)
def relatorio_da_leitura(lugar: LugarAtual, _usuario: EncarregadoInspetorOuAdmin):
    """PDFs com erro, MD5 divergente e links sem destino, da última leitura do acervo."""
    try:
        return (lugar.index / relatorio.ARQUIVO).read_text(encoding="utf-8")
    except OSError as erro:
        raise domain_exc.EntidadeNaoEncontradaError("Ainda não há relatório.") from erro


# ----------------------------------------------------------------------------- API


_LISTA = TypeAdapter(list[tuple[str, int, float]])
_PEDACOS = TypeAdapter(list[tuple[int, int, int]])


def _ler_pasta(
    lugar: LugarAtual,
    lista: Annotated[UploadFile, File(description="JSON: [[caminho, bytes, data], …]")],
    textos: Annotated[list[UploadFile] | None, File(description="nome = posição na lista")] = None,
) -> origem.Origem:
    """A pasta escolhida no navegador, sem os PDFs."""
    bruto = lista.file.read(MAX_LISTA + 1)
    if len(bruto) > MAX_LISTA:
        raise domain_exc.SAA29BaseException("A pasta tem arquivos demais.", status_code=413)
    try:
        arquivos = _LISTA.validate_json(bruto)
        conteudos = {int(t.filename or ""): t.file.read(MAX_TEXTO) for t in textos or []}
    except (ValidationError, ValueError) as erro:
        raise domain_exc.SAA29BaseException("Lista de arquivos inválida.", status_code=422) from erro
    with _erros():
        return origem.ler(arquivos, conteudos, atualizacao.pastas_de_manual(lugar.data))


PastaEscolhida = Annotated[origem.Origem, Depends(_ler_pasta)]


@router.get("/api/atualizacao")
def api_situacao(lugar: LugarAtual, disparar: Disparo, _usuario: EncarregadoInspetorOuAdmin):
    return {"em_curso": atualizacao.situacao(lugar, disparar)}


@router.post("/api/atualizacao/comparar")
def api_comparar(lugar: LugarAtual, _usuario: EncarregadoInspetorOuAdmin, pasta: PastaEscolhida):
    """O que a pasta escolhida mudaria no acervo. Não grava nada."""
    return atualizacao.comparar_com_o_acervo(lugar, pasta)


@router.post("/api/atualizacao", status_code=201)
def api_iniciar(
    lugar: LugarAtual, usuario: EncarregadoInspetorOuAdmin, pasta: PastaEscolhida,
    manuais: Annotated[str, Form(description="JSON: nomes dos manuais escolhidos")],
    de: Annotated[str, Form(max_length=200)] = "",
):
    try:
        escolhidos = TypeAdapter(list[str]).validate_json(manuais)
    except ValidationError as erro:
        raise domain_exc.SAA29BaseException("Escolha de manuais inválida.", status_code=422) from erro
    with _erros():
        envio = atualizacao.iniciar(lugar, _quem(usuario), pasta, escolhidos, de)
    return {**envio, "lote": TAMANHO_DO_LOTE}


@router.post("/api/atualizacao/{id_}/partes")
def api_receber(
    lugar: LugarAtual, _usuario: EncarregadoInspetorOuAdmin, id_: str,
    pedacos: Annotated[str, Form(description="JSON: [[posição, início, bytes], …]")],
    dados: Annotated[UploadFile, File(description="os pedaços, um depois do outro")],
):
    try:
        lista = _PEDACOS.validate_json(pedacos)
    except ValidationError as erro:
        raise domain_exc.SAA29BaseException("Lote inválido.", status_code=422) from erro
    tamanho = dados.size or 0
    if tamanho > MAX_LOTE:
        raise domain_exc.SAA29BaseException("Lote grande demais.", status_code=413)
    if any(n < 0 for _i, _inicio, n in lista) or sum(n for _i, _inicio, n in lista) != tamanho:
        raise domain_exc.SAA29BaseException("Lote incompleto.", status_code=422)
    with _erros():
        reg = atualizacao.receber(
            lugar, id_, ((i, inicio, dados.file.read(n)) for i, inicio, n in lista)
        )
    return {"feitos": reg["feitos"], "total": reg["total"]}


@router.post("/api/atualizacao/{id_}/concluir", status_code=202)
def api_concluir(
    lugar: LugarAtual, disparar: Disparo, _usuario: EncarregadoInspetorOuAdmin, id_: str
):
    with _erros():
        return atualizacao.concluir(lugar, id_, disparar)


@router.post("/api/atualizacao/{id_}/cancelar")
def api_cancelar(lugar: LugarAtual, _usuario: EncarregadoInspetorOuAdmin, id_: str):
    with _erros():
        return atualizacao.cancelar(lugar, id_)


@router.post("/api/acervo/verificar", status_code=202)
def api_verificar(lugar: LugarAtual, disparar: Disparo, usuario: EncarregadoInspetorOuAdmin):
    """Relê a pasta do acervo, depois de uma mudança feita à mão no servidor."""
    with _erros():
        return atualizacao.pedir(lugar, "verificar", _quem(usuario), disparar)


@router.post("/api/acervo/copiar", status_code=202)
def api_copiar(lugar: LugarAtual, disparar: Disparo, usuario: EncarregadoInspetorOuAdmin):
    if copia_r2.balde_das_configuracoes() is None:
        raise domain_exc.ConflitoNegocioError("O R2 não está configurado neste servidor.")
    with _erros():
        return atualizacao.pedir(lugar, "copiar", _quem(usuario), disparar)


class PedidoDeManual(BaseModel):
    pasta: str = Field(min_length=1, max_length=200)


class PedidoDeVolta(PedidoDeManual):
    guardado: str = Field(max_length=40)


@router.post("/api/acervo/retirar", status_code=202)
def api_retirar(
    lugar: LugarAtual, disparar: Disparo, usuario: EncarregadoInspetorOuAdmin,
    pedido: PedidoDeManual,
):
    with _erros():
        return atualizacao.pedir(
            lugar, "retirar", _quem(usuario), disparar, pasta=pedido.pasta
        )


@router.post("/api/acervo/voltar", status_code=202)
def api_voltar(
    lugar: LugarAtual, disparar: Disparo, usuario: EncarregadoInspetorOuAdmin,
    pedido: PedidoDeVolta,
):
    """Devolve ao acervo uma revisão guardada. A que está em uso fica guardada no lugar dela."""
    with _erros():
        return atualizacao.pedir(
            lugar, "voltar", _quem(usuario), disparar,
            pasta=pedido.pasta, guardado=pedido.guardado,
        )


@router.delete("/api/guardados", status_code=204)
def api_apagar_guardado(
    lugar: LugarAtual, _usuario: EncarregadoInspetorOuAdmin,
    guardado: str = Query(...), pasta: str = Query(...),
):
    with _erros():
        atualizacao.apagar_guardado(lugar, guardado, pasta)
