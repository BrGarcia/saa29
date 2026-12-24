"""Favoritos, leituras e anotações de cada militar.

Toda função recebe o `usuario_id` da sessão e só enxerga as linhas dele. O caminho é sempre
conferido no acervo e gravado com a caixa real; título e revisão mostrados são os atuais.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.shared.core import exceptions as domain_exc
from app.shared.core.tempo import agora_utc, hoje_local, para_local

from . import indice, service
from .models import ManualAnotacao, ManualFavorito, ManualLeitura
from .service import Acervo

TIPOS = ("manual", "capitulo", "doc")
MAX_RECENTES = 10
MAX_LEITURAS = 500  # documentos lembrados por militar
MAX_IMPORTACAO = 2000
MAX_ANOTACAO = 300_000  # caracteres de uma anotação; um desenho longo tem uns 50 mil
# Do PDF.js, só o que volta inteiro ao reabrir: nota (3), realce (9) e desenho à mão (15).
TIPOS_DE_ANOTACAO = (3, 9, 15)
FORMATO_FAVORITOS = "manuais-a29/favoritos"  # os mesmos arquivos do programa manuais-a29
FORMATO_ANOTACOES = "manuais-a29/anotacoes"


def _recusar(motivo: str) -> domain_exc.SAA29BaseException:
    return domain_exc.SAA29BaseException(motivo, status_code=422)


# ----------------------------------------------------------------------------- situação atual


@dataclass
class Item:
    """Uma linha das listas pessoais, com a situação de hoje no acervo."""

    tipo: str
    caminho: str
    nome: str
    manual: str
    url: str | None  # None: não está mais no acervo
    revisao: str = ""
    dica: str = ""


def situacao(ac: Acervo, pedidos: Iterable[tuple[str, str]]) -> dict[tuple[str, str], Item]:
    """O item atual de cada (tipo, caminho) pedido. O que não existe fica de fora."""
    pedidos = set(pedidos)
    achados: dict[tuple[str, str], Item] = {}
    documentos = service.situacao_de_documentos(ac, [c for t, c in pedidos if t == "doc"])
    for caminho, d in documentos.items():
        if d["existe"]:
            achados["doc", caminho] = Item(
                "doc", d["caminho"], d["titulo"], d["manual"], d["url"], d["revisao"]
            )
    with ac.conexao() as con:
        for tipo, caminho in pedidos:
            if tipo == "doc":
                continue
            pasta, _, dentro = caminho.strip("/").partition("/")
            m = indice.manual(con, ac.categorias, pasta)
            if m is None:
                continue
            rev = service.revisao(m.revisao)
            if tipo == "manual" and not dentro:
                achados[tipo, caminho] = Item(
                    tipo, m.pasta, m.descricao, m.sigla, service.url_manual(m.pasta), rev
                )
            elif tipo == "capitulo" and dentro:
                cap = indice.capitulo(con, m.id, dentro)
                if cap is not None:
                    achados[tipo, caminho] = Item(
                        tipo,
                        f"{m.pasta}/{cap.caminho}",
                        cap.rotulo,
                        m.nome_curto,
                        service.url_manual(m.pasta, cap.caminho),
                        rev,
                    )
    return achados


async def _situacao(ac: Acervo, pedidos: Iterable[tuple[str, str]]) -> dict[tuple[str, str], Item]:
    return await run_in_threadpool(situacao, ac, list(pedidos))


async def _item_ou_404(ac: Acervo, tipo: str, caminho: str) -> Item:
    achado = (await _situacao(ac, [(tipo, caminho)])).get((tipo, caminho))
    if achado is None:
        raise domain_exc.EntidadeNaoEncontradaError("Não encontrado no acervo.")
    return achado


def _atual_ou_guardado(
    atuais: dict[tuple[str, str], Item], tipo: str, linha, dica: str = ""
) -> Item:
    """O que saiu do acervo continua na lista, sem link: só o militar tira."""
    atual = atuais.get((tipo, linha.caminho))
    if atual is None:
        fora = "não está mais no acervo"
        dica = f"{dica} · {fora}" if dica else fora
        return Item(tipo, linha.caminho, linha.titulo, linha.manual, None, dica=dica)
    return Item(tipo, linha.caminho, atual.nome, atual.manual, atual.url, atual.revisao, dica)


def _utc(valor: datetime) -> datetime:
    """O SQLite devolve a data sem fuso; ela foi gravada em UTC."""
    return valor.replace(tzinfo=timezone.utc) if valor.tzinfo is None else valor


def quando(valor: datetime) -> str:
    minutos = round((agora_utc() - _utc(valor)).total_seconds() / 60)
    if minutos < 1:
        return "agora"
    if minutos < 60:
        return f"há {minutos} min"
    if minutos < 24 * 60:
        return f"há {round(minutos / 60)} h"
    return para_local(valor).strftime("%d/%m/%Y")


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


# ----------------------------------------------------------------------------- favoritos


async def chaves_dos_favoritos(db: AsyncSession, usuario_id: uuid.UUID) -> set[tuple[str, str]]:
    linhas = await db.execute(
        select(ManualFavorito.tipo, ManualFavorito.caminho).where(
            ManualFavorito.usuario_id == usuario_id
        )
    )
    return {(tipo, caminho) for tipo, caminho in linhas}


async def favoritar(
    db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID, tipo: str, caminho: str
) -> None:
    item = await _item_ou_404(ac, tipo, caminho)
    await _gravar_favoritos(db, usuario_id, [item])


async def _gravar_favoritos(db: AsyncSession, usuario_id: uuid.UUID, itens: list[Item]) -> None:
    for i in itens:
        await db.execute(
            insert(ManualFavorito)
            .values(
                usuario_id=usuario_id,
                tipo=i.tipo,
                caminho=i.caminho,
                titulo=i.nome[:500],
                manual=i.manual[:100],
            )
            .on_conflict_do_nothing()
        )


async def desfavoritar(db: AsyncSession, usuario_id: uuid.UUID, tipo: str, caminho: str) -> None:
    await db.execute(
        delete(ManualFavorito).where(
            ManualFavorito.usuario_id == usuario_id,
            ManualFavorito.tipo == tipo,
            ManualFavorito.caminho == caminho,
        )
    )


async def _favoritos(db: AsyncSession, usuario_id: uuid.UUID) -> list[ManualFavorito]:
    return list(
        await db.scalars(
            select(ManualFavorito)
            .where(ManualFavorito.usuario_id == usuario_id)
            .order_by(ManualFavorito.created_at, ManualFavorito.caminho)
        )
    )


async def listar_favoritos(db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID) -> dict:
    """Manuais, capítulos e documentos; estes agrupados por manual."""
    linhas = await _favoritos(db, usuario_id)
    atuais = await _situacao(ac, ((x.tipo, x.caminho) for x in linhas))
    itens = [_atual_ou_guardado(atuais, x.tipo, x) for x in linhas]
    por_manual: dict[str, list[Item]] = {}
    for i in itens:
        if i.tipo == "doc":
            por_manual.setdefault(i.manual or "Outros", []).append(i)
    return {
        "total": len(itens),
        "manuais": [i for i in itens if i.tipo == "manual"],
        "capitulos": [i for i in itens if i.tipo == "capitulo"],
        "documentos": sorted(por_manual.items(), key=lambda g: g[0].lower()),
        "n_documentos": sum(len(g) for g in por_manual.values()),
    }


async def exportar_favoritos(db: AsyncSession, usuario_id: uuid.UUID) -> dict:
    return {
        "formato": FORMATO_FAVORITOS,
        "versao": 1,
        "favoritos": [
            {
                "tipo": x.tipo,
                "id": x.caminho,
                "titulo": x.titulo,
                "sub": x.manual,
                "em": _utc(x.created_at).isoformat(),
            }
            for x in await _favoritos(db, usuario_id)
        ],
    }


def _ler_legado(texto: str) -> tuple[list[tuple[str, str, str]], int]:
    r"""Favoritos do programa antigo (eTechPubs), arquivo DATA-ALX.txt.

    Uma linha por favorito, com campos separados por "#;#"; o primeiro é o caminho na máquina
    antiga: C:\...\DATA\DATA-ALX\DATA\AIPC_1742\CHAPTER_23\AIPC1742_23-21-00.XML, ou a pasta
    de um capítulo. O .xml (.title, nos mais antigos) acompanha o PDF de mesmo nome.
    """
    itens, ilegiveis = [], 0
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        campos = linha.split("#;#")
        caminho = campos[0].strip().replace("/", "\\")
        achado = re.search(r"\\data\\data-[^\\]+\\data\\(.+)$", caminho, re.I) or re.search(
            r"\\data\\(.+)$", caminho, re.I
        )
        if achado is None:
            ilegiveis += 1
            continue
        rel = achado.group(1).replace("\\", "/").rstrip("/")
        titulo = (campos[1].strip() if len(campos) > 1 else "") or rel
        ext = re.search(r"\.(xml|title|pdf)$", rel, re.I)
        if ext:
            itens.append(("doc", rel[: ext.start()] + ".PDF", titulo))
        else:
            itens.append(("capitulo" if "/" in rel else "manual", rel, titulo))
    return itens, ilegiveis


def ler_arquivo_de_favoritos(conteudo: bytes) -> tuple[list[tuple[str, str, str]], int]:
    """(tipo, caminho, título) de cada favorito do arquivo e quantas linhas não deu para ler."""
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = conteudo.decode("cp1252", errors="replace")  # o programa antigo grava em Latin-1
    if "#;#" in texto:
        itens, ilegiveis = _ler_legado(texto)
    else:
        ilegiveis = 0
        try:
            dados = json.loads(texto)
            lista = dados["favoritos"] if isinstance(dados, dict) else dados
            itens = [
                (f["tipo"], f["id"], str(f.get("titulo") or f["id"]))
                for f in lista
                if isinstance(f, dict) and f.get("tipo") in TIPOS and isinstance(f.get("id"), str)
            ]
        except (ValueError, KeyError, TypeError, RecursionError) as erro:
            raise _recusar("Arquivo não reconhecido.") from erro
    if not itens:
        raise _recusar("Arquivo não reconhecido: nenhum favorito encontrado.")
    if len(itens) > MAX_IMPORTACAO:
        raise _recusar(
            f"O arquivo tem mais de {service.milhar(MAX_IMPORTACAO)} favoritos."
        )
    return itens, ilegiveis


async def importar_favoritos(
    db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID, conteudo: bytes
) -> dict:
    """Soma os favoritos do arquivo aos do militar. Não apaga nem duplica nenhum."""
    lidos, ilegiveis = ler_arquivo_de_favoritos(conteudo)
    atuais = await _situacao(ac, ((t, c) for t, c, _ in lidos))
    ja_tinha = await chaves_dos_favoritos(db, usuario_id)
    novos: dict[tuple[str, str], Item] = {}
    repetidos: set[tuple[str, str]] = set()
    fora = []
    for tipo, caminho, titulo in lidos:
        item = atuais.get((tipo, caminho))
        if item is None:
            fora.append(f"{titulo} ({caminho})")
        elif (tipo, item.caminho) in ja_tinha:
            repetidos.add((tipo, item.caminho))
        else:
            novos[tipo, item.caminho] = item
    await _gravar_favoritos(db, usuario_id, list(novos.values()))
    partes = [
        _plural(len(novos), "favorito importado", "favoritos importados")
        if novos
        else "Nenhum favorito novo"
    ]
    if repetidos:
        partes.append(_plural(len(repetidos), "já estava na lista", "já estavam na lista"))
    if fora:
        partes.append(_plural(len(fora), "não está no acervo", "não estão no acervo"))
    if ilegiveis:
        partes.append(_plural(ilegiveis, "linha não reconhecida", "linhas não reconhecidas"))
    return {"importados": len(novos), "mensagem": "; ".join(partes) + ".", "fora": fora}


# ----------------------------------------------------------------------------- leituras


def normalizar_posicao(fragmento: str | None) -> str:
    """'#page=3&zoom=auto,-87,842' → sem o '#'; qualquer outra coisa → ''."""
    m = re.match(r"#?(page=\d{1,6}(?:&zoom=[\w.,+-]{1,60})?)", fragmento or "", re.ASCII)
    return m.group(1) if m else ""


async def registrar_abertura(
    db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID, caminho: str
) -> None:
    """Põe o documento no topo dos recentes, sem perder a posição guardada."""
    item = await _item_ou_404(ac, "doc", caminho)
    visto = {"titulo": item.nome[:500], "manual": item.manual[:100], "aberto_em": agora_utc()}
    await db.execute(
        insert(ManualLeitura)
        .values(usuario_id=usuario_id, caminho=item.caminho, **visto)
        .on_conflict_do_update(index_elements=["usuario_id", "caminho"], set_=visto)
    )
    antigas = (
        select(ManualLeitura.id)
        .where(ManualLeitura.usuario_id == usuario_id)
        .order_by(ManualLeitura.aberto_em.desc())
        .limit(-1)
        .offset(MAX_LEITURAS)
    )
    await db.execute(delete(ManualLeitura).where(ManualLeitura.id.in_(antigas)))


async def guardar_posicao(
    db: AsyncSession, usuario_id: uuid.UUID, caminho: str, posicao: str
) -> None:
    """Só atualiza: se o militar limpou o histórico com o documento aberto, ele não volta."""
    await db.execute(
        update(ManualLeitura)
        .where(ManualLeitura.usuario_id == usuario_id, ManualLeitura.caminho == caminho)
        .values(posicao=normalizar_posicao(posicao))
    )


async def posicao_guardada(db: AsyncSession, usuario_id: uuid.UUID, caminho: str) -> str:
    return (
        await db.scalar(
            select(ManualLeitura.posicao).where(
                ManualLeitura.usuario_id == usuario_id, ManualLeitura.caminho == caminho
            )
        )
        or ""
    )


async def esquecer_leitura(db: AsyncSession, usuario_id: uuid.UUID, caminho: str | None) -> None:
    """Um documento ou, sem `caminho`, o histórico inteiro."""
    apagar = delete(ManualLeitura).where(ManualLeitura.usuario_id == usuario_id)
    if caminho is not None:
        apagar = apagar.where(ManualLeitura.caminho == caminho)
    await db.execute(apagar)


async def contar_recentes(db: AsyncSession, usuario_id: uuid.UUID) -> int:
    total = await db.scalar(
        select(func.count()).select_from(ManualLeitura).where(ManualLeitura.usuario_id == usuario_id)
    )
    return min(total or 0, MAX_RECENTES)


async def _leituras(
    db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID, limite: int
) -> tuple[list[ManualLeitura], dict[tuple[str, str], Item]]:
    linhas = list(
        await db.scalars(
            select(ManualLeitura)
            .where(ManualLeitura.usuario_id == usuario_id)
            .order_by(ManualLeitura.aberto_em.desc())
            .limit(limite)
        )
    )
    return linhas, await _situacao(ac, (("doc", x.caminho) for x in linhas))


async def listar_recentes(db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID) -> list[Item]:
    linhas, atuais = await _leituras(db, ac, usuario_id, MAX_RECENTES)
    return [_atual_ou_guardado(atuais, "doc", x, quando(x.aberto_em)) for x in linhas]


async def listar_historico(
    db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID
) -> list[tuple[str, list[Item]]]:
    """Um grupo por dia, do mais novo ao mais antigo."""
    linhas, atuais = await _leituras(db, ac, usuario_id, MAX_LEITURAS)
    hoje = hoje_local()
    nomes = {hoje: "Hoje", hoje - timedelta(days=1): "Ontem"}
    grupos: list[tuple[str, list[Item]]] = []
    for x in linhas:
        em = para_local(x.aberto_em)
        dia = nomes.get(em.date(), em.strftime("%d/%m/%Y"))
        if not grupos or grupos[-1][0] != dia:
            grupos.append((dia, []))
        grupos[-1][1].append(_atual_ou_guardado(atuais, "doc", x, em.strftime("%H:%M")))
    return grupos


# ----------------------------------------------------------------------------- anotações


def _texto_da_anotacao(dados: object) -> tuple[int, str]:
    """(página, JSON) de uma anotação do PDF.js; recusa o que ele não recriaria."""
    if isinstance(dados, dict) and dados.get("annotationType") in TIPOS_DE_ANOTACAO:
        pagina = dados.get("pageIndex")
        if type(pagina) is int and 0 <= pagina < 100_000:
            texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
            if len(texto) <= MAX_ANOTACAO:
                return pagina, texto
            raise _recusar("Anotação grande demais para ser guardada.")
    raise _recusar("Anotação em formato não reconhecido.")


async def anotacoes_do_documento(db: AsyncSession, usuario_id: uuid.UUID, caminho: str) -> dict:
    linhas = list(
        await db.scalars(
            select(ManualAnotacao)
            .where(ManualAnotacao.usuario_id == usuario_id, ManualAnotacao.caminho == caminho)
            .order_by(ManualAnotacao.pagina, ManualAnotacao.updated_at)
        )
    )
    return {
        "fingerprints": sorted({x.fingerprint for x in linhas if x.fingerprint}),
        "anotacoes": [{"uid": x.uid, "dados": json.loads(x.dados)} for x in linhas],
    }


async def gravar_anotacoes(
    db: AsyncSession,
    ac: Acervo,
    usuario_id: uuid.UUID,
    caminho: str,
    fingerprint: str,
    novas: dict[str, dict],
    mudadas: dict[str, dict],
    apagadas: list[str],
) -> int:
    """Aplica só o que mudou e devolve quantas anotações o documento tem agora.

    Mudança em anotação que já foi apagada em outra aba não a traz de volta: só `novas` cria.
    """
    novas_validas = {uid: _texto_da_anotacao(d) for uid, d in novas.items()}
    mudadas_validas = {uid: _texto_da_anotacao(d) for uid, d in mudadas.items()}
    item = await _item_ou_404(ac, "doc", caminho)
    do_documento = (
        ManualAnotacao.usuario_id == usuario_id,
        ManualAnotacao.caminho == item.caminho,
    )
    agora = agora_utc()
    for uid, (pagina, dados) in novas_validas.items():
        valores = {"pagina": pagina, "dados": dados, "updated_at": agora}
        await db.execute(
            insert(ManualAnotacao)
            .values(
                usuario_id=usuario_id,
                uid=uid,
                caminho=item.caminho,
                titulo=item.nome[:500],
                manual=item.manual[:100],
                fingerprint=fingerprint,
                **valores,
            )
            .on_conflict_do_update(
                index_elements=["usuario_id", "uid"],
                set_=valores,
                where=ManualAnotacao.caminho == item.caminho,
            )
        )
    for uid, (pagina, dados) in mudadas_validas.items():
        await db.execute(
            update(ManualAnotacao)
            .where(*do_documento, ManualAnotacao.uid == uid)
            .values(pagina=pagina, dados=dados, updated_at=agora)
        )
    if apagadas:
        await db.execute(
            delete(ManualAnotacao).where(*do_documento, ManualAnotacao.uid.in_(apagadas))
        )
    # Quem mexeu nas anotações já viu o aviso de revisão nova: passam todas a valer para ela.
    if fingerprint:
        await db.execute(
            update(ManualAnotacao).where(*do_documento).values(fingerprint=fingerprint)
        )
    return await db.scalar(select(func.count()).select_from(ManualAnotacao).where(*do_documento))


async def apagar_anotacoes(db: AsyncSession, usuario_id: uuid.UUID, caminho: str) -> None:
    await db.execute(
        delete(ManualAnotacao).where(
            ManualAnotacao.usuario_id == usuario_id, ManualAnotacao.caminho == caminho
        )
    )


async def listar_anotacoes(db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID) -> list[Item]:
    """Um item por documento anotado, do mais recente ao mais antigo."""
    mais_nova = func.max(ManualAnotacao.updated_at)
    linhas = (
        await db.execute(
            select(
                ManualAnotacao.caminho,
                func.max(ManualAnotacao.titulo).label("titulo"),
                func.max(ManualAnotacao.manual).label("manual"),
                func.count().label("n"),
                mais_nova.label("em"),
            )
            .where(ManualAnotacao.usuario_id == usuario_id)
            .group_by(ManualAnotacao.caminho)
            .order_by(mais_nova.desc())
        )
    ).all()
    atuais = await _situacao(ac, (("doc", x.caminho) for x in linhas))
    return [
        _atual_ou_guardado(
            atuais, "doc", x, f"{_plural(x.n, 'anotação', 'anotações')} · {quando(x.em)}"
        )
        for x in linhas
    ]


async def exportar_anotacoes(db: AsyncSession, usuario_id: uuid.UUID) -> dict:
    documentos: dict[str, dict] = {}
    for x in await db.scalars(
        select(ManualAnotacao)
        .where(ManualAnotacao.usuario_id == usuario_id)
        .order_by(ManualAnotacao.caminho, ManualAnotacao.pagina)
    ):
        em = _utc(x.updated_at).isoformat()
        d = documentos.setdefault(
            x.caminho,
            {
                "versao": 1,
                "fingerprint": x.fingerprint or None,
                "titulo": x.titulo,
                "manual": x.manual,
                "em": em,
                "editores": [],
            },
        )
        d["em"] = max(d["em"], em)
        d["editores"].append(json.loads(x.dados))
    return {"formato": FORMATO_ANOTACOES, "versao": 1, "anotacoes": documentos}


def _data_do_arquivo(texto: object) -> datetime:
    """Quando as anotações foram guardadas; sem data legível, valem como as mais antigas."""
    try:
        return _utc(datetime.fromisoformat(str(texto)))
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)


async def importar_anotacoes(
    db: AsyncSession, ac: Acervo, usuario_id: uuid.UUID, conteudo: bytes
) -> dict:
    """Traz as anotações exportadas daqui ou do programa manuais-a29.

    Documento já anotado fica com a versão mais recente das duas: nunca mistura.
    """
    try:
        dados = json.loads(conteudo.decode("utf-8-sig"))
        if dados["formato"] != FORMATO_ANOTACOES:
            raise ValueError
        pedidos = {
            caminho: (v, [_texto_da_anotacao(e) for e in v["editores"]])
            for caminho, v in dados["anotacoes"].items()
            if v["editores"]
        }
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as erro:
        raise _recusar("Arquivo não reconhecido.") from erro
    if len(pedidos) > MAX_IMPORTACAO:
        raise _recusar("O arquivo tem documentos demais.")
    atuais = await _situacao(ac, (("doc", c) for c in pedidos))
    guardadas = dict(
        (
            await db.execute(
                select(ManualAnotacao.caminho, func.max(ManualAnotacao.updated_at))
                .where(ManualAnotacao.usuario_id == usuario_id)
                .group_by(ManualAnotacao.caminho)
            )
        ).all()
    )
    novos = trocados = mantidos = fora = 0
    for caminho, (valor, editores) in pedidos.items():
        item = atuais.get(("doc", caminho))
        if item is None:
            fora += 1
            continue
        em = _data_do_arquivo(valor.get("em"))
        if item.caminho not in guardadas:
            novos += 1
        elif em > _utc(guardadas[item.caminho]):
            trocados += 1
            await apagar_anotacoes(db, usuario_id, item.caminho)
        else:
            mantidos += 1
            continue
        db.add_all(
            ManualAnotacao(
                usuario_id=usuario_id,
                uid=uuid.uuid4().hex,
                caminho=item.caminho,
                titulo=item.nome[:500],
                manual=item.manual[:100],
                pagina=pagina,
                dados=texto,
                fingerprint=str(valor.get("fingerprint") or "")[:100],
                updated_at=max(em, datetime(2000, 1, 1, tzinfo=timezone.utc)),
            )
            for pagina, texto in editores
        )
        await db.flush()
        guardadas[item.caminho] = em
    partes = [
        _plural(novos, "documento anotado importado", "documentos anotados importados")
        if novos
        else "Nenhum documento novo"
    ]
    if trocados:
        partes.append(
            _plural(trocados, "trocado pela versão mais recente", "trocados pela versão mais recente")
        )
    if mantidos:
        partes.append(_plural(mantidos, "mantido como estava", "mantidos como estavam"))
    if fora:
        partes.append(_plural(fora, "não está no acervo", "não estão no acervo"))
    return {"importados": novos + trocados, "mensagem": "; ".join(partes) + ".", "fora": []}
