"""Varredura de data/ — RN-01, RN-09, F-50 (03-ARQUITETURA §6).

Etapa 1, catálogo: lista os arquivos sem abrir PDF, compara cada um com o índice pela chave
(caminho, mtime, bytes), relê o arquivo auxiliar só do que é novo ou mudou, tira do índice o
que sumiu, e recalcula manuais e capítulos (são poucos e baratos). Ao fim dela, a navegação
reflete a pasta. Os documentos novos ou alterados ficam marcados com `indexado = 0`.

Etapa 2, índice, em segundo plano: abre só os PDFs marcados — em processos paralelos —, tira
deles páginas, MD5 e links de saída (extracao.py) e compara o MD5 com o declarado (RN-14).
Depois de qualquer mudança, resolve todos os links do acervo contra o catálogo completo (um
arquivo novo pode consertar links de outros), preenche a tabela `destinos` e grava o
relatório (relatorio.py). O texto de cada página vai para `paginas` / `paginas_fts`, que a
busca consulta (RN-10); título, código e nome do arquivo vão para `documentos_fts` já na etapa
1, de modo que a busca por documento funciona antes de a etapa 2 terminar (E-21).

O sistema nunca cria, altera ou apaga nada em data/: aqui só há leitura de diretório e de
arquivo auxiliar. Duas varreduras nunca rodam ao mesmo tempo (E-15).
"""

from __future__ import annotations

import collections
import datetime as dt
import logging
import multiprocessing
import os
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path

from . import catalogo, extracao, indice, links
from .config import Categorias

log = logging.getLogger("manuais")
# meta.links_pendentes = "1": o catálogo mudou e os links ainda não foram resolvidos de novo.
# Fica no índice para sobreviver a um programa fechado no meio da etapa 2.
META_LINKS_PENDENTES = "links_pendentes"

# Pastas da raiz de data/ que não são manual.
NAO_E_MANUAL = {catalogo.PASTA_VERSION}


@dataclass
class Arquivo:
    caminho: str  # relativo a data/, com a caixa real
    mtime: float
    bytes: int


@dataclass
class ManualEncontrado:
    pasta: str
    pdfs: list[Arquivo] = field(default_factory=list)
    pastas: set[str] = field(default_factory=set)  # capítulos: caminhos dentro do manual
    erro: str | None = None


@dataclass
class Resultado:
    """O que a etapa 1 encontrou e mudou."""

    inicio: str = ""
    fim_catalogo: str = ""
    segundos: float = 0.0
    manuais: int = 0
    documentos: int = 0
    novos: int = 0
    alterados: int = 0
    removidos: int = 0
    erros: list[str] = field(default_factory=list)
    manuais_novos: list[str] = field(default_factory=list)
    manuais_removidos: list[str] = field(default_factory=list)
    revisoes_mudadas: list[tuple[str, str, str]] = field(
        default_factory=list
    )  # pasta, antes, agora
    a_indexar: int = 0

    def resumo(self) -> str:
        texto = (
            f"Catálogo: {self.manuais} manuais, {self.documentos} documentos "
            f"({self.novos} novos, {self.alterados} alterados, {self.removidos} removidos) "
            f"em {self.segundos:.1f} s"
        )
        if self.erros:
            texto += f" — {len(self.erros)} erro(s) de leitura"
        return texto


def _agora() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _oculto(nome: str) -> bool:
    return nome.startswith(".")  # .DS_Store, ._ARQUIVO.PDF (AppleDouble), .montando-*


def _e_pdf(nome: str) -> bool:
    return nome.lower().endswith(".pdf") and not _oculto(nome)


def _percorrer_manual(data: Path, pasta: str) -> ManualEncontrado:
    """Todos os PDFs de um manual, em qualquer profundidade, sem abrir nenhum (RN-01)."""
    achado = ManualEncontrado(pasta)
    pendentes = [pasta]
    while pendentes:
        rel = pendentes.pop()
        try:
            with os.scandir(data / rel) as it:
                entradas = list(it)
        except OSError as erro:
            achado.erro = f"{rel}: {erro.strerror or erro}"
            continue
        for e in entradas:
            if _oculto(e.name):
                continue
            caminho = f"{rel}/{e.name}"
            try:
                if e.is_dir(follow_symlinks=False):
                    pendentes.append(caminho)
                elif _e_pdf(e.name) and e.is_file():
                    st = e.stat()
                    achado.pdfs.append(Arquivo(caminho, st.st_mtime, st.st_size))
            except OSError as erro:
                achado.erro = f"{caminho}: {erro.strerror or erro}"
    # Capítulo é toda pasta intermediária que leva a algum PDF (RN-01): pastas sem PDF
    # embaixo (o índice Lucene do legado, por exemplo) não aparecem.
    for pdf in achado.pdfs:
        partes = pdf.caminho.split("/")[1:-1]
        for i in range(1, len(partes) + 1):
            achado.pastas.add("/".join(partes[:i]))
    return achado


def descobrir(data: Path) -> tuple[list[ManualEncontrado], list[str]]:
    """Manuais (primeiro nível de data/) e erros de leitura. PDFs soltos → avulsos (E-05)."""
    manuais: list[ManualEncontrado] = []
    avulsos = ManualEncontrado(indice.PASTA_AVULSOS)
    erros: list[str] = []
    try:
        with os.scandir(data) as it:
            entradas = sorted(it, key=lambda e: e.name)
    except OSError as erro:
        return [], [f"{data}: {erro.strerror or erro}"]
    for e in entradas:
        if _oculto(e.name) or e.name in NAO_E_MANUAL:
            continue
        try:
            if e.is_dir():
                m = _percorrer_manual(data, e.name)
                if m.erro:
                    erros.append(m.erro)
                if m.pdfs or m.erro:  # pasta sem PDF não é manual
                    manuais.append(m)
            elif _e_pdf(e.name) and e.is_file():
                st = e.stat()
                avulsos.pdfs.append(Arquivo(e.name, st.st_mtime, st.st_size))
        except OSError as erro:
            erros.append(f"{e.name}: {erro.strerror or erro}")
    if avulsos.pdfs:
        manuais.append(avulsos)
    return manuais, erros


# ----------------------------------------------------------------------------- etapa 1


def _rotulo_revisao(rotulo: str | None, data_iso: str | None) -> str:
    return " · ".join(x for x in (rotulo, catalogo.data_br(data_iso)) if x)


def _gravar_manual(
    con: sqlite3.Connection,
    data: Path,
    m: ManualEncontrado,
    raiz: catalogo.Raiz,
    categorias: Categorias,
) -> int:
    if m.pasta == indice.PASTA_AVULSOS:
        tipo, pn, descricao = m.pasta, None, indice.DESCRICAO_AVULSOS
        categoria = categorias.de("", None)
        rev = catalogo.Revisao("", "")
    else:
        tipo, pn = catalogo.tipo_e_pn(m.pasta)
        descricao = raiz.descricao(m.pasta)
        categoria = raiz.categoria(m.pasta, categorias)
        recente = max((p.mtime for p in m.pdfs), default=None)
        rev = catalogo.revisao_do_manual(data, m.pasta, recente)
    catid = int(categoria.catid) if categoria.catid.isdigit() else None
    con.execute(
        """INSERT INTO manuais (pasta, tipo, part_number, descricao, categoria, colecao,
                                rev_rotulo, rev_data, rev_data_aprox)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (pasta) DO UPDATE SET
               tipo = excluded.tipo, part_number = excluded.part_number,
               descricao = excluded.descricao, categoria = excluded.categoria,
               colecao = excluded.colecao, rev_rotulo = excluded.rev_rotulo,
               rev_data = excluded.rev_data, rev_data_aprox = excluded.rev_data_aprox""",
        (m.pasta, tipo, pn, descricao, catid, categoria.colecao, rev.rotulo, rev.data, rev.aprox),
    )
    return con.execute("SELECT id FROM manuais WHERE pasta = ?", (m.pasta,)).fetchone()[0]


def _gravar_capitulos(
    con: sqlite3.Connection, data: Path, m: ManualEncontrado, manual_id: int
) -> dict[str, int]:
    nomes = catalogo.nomes_dos_capitulos(data / m.pasta) if m.pasta != indice.PASTA_AVULSOS else {}
    ordenados = sorted(
        m.pastas, key=lambda c: tuple(catalogo.ordem_da_pasta(p) for p in c.split("/"))
    )
    for ordem, caminho in enumerate(ordenados):
        rotulo = nomes.get(caminho) or caminho.rsplit("/", 1)[-1]
        con.execute(
            """INSERT INTO capitulos (manual_id, caminho, rotulo, ordem) VALUES (?, ?, ?, ?)
               ON CONFLICT (manual_id, caminho) DO UPDATE SET
                   rotulo = excluded.rotulo, ordem = excluded.ordem""",
            (manual_id, caminho, rotulo, ordem),
        )
    ids = dict(con.execute("SELECT caminho, id FROM capitulos WHERE manual_id = ?", (manual_id,)))
    sobrando = [i for c, i in ids.items() if c not in m.pastas]
    con.executemany("DELETE FROM capitulos WHERE id = ?", [(i,) for i in sobrando])
    return {c: i for c, i in ids.items() if c in m.pastas}


def _limpar_extraido(con: sqlite3.Connection, ids: list[int]) -> None:
    """Páginas, links e destinos extraídos (etapa 2) de documentos que mudaram ou sumiram."""
    for lote in range(0, len(ids), 500):
        parte = ids[lote : lote + 500]
        marcas = ",".join("?" * len(parte))
        con.execute(
            "INSERT INTO paginas_fts (paginas_fts, rowid, texto) "
            f"SELECT 'delete', id, texto FROM paginas WHERE documento_id IN ({marcas})",
            parte,
        )
        con.execute(f"DELETE FROM paginas WHERE documento_id IN ({marcas})", parte)
        con.execute(f"DELETE FROM documentos_fts WHERE rowid IN ({marcas})", parte)
        con.execute(f"DELETE FROM links WHERE origem_id IN ({marcas})", parte)
        con.execute(f"DELETE FROM destinos WHERE documento_id IN ({marcas})", parte)


def _indexar_titulo(con: sqlite3.Connection, id_: int, caminho: str, titulo: str, codigo) -> None:
    """Bloco "Documentos" da busca (F-41): título, código e nome do arquivo."""
    con.execute("DELETE FROM documentos_fts WHERE rowid = ?", (id_,))
    con.execute(
        "INSERT INTO documentos_fts (rowid, titulo, codigo, arquivo) VALUES (?, ?, ?, ?)",
        (id_, titulo, codigo or "", caminho.rsplit("/", 1)[-1]),
    )


def remover_documentos(con: sqlite3.Connection, ids: list[int]) -> None:
    """Tira documentos do índice com tudo o que deriva deles, na transação de quem chama."""
    _limpar_extraido(con, ids)
    for lote in range(0, len(ids), 500):
        parte = ids[lote : lote + 500]
        marcas = ",".join("?" * len(parte))
        con.execute(
            f"UPDATE links SET alvo_id = NULL, resolucao = 'ausente' WHERE alvo_id IN ({marcas})",
            parte,
        )
        con.execute(f"DELETE FROM documentos WHERE id IN ({marcas})", parte)


def _pasta_do_manual(caminho: str) -> str:
    return caminho.split("/", 1)[0] if "/" in caminho else indice.PASTA_AVULSOS


def _catalogo(con: sqlite3.Connection, data: Path, categorias: Categorias) -> Resultado:
    t0 = time.perf_counter()
    res = Resultado(inicio=_agora())
    encontrados, res.erros = descobrir(data)
    raiz = catalogo.Raiz.ler(data)

    antes_manuais = {
        r["pasta"]: (r["id"], _rotulo_revisao(r["rev_rotulo"], r["rev_data"]))
        for r in con.execute("SELECT id, pasta, rev_rotulo, rev_data FROM manuais")
    }
    antes_docs = {
        r[0]: (r[1], r[2], r[3])
        for r in con.execute("SELECT caminho, id, mtime, bytes FROM documentos")
    }
    vistos: set[str] = set()
    pastas_com_erro: set[str] = set()

    with con:  # uma transação: quem lê o índice nunca vê o catálogo pela metade
        for m in encontrados:
            if m.erro:
                pastas_com_erro.add(m.pasta)
            manual_id = _gravar_manual(con, data, m, raiz, categorias)
            capitulos = _gravar_capitulos(con, data, m, manual_id)
            if m.pasta not in antes_manuais:
                res.manuais_novos.append(m.pasta)
            else:
                agora = con.execute(
                    "SELECT rev_rotulo, rev_data FROM manuais WHERE id = ?", (manual_id,)
                ).fetchone()
                depois = _rotulo_revisao(agora[0], agora[1])
                if depois != antes_manuais[m.pasta][1]:
                    res.revisoes_mudadas.append((m.pasta, antes_manuais[m.pasta][1], depois))

            por_capitulo: dict[str | None, list[Arquivo]] = {}
            for pdf in m.pdfs:
                partes = pdf.caminho.split("/")
                cap = "/".join(partes[1:-1]) if len(partes) > 2 else None
                por_capitulo.setdefault(cap, []).append(pdf)

            for cap, pdfs in por_capitulo.items():
                pdfs.sort(key=lambda p: catalogo.ordem_do_documento(p.caminho.rsplit("/", 1)[-1]))
                capitulo_id = capitulos.get(cap) if cap else None
                for ordem, pdf in enumerate(pdfs):
                    vistos.add(pdf.caminho)
                    anterior = antes_docs.get(pdf.caminho)
                    if anterior and (anterior[1], anterior[2]) == (pdf.mtime, pdf.bytes):
                        con.execute(  # igual → só a posição pode ter mudado
                            "UPDATE documentos SET manual_id = ?, capitulo_id = ?, ordem = ? "
                            "WHERE id = ?",
                            (manual_id, capitulo_id, ordem, anterior[0]),
                        )
                        continue
                    caminho_disco = data.joinpath(*pdf.caminho.split("/"))
                    aux = catalogo.ler_auxiliar(caminho_disco)
                    titulo = catalogo.titulo(caminho_disco, aux)
                    valores = (
                        manual_id,
                        capitulo_id,
                        pdf.caminho,
                        pdf.caminho.lower(),
                        titulo,
                        catalogo.codigo(caminho_disco.name, titulo),
                        ordem,
                        pdf.bytes,
                        pdf.mtime,
                        aux.md5_declarado,
                        aux.revisao,
                        int(aux.rev_temporaria),
                    )
                    if anterior:
                        res.alterados += 1
                        # o conteúdo mudou: o que a etapa 2 extraiu dele não vale mais
                        _limpar_extraido(con, [anterior[0]])
                        con.execute(
                            """UPDATE documentos SET manual_id = ?, capitulo_id = ?, caminho = ?,
                                   caminho_min = ?, titulo = ?, codigo = ?, ordem = ?, bytes = ?,
                                   mtime = ?, md5_declarado = ?, revisao = ?, rev_temporaria = ?,
                                   indexado = 0, paginas = NULL, md5 = NULL, tem_texto = 1,
                                   erro = NULL
                               WHERE id = ?""",
                            (*valores, anterior[0]),
                        )
                        id_ = anterior[0]
                    else:
                        res.novos += 1
                        id_ = con.execute(
                            """INSERT INTO documentos (manual_id, capitulo_id, caminho,
                                   caminho_min, titulo, codigo, ordem, bytes, mtime,
                                   md5_declarado, revisao, rev_temporaria)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            valores,
                        ).lastrowid
                    _indexar_titulo(con, id_, pdf.caminho, valores[4], valores[5])

        # Sumiu → sai do índice. Manual que não se conseguiu ler inteiro não perde documento.
        sumiram = [
            (caminho, v[0])
            for caminho, v in antes_docs.items()
            if caminho not in vistos and _pasta_do_manual(caminho) not in pastas_com_erro
        ]
        remover_documentos(con, [i for _, i in sumiram])
        res.removidos = len(sumiram)

        presentes = {m.pasta for m in encontrados}
        for pasta, (id_, _rev) in antes_manuais.items():
            if pasta not in presentes:
                restantes = [
                    r[0]
                    for r in con.execute("SELECT id FROM documentos WHERE manual_id = ?", (id_,))
                ]
                remover_documentos(con, restantes)
                con.execute("DELETE FROM capitulos WHERE manual_id = ?", (id_,))
                con.execute("DELETE FROM manuais WHERE id = ?", (id_,))
                res.manuais_removidos.append(pasta)

        if res.novos or res.alterados or res.removidos:
            con.execute(
                "INSERT OR REPLACE INTO meta (chave, valor) VALUES (?, '1')",
                (META_LINKS_PENDENTES,),
            )
        res.fim_catalogo = _agora()
        con.execute(
            "INSERT INTO varreduras (inicio, fim_catalogo, novos, alterados, removidos, erros) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (res.inicio, res.fim_catalogo, res.novos, res.alterados, res.removidos, len(res.erros)),
        )

    tot = indice.totais(con)
    res.manuais, res.documentos = tot["manuais"], tot["documentos"]
    res.a_indexar = con.execute("SELECT COUNT(*) FROM documentos WHERE indexado = 0").fetchone()[0]
    res.segundos = time.perf_counter() - t0
    return res


# ----------------------------------------------------------------------------- etapa 2


@dataclass
class Andamento:
    """Onde a varredura está — para a tela de status e a faixa de andamento (§3.1, §3.7)."""

    estado: str = "ociosa"  # catalogo | indice | links | ociosa
    a_indexar: int = 0
    indexados: int = 0
    inicio: str = ""
    fim_indice: str = ""


@dataclass
class ResultadoIndice:
    indexados: int = 0
    erros: list[tuple[str, str]] = field(default_factory=list)  # (caminho, erro) — E-02
    hash_divergente: list[str] = field(default_factory=list)  # RN-14
    links_resolvidos: bool = False
    interrompida: bool = False
    segundos: float = 0.0

    def resumo(self) -> str:
        texto = f"Índice: {self.indexados} documento(s) lido(s) em {self.segundos:.1f} s"
        if self.erros:
            texto += f" — {len(self.erros)} com erro"
        if self.hash_divergente:
            texto += f" — {len(self.hash_divergente)} com MD5 divergente"
        if self.interrompida:
            texto += " — interrompida (continua na próxima partida)"
        return texto


_andamentos: dict[Path, Andamento] = {}


def andamento(index: Path) -> Andamento:
    with _trava_das_travas:
        return _andamentos.setdefault(Path(index).resolve(), Andamento())


# Abaixo disto, abrir processos custa mais do que ler os PDFs aqui mesmo.
_MINIMO_PARA_PROCESSOS = 40
_LOTE_DE_GRAVACAO = 50


def _extrair_todos(
    caminhos: list[str], processos: int, parar: threading.Event
) -> Iterator[tuple[int, extracao.Extraido]]:
    """(posição, resultado) de cada PDF, na ordem em que ficam prontos. Para quando pedido."""
    if processos <= 1 or len(caminhos) < _MINIMO_PARA_PROCESSOS:
        for i, c in enumerate(caminhos):
            if parar.is_set():
                return
            yield i, extracao.extrair(c)
        return
    # "spawn": um processo novo e limpo, seguro com os fios do servidor (e o padrão no macOS
    # e no Windows). A janela limitada deixa interromper sem esperar o lote inteiro.
    contexto = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=processos, mp_context=contexto) as pool:
        # Cada resultado é entregue assim que fica pronto, sem esperar os anteriores: o
        # resultado de um PDF grande (texto de mil páginas, dezenas de milhares de links)
        # não fica parado na memória atrás de um mais lento (NF-01).
        andando: dict[Future, int] = {}
        proximos = iter(enumerate(caminhos))

        def encher() -> None:
            while len(andando) < processos * 2:
                try:
                    i, c = next(proximos)
                except StopIteration:
                    return
                andando[pool.submit(extracao.extrair, c)] = i

        encher()
        while andando:
            if parar.is_set():
                for futuro in andando:
                    futuro.cancel()
                return
            prontos, _ = wait(andando, timeout=0.5, return_when=FIRST_COMPLETED)
            for futuro in prontos:
                i = andando.pop(futuro)
                yield i, futuro.result()
            encher()


def _gravar_extraido(
    con: sqlite3.Connection, id_: int, caminho: str, ext: extracao.Extraido
) -> None:
    con.execute("DELETE FROM links WHERE origem_id = ?", (id_,))
    con.execute(
        "INSERT INTO paginas_fts (paginas_fts, rowid, texto) "
        "SELECT 'delete', id, texto FROM paginas WHERE documento_id = ?",
        (id_,),
    )
    con.execute("DELETE FROM paginas WHERE documento_id = ?", (id_,))
    # Só as páginas com texto: as em branco não têm o que achar (E-01).
    con.executemany(
        "INSERT INTO paginas (documento_id, numero, texto) VALUES (?, ?, ?)",
        [(id_, n, t) for n, t in enumerate(ext.textos, start=1) if t],
    )
    con.execute(
        "INSERT INTO paginas_fts (rowid, texto) "
        "SELECT id, texto FROM paginas WHERE documento_id = ?",
        (id_,),
    )
    tem_texto = 1 if any(ext.textos) else 0
    con.execute(
        "UPDATE documentos SET indexado = 1, paginas = ?, md5 = ?, erro = ?, tem_texto = ? "
        "WHERE id = ?",
        (ext.paginas, ext.md5, ext.erro, tem_texto if ext.erro is None else 0, id_),
    )
    alvos: dict[str, str] = {}  # cada arquivo escrito no PDF é resolvido uma vez só

    def alvo_de(arquivo: str) -> str:
        if arquivo not in alvos:
            alvos[arquivo] = links.caminho_do_alvo(caminho, arquivo)[0] or ""  # RN-12, 1 a 4
        return alvos[arquivo]

    # gerador, não lista: um PDF pode ter dezenas de milhares de links (NF-01)
    linhas = (
        (id_, lk.pagina, *lk.area, alvo_de(lk.arquivo), lk.destino, lk.pagina_alvo, "pendente")
        for lk in ext.links
    )
    con.executemany(
        "INSERT INTO links (origem_id, origem_pagina, x0, y0, x1, y1, alvo_caminho, "
        "destino_nome, pagina_pedida, resolucao) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        linhas,
    )


def _ler_documentos(
    con: sqlite3.Connection,
    data: Path,
    processos: int,
    parar: threading.Event,
    and_: Andamento,
    res: ResultadoIndice,
) -> None:
    pendentes = con.execute(
        "SELECT id, caminho, md5_declarado FROM documentos WHERE indexado = 0 ORDER BY id"
    ).fetchall()
    and_.a_indexar, and_.indexados = len(pendentes), 0
    if not pendentes:
        return
    caminhos = [str(data.joinpath(*r["caminho"].split("/"))) for r in pendentes]
    lote = 0
    con.execute("BEGIN")
    try:
        for i, ext in _extrair_todos(caminhos, processos, parar):
            r = pendentes[i]
            _gravar_extraido(con, r["id"], r["caminho"], ext)
            if ext.erro:
                res.erros.append((r["caminho"], ext.erro))
            res.indexados += 1
            and_.indexados += 1
            lote += 1
            if lote >= _LOTE_DE_GRAVACAO:  # transações curtas: quem lê nunca espera muito
                con.execute("COMMIT")
                con.execute("BEGIN")
                lote = 0
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    res.interrompida = parar.is_set() and and_.indexados < and_.a_indexar
    if res.indexados:
        con.execute(
            "INSERT OR REPLACE INTO meta (chave, valor) VALUES (?, '1')", (META_LINKS_PENDENTES,)
        )
        con.commit()


def _resolver_links(con: sqlite3.Connection, data: Path, parar: threading.Event) -> bool:
    """RN-12 e RN-13 para todos os links do índice, contra o catálogo completo.

    Os ~375 mil links nunca passam pela memória do Python (NF-01): aqui só se resolvem os
    caminhos de destino distintos e os pares (documento, nome de destino) distintos — alguns
    milhares —, e a gravação é feita pelo próprio SQLite, com UPDATE … FROM sobre duas
    tabelas temporárias. Devolve False se foi interrompida antes de gravar (os links
    continuam marcados como pendentes).
    """
    exatos: dict[str, int] = {}
    por_minuscula: dict[str, int] = {}
    for id_, caminho in con.execute("SELECT id, caminho FROM documentos ORDER BY caminho"):
        exatos[caminho] = id_
        por_minuscula.setdefault(caminho.lower(), id_)
    caminho_de = {v: c for c, v in exatos.items()}

    # RN-12, passos 5 e 6: cada caminho de destino distinto → documento (e se só pela caixa)
    alvos: list[tuple[str, int, int]] = []
    for (alvo,) in con.execute("SELECT DISTINCT alvo_caminho FROM links WHERE alvo_caminho <> ''"):
        if alvo in exatos:
            alvos.append((alvo, exatos[alvo], 0))
        elif alvo.lower() in por_minuscula:
            alvos.append((alvo, por_minuscula[alvo.lower()], 1))
    alvo_id_de = {a: i for a, i, _ in alvos}

    # RN-13: os nomes pedidos a cada documento, lidos de uma vez do PDF de destino
    por_documento: dict[int, set[str]] = collections.defaultdict(set)
    for alvo, nome in con.execute(
        "SELECT DISTINCT alvo_caminho, destino_nome FROM links "
        "WHERE destino_nome IS NOT NULL AND destino_nome <> '' AND alvo_caminho <> ''"
    ):
        if alvo in alvo_id_de:
            por_documento[alvo_id_de[alvo]].add(nome)
    destinos: list[tuple] = []
    for alvo_id, nomes in por_documento.items():
        if parar.is_set():
            return False
        arquivo = data.joinpath(*caminho_de[alvo_id].split("/"))
        try:
            achados = links.resolver_em_lote(arquivo, sorted(nomes))
        except Exception:  # destino ilegível (E-02): abre na página 1, com aviso
            achados = {n: links.Destino(1, "primeira_pagina") for n in nomes}
        for nome, d in achados.items():
            destinos.append((alvo_id, nome, d.nome_real, d.pagina, d.resolucao))
    if parar.is_set():
        return False

    with con:
        # a conexão da etapa 2 está em modo autocommit: sem isto cada UPDATE iria sozinho e
        # quem lê o índice veria os links pela metade
        con.execute("BEGIN")
        con.execute("DROP TABLE IF EXISTS temp.alvo_map")
        con.execute("DROP TABLE IF EXISTS temp.destino_map")
        con.execute(
            "CREATE TEMP TABLE alvo_map (alvo_caminho TEXT PRIMARY KEY, alvo_id INTEGER, "
            "por_caixa INTEGER) WITHOUT ROWID"
        )
        con.executemany("INSERT INTO temp.alvo_map VALUES (?, ?, ?)", alvos)
        con.execute(
            "CREATE TEMP TABLE destino_map (documento_id INTEGER, nome TEXT, nome_real TEXT, "
            "pagina INTEGER, resolucao TEXT, PRIMARY KEY (documento_id, nome)) WITHOUT ROWID"
        )
        con.executemany("INSERT INTO temp.destino_map VALUES (?, ?, ?, ?, ?)", destinos)
        # passo 6: arquivo ausente (ou caminho inválido)
        con.execute(
            "UPDATE links SET alvo_id = NULL, alvo_pagina = NULL, resolucao = 'ausente', "
            "por_caixa = 0 WHERE alvo_caminho NOT IN (SELECT alvo_caminho FROM temp.alvo_map)"
        )
        # arquivo achado; a página vem abaixo, conforme o tipo de link
        con.execute(
            "UPDATE links SET alvo_id = a.alvo_id, por_caixa = a.por_caixa "
            "FROM temp.alvo_map a WHERE links.alvo_caminho = a.alvo_caminho"
        )
        # destino nomeado (RN-13)
        con.execute(
            "UPDATE links SET alvo_pagina = d.pagina, resolucao = d.resolucao "
            "FROM temp.destino_map d WHERE links.alvo_id = d.documento_id "
            "AND links.destino_nome = d.nome"
        )
        # GoToR com número de página (o PDF conta de 0); sem destino nem página: página 1
        con.execute(
            "UPDATE links SET resolucao = 'pagina', alvo_pagina = CASE "
            "WHEN pagina_pedida IS NULL THEN 1 "
            "ELSE min(max(pagina_pedida + 1, 1), max(coalesce(d.paginas, 1), 1)) END "
            "FROM documentos d WHERE links.alvo_id = d.id "
            "AND (links.destino_nome IS NULL OR links.destino_nome = '')"
        )
        con.execute("DELETE FROM destinos")
        con.execute(
            "INSERT INTO destinos (documento_id, nome, nome_real, pagina, resolucao) "
            "SELECT documento_id, nome, nome_real, pagina, resolucao FROM temp.destino_map"
        )
        con.execute("DROP TABLE temp.alvo_map")
        con.execute("DROP TABLE temp.destino_map")
        con.execute("DELETE FROM meta WHERE chave = ?", (META_LINKS_PENDENTES,))
    return True


def _indice(
    con: sqlite3.Connection,
    data: Path,
    index: Path,
    processos: int,
    parar: threading.Event,
    catalogo_res: Resultado | None,
) -> ResultadoIndice:
    from . import relatorio

    t0 = time.perf_counter()
    res = ResultadoIndice()
    and_ = andamento(index)
    and_.estado, and_.inicio = "indice", _agora()
    try:
        _ler_documentos(con, data, processos, parar, and_, res)
        pendente = con.execute(
            "SELECT 1 FROM meta WHERE chave = ?", (META_LINKS_PENDENTES,)
        ).fetchone()
        if pendente and not parar.is_set():
            and_.estado = "links"
            res.links_resolvidos = _resolver_links(con, data, parar)
            res.interrompida = res.interrompida or not res.links_resolvidos
        res.hash_divergente = [
            r[0]
            for r in con.execute(
                "SELECT caminho FROM documentos WHERE md5 IS NOT NULL "
                "AND md5_declarado IS NOT NULL AND md5 <> md5_declarado ORDER BY caminho"
            )
        ]
        res.erros = [
            (r[0], r[1])
            for r in con.execute(
                "SELECT caminho, erro FROM documentos WHERE erro IS NOT NULL ORDER BY caminho"
            )
        ]
        res.segundos = time.perf_counter() - t0
        and_.fim_indice = _agora()
        with con:
            con.execute(
                "UPDATE varreduras SET fim_indice = ? WHERE id = (SELECT MAX(id) FROM varreduras)",
                (and_.fim_indice,),
            )
        if res.links_resolvidos or catalogo_res is not None and catalogo_res.manuais_novos:
            relatorio.gravar(con, data, index, catalogo_res, res)
    finally:
        and_.estado = "ociosa"
    return res


# ----------------------------------------------------------------------------- execução

_travas: dict[Path, threading.Lock] = {}
_trava_das_travas = threading.Lock()


def _trava(index: Path) -> threading.Lock:
    with _trava_das_travas:
        return _travas.setdefault(Path(index).resolve(), threading.Lock())


class VarreduraEmCurso(Exception):
    """Já há uma varredura rodando neste índice (E-15)."""


def _processos_padrao() -> int:
    return max(1, min(os.cpu_count() or 2, 8))


def varrer_catalogo(
    data: Path, index: Path, categorias: Categorias | None = None, *, esperar: float = 0
) -> Resultado:
    """Etapa 1 da varredura (RN-09). Levanta VarreduraEmCurso se outra estiver rodando e não
    terminar em `esperar` segundos (E-15)."""
    data, index = Path(data).resolve(), Path(index).resolve()
    trava = _trava(index)
    if not trava.acquire(timeout=esperar) if esperar > 0 else not trava.acquire(blocking=False):
        raise VarreduraEmCurso()
    try:
        return _etapa_catalogo(data, index, categorias)
    finally:
        andamento(index).estado = "ociosa"
        trava.release()


def _etapa_catalogo(data: Path, index: Path, categorias: Categorias | None) -> Resultado:
    """O corpo da etapa 1, para quem já tem a trava."""
    andamento(index).estado = "catalogo"
    indice.preparar(index, data)
    con = indice.conectar(index)
    try:
        return _catalogo(con, data, categorias or Categorias.carregar())
    finally:
        con.close()


def _etapa_indice(
    data: Path,
    index: Path,
    catalogo_res: Resultado | None,
    processos: int,
    parar: threading.Event,
) -> ResultadoIndice:
    """O corpo da etapa 2, para quem já tem a trava."""
    con = indice.conectar(index)
    con.isolation_level = None  # transações explícitas, em lotes
    try:
        return _indice(con, data, index, processos, parar, catalogo_res)
    finally:
        con.close()


def varrer_indice(
    data: Path,
    index: Path,
    *,
    catalogo_res: Resultado | None = None,
    processos: int | None = None,
    parar: threading.Event | None = None,
) -> ResultadoIndice:
    """Etapa 2 da varredura (RN-09, RN-14). Levanta VarreduraEmCurso se outra estiver rodando."""
    data, index = Path(data).resolve(), Path(index).resolve()
    trava = _trava(index)
    if not trava.acquire(blocking=False):
        raise VarreduraEmCurso()
    try:
        return _etapa_indice(
            data, index, catalogo_res, processos or _processos_padrao(), parar or threading.Event()
        )
    finally:
        trava.release()


def varrer(
    data: Path,
    index: Path,
    categorias: Categorias | None = None,
    *,
    processos: int | None = None,
) -> tuple[Resultado, ResultadoIndice]:
    """As duas etapas, uma depois da outra — `scripts.manuais.varrer` e os testes."""
    cat = varrer_catalogo(data, index, categorias)
    return cat, varrer_indice(data, index, catalogo_res=cat, processos=processos)


def indexar_em_fundo(
    data: Path,
    index: Path,
    catalogo_res: Resultado | None,
    parar: threading.Event,
    ao_terminar: Callable[[ResultadoIndice], None] | None = None,
) -> threading.Thread | None:
    """Etapa 2 num fio à parte: o sistema segue em uso enquanto ela roda (RN-09).

    A trava é pega aqui, antes do fio: quem consultar /api/status logo em seguida já vê a
    etapa 2 em curso, e um "Verificar acervo" nesse instante não começa outra varredura.
    Devolve None se já houver uma em curso.
    """
    data, index = Path(data).resolve(), Path(index).resolve()
    trava = _trava(index)
    if not trava.acquire(blocking=False):
        return None
    andamento(index).estado = "indice"

    def rodar() -> None:
        try:
            res = _etapa_indice(data, index, catalogo_res, _processos_padrao(), parar)
        except Exception:  # nunca derruba o programa; o próximo início tenta de novo
            andamento(index).estado = "ociosa"
            log.exception("falha na etapa 2 da varredura")
            return
        finally:
            trava.release()
        log.info(res.resumo())
        if ao_terminar:
            ao_terminar(res)

    fio = threading.Thread(target=rodar, name="varredura-indice", daemon=True)
    fio.start()
    return fio


def varrer_em_fundo(
    data: Path,
    index: Path,
    categorias: Categorias | None,
    parar: threading.Event,
    ao_catalogo: Callable[[Resultado], None] | None = None,
    ao_terminar: Callable[[ResultadoIndice], None] | None = None,
) -> threading.Thread | None:
    """As duas etapas num fio à parte — o botão "Verificar acervo" (F-51, POST /api/varrer).

    Devolve None, sem iniciar nada, se já houver uma varredura em curso neste índice (E-15).
    """
    data, index = Path(data).resolve(), Path(index).resolve()
    trava = _trava(index)
    if not trava.acquire(blocking=False):  # pega já: dois cliques seguidos não disparam duas
        return None
    andamento(index).estado = "catalogo"  # quem pediu já vê a varredura começando

    def rodar() -> None:
        try:
            varrer_com_trava(data, index, categorias, parar, ao_catalogo, ao_terminar)
        finally:
            trava.release()

    fio = threading.Thread(target=rodar, name="varredura", daemon=True)
    fio.start()
    return fio


def varrer_com_trava(
    data: Path,
    index: Path,
    categorias: Categorias | None,
    parar: threading.Event,
    ao_catalogo: Callable[[Resultado], None] | None = None,
    ao_terminar: Callable[[ResultadoIndice], None] | None = None,
) -> None:
    """As duas etapas em seguida, por quem JÁ tem a trava deste índice — e não a solta.

    Entre uma etapa e outra a trava continua presa e o estado nunca passa por "ociosa": quem
    acompanha /api/status não vê a varredura "terminar" no meio, e um "Verificar acervo" nesse
    instante não começa outra. Falhas ficam no registro; nunca derrubam o programa.
    """
    and_ = andamento(index)
    try:
        cat = _etapa_catalogo(data, index, categorias)
    except Exception:
        and_.estado = "ociosa"
        log.exception("falha na etapa 1 da varredura")
        return
    log.info(cat.resumo())
    and_.estado = "indice"
    if ao_catalogo:
        ao_catalogo(cat)
    try:
        res = _etapa_indice(data, index, cat, _processos_padrao(), parar)
    except Exception:
        and_.estado = "ociosa"
        log.exception("falha na etapa 2 da varredura")
        return
    log.info(res.resumo())
    if ao_terminar:
        ao_terminar(res)
