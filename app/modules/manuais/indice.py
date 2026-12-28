"""O índice — index/catalog.db, um cache descartável derivado de data/ (03-ARQUITETURA §4).

Aqui ficam o esquema, a conexão e as consultas de leitura usadas pelas telas. Quem escreve
é a varredura (varredura.py). Nenhum PDF é guardado no índice (RN-01, NF-07).
"""

from __future__ import annotations

import re
import shutil
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .catalogo import Revisao, sigla
from .config import CATEGORIA_OUTROS, Categoria, Categorias

ARQUIVO = "catalog.db"
VERSAO_ESQUEMA = "3"  # 2: links.pagina_pedida e links.por_caixa (M2) · 3: texto para a busca (M3)
# Manual sintético dos PDFs soltos na raiz de data/ (E-05). O til não aparece em nome de
# manual da Embraer, e a URL /manual/~avulsos fica legível.
PASTA_AVULSOS = "~avulsos"
DESCRICAO_AVULSOS = "Documentos avulsos"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS meta (chave TEXT PRIMARY KEY, valor TEXT);

CREATE TABLE IF NOT EXISTS manuais (
    id            INTEGER PRIMARY KEY,
    pasta         TEXT NOT NULL UNIQUE,
    tipo          TEXT NOT NULL,
    part_number   TEXT,
    descricao     TEXT,
    categoria     INTEGER,
    colecao       TEXT NOT NULL,
    rev_rotulo    TEXT,
    rev_data      TEXT,
    rev_data_aprox INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS capitulos (
    id         INTEGER PRIMARY KEY,
    manual_id  INTEGER NOT NULL REFERENCES manuais(id),
    caminho    TEXT NOT NULL,
    rotulo     TEXT,
    ordem      INTEGER,
    UNIQUE (manual_id, caminho)
);

CREATE TABLE IF NOT EXISTS documentos (
    id           INTEGER PRIMARY KEY,
    manual_id    INTEGER NOT NULL REFERENCES manuais(id),
    capitulo_id  INTEGER REFERENCES capitulos(id),
    caminho      TEXT NOT NULL UNIQUE,
    caminho_min  TEXT NOT NULL,
    titulo       TEXT NOT NULL,
    codigo       TEXT,
    ordem        INTEGER,
    bytes        INTEGER,
    mtime        REAL,
    md5_declarado TEXT,
    revisao      TEXT,
    rev_temporaria INTEGER DEFAULT 0,
    indexado     INTEGER DEFAULT 0,
    paginas      INTEGER,
    md5          TEXT,
    tem_texto    INTEGER DEFAULT 1,
    erro         TEXT
);
-- Não é UNIQUE: num disco que diferencia maiúsculas, dois arquivos podem diferir só na caixa.
CREATE INDEX IF NOT EXISTS documentos_min ON documentos (caminho_min);
CREATE INDEX IF NOT EXISTS documentos_capitulo ON documentos (capitulo_id, ordem);

CREATE TABLE IF NOT EXISTS paginas (
    id            INTEGER PRIMARY KEY,
    documento_id  INTEGER NOT NULL REFERENCES documentos(id),
    numero        INTEGER NOT NULL,
    texto         TEXT
);
CREATE INDEX IF NOT EXISTS paginas_documento ON paginas (documento_id);
CREATE VIRTUAL TABLE IF NOT EXISTS paginas_fts USING fts5(
    texto, content='paginas', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
CREATE VIRTUAL TABLE IF NOT EXISTS documentos_fts USING fts5(
    titulo, codigo, arquivo, content='', contentless_delete=1,
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TABLE IF NOT EXISTS links (
    id             INTEGER PRIMARY KEY,
    origem_id      INTEGER NOT NULL REFERENCES documentos(id),
    origem_pagina  INTEGER NOT NULL,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    alvo_caminho   TEXT NOT NULL,         -- RN-12 passos 1-4; '' se inválido
    alvo_id        INTEGER REFERENCES documentos(id),
    destino_nome   TEXT,
    pagina_pedida  INTEGER,               -- GoToR com número de página (0 = primeira)
    alvo_pagina    INTEGER,
    resolucao      TEXT NOT NULL,         -- exato | normalizado | prefixo | pagina |
                                          -- primeira_pagina | ausente | pendente
    por_caixa      INTEGER DEFAULT 0      -- 1 = arquivo achado só ignorando maiúsculas
);
CREATE INDEX IF NOT EXISTS links_origem ON links (origem_id, origem_pagina);
CREATE INDEX IF NOT EXISTS links_alvo   ON links (alvo_id);

CREATE TABLE IF NOT EXISTS destinos (
    documento_id  INTEGER NOT NULL REFERENCES documentos(id),
    nome          TEXT NOT NULL,
    nome_real     TEXT,
    pagina        INTEGER NOT NULL,
    resolucao     TEXT NOT NULL,
    PRIMARY KEY (documento_id, nome)
);

CREATE TABLE IF NOT EXISTS varreduras (
    id INTEGER PRIMARY KEY, inicio TEXT, fim_catalogo TEXT, fim_indice TEXT,
    novos INTEGER, alterados INTEGER, removidos INTEGER, erros INTEGER
);
"""


class ErroDeIndice(Exception):
    """Configuração que impede usar o índice; a mensagem é mostrada ao usuário."""


class IndiceDanificado(Exception):
    """O arquivo do índice está corrompido. Verificar o acervo o refaz."""


def danificado(erro: Exception) -> bool:
    """O SQLite avisa arquivo corrompido com `DatabaseError`; as filhas dela, como
    `OperationalError` (índice ocupado), são outra coisa."""
    return type(erro) is sqlite3.DatabaseError


def conectar(index: Path) -> sqlite3.Connection:
    con = sqlite3.connect(index / ARQUIVO, timeout=30, check_same_thread=False)
    try:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode = WAL")
        con.execute("PRAGMA synchronous = NORMAL")
    except BaseException:
        con.close()  # no Windows, um arquivo aberto não pode ser refeito
        raise
    return con


def _meta_do_indice_inteiro(index: Path) -> dict[str, str]:
    """A tabela `meta`, ou vazio se o arquivo estiver danificado."""
    try:
        con = conectar(index)
    except sqlite3.DatabaseError as erro:
        if danificado(erro):
            return {}
        raise
    try:
        if con.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
            return {}
        return dict(con.execute("SELECT chave, valor FROM meta").fetchall())
    except sqlite3.DatabaseError as erro:
        if danificado(erro) or "no such table" in str(erro):
            return {}
        raise
    finally:
        con.close()


def conferir_lugar(index: Path, data: Path) -> None:
    index, data = Path(index).resolve(), Path(data).resolve()
    if index == data or data in index.parents:
        raise ErroDeIndice(f"O índice ({index}) não pode ficar dentro do acervo ({data}).")


def preparar(index: Path, data: Path) -> None:
    """Cria o índice, ou o refaz do zero se for de outra pasta de acervo, de outro esquema
    ou se estiver danificado.

    O índice é descartável (RN-09): apagá-lo nunca perde nada.
    """
    index, data = Path(index).resolve(), Path(data).resolve()
    conferir_lugar(index, data)
    index.mkdir(parents=True, exist_ok=True)
    if (index / ARQUIVO).exists():
        meta = _meta_do_indice_inteiro(index)
        if meta.get("data") != str(data) or meta.get("esquema") != VERSAO_ESQUEMA:
            for sufixo in ("", "-wal", "-shm"):
                (index / (ARQUIVO + sufixo)).unlink(missing_ok=True)
    con = conectar(index)
    try:
        with con:
            con.executescript(ESQUEMA)
            con.executemany(
                "INSERT OR REPLACE INTO meta (chave, valor) VALUES (?, ?)",
                [("data", str(data)), ("esquema", VERSAO_ESQUEMA)],
            )
    finally:
        con.close()


def apagar(index: Path) -> None:
    """Remove a pasta do índice inteira (usado em teste e por quem quer refazer tudo)."""
    shutil.rmtree(index, ignore_errors=True)


# ----------------------------------------------------------------------------- leitura


@dataclass(frozen=True)
class Manual:
    id: int
    pasta: str
    tipo: str
    descricao: str
    categoria: Categoria
    colecao: str
    revisao: Revisao

    @property
    def sigla(self) -> str:
        return "" if self.pasta == PASTA_AVULSOS else sigla(self.tipo)

    @property
    def nome_curto(self) -> str:
        """O que aparece na trilha: a sigla, ou a descrição se não houver sigla."""
        return self.sigla or self.descricao


def _manual(linha: sqlite3.Row, categorias: Categorias) -> Manual:
    catid = linha["categoria"]
    categoria = (
        categorias.por_catid.get(str(catid))
        if catid is not None
        else Categoria("?", CATEGORIA_OUTROS, 999, linha["colecao"])
    ) or Categoria("?", CATEGORIA_OUTROS, 999, linha["colecao"])
    return Manual(
        linha["id"],
        linha["pasta"],
        linha["tipo"],
        linha["descricao"] or linha["pasta"],
        categoria,
        linha["colecao"],
        Revisao(linha["rev_rotulo"] or "", linha["rev_data"] or "", bool(linha["rev_data_aprox"])),
    )


def contagem_por_colecao(con: sqlite3.Connection) -> dict[str, int]:
    return dict(con.execute("SELECT colecao, COUNT(*) FROM manuais GROUP BY colecao").fetchall())


def manuais(
    con: sqlite3.Connection, categorias: Categorias, colecao: str | None = None
) -> list[Manual]:
    """Manuais na ordem da página inicial: categoria (ordem de categorias.toml), sigla, pasta."""
    sql = "SELECT * FROM manuais" + (" WHERE colecao = ?" if colecao else "")
    lista = [_manual(r, categorias) for r in con.execute(sql, (colecao,) if colecao else ())]
    return sorted(lista, key=lambda m: (m.categoria.ordem, m.pasta == PASTA_AVULSOS, m.pasta))


def manual(con: sqlite3.Connection, categorias: Categorias, pasta: str) -> Manual | None:
    """Pela pasta; se não houver com essa caixa, ignorando maiúsculas (quem chama redireciona)."""
    linha = con.execute("SELECT * FROM manuais WHERE pasta = ?", (pasta,)).fetchone()
    if linha is None:
        linha = con.execute(
            "SELECT * FROM manuais WHERE lower(pasta) = lower(?) ORDER BY pasta", (pasta,)
        ).fetchone()
    return _manual(linha, categorias) if linha else None


@dataclass(frozen=True)
class Capitulo:
    id: int
    caminho: str  # dentro do manual: CHAPTER_75 | CMM_3187/020_CMM
    rotulo: str
    documentos: int = 0  # PDFs no capítulo e abaixo dele

    @property
    def nome_pasta(self) -> str:
        return self.caminho.rsplit("/", 1)[-1]


def _contagem_abaixo(con: sqlite3.Connection, manual_id: int) -> dict[str, int]:
    """Documentos por capítulo, somando os subcapítulos."""
    contagem: dict[str, int] = {}
    for caminho, n in con.execute(
        "SELECT c.caminho, COUNT(d.id) FROM capitulos c JOIN documentos d ON d.capitulo_id = c.id "
        "WHERE c.manual_id = ? GROUP BY c.id",
        (manual_id,),
    ):
        partes = caminho.split("/")
        for i in range(1, len(partes) + 1):
            chave = "/".join(partes[:i])
            contagem[chave] = contagem.get(chave, 0) + n
    return contagem


def capitulos(con: sqlite3.Connection, manual_id: int, pai: str | None = None) -> list[Capitulo]:
    """Capítulos filhos de `pai` (None = primeiro nível), na ordem da RN-05."""
    contagem = _contagem_abaixo(con, manual_id)
    nivel = 0 if pai is None else pai.count("/") + 1
    lista = []
    for r in con.execute(
        "SELECT id, caminho, rotulo FROM capitulos WHERE manual_id = ? ORDER BY ordem",
        (manual_id,),
    ):
        c = r["caminho"]
        if c.count("/") != nivel or (pai is not None and not c.startswith(pai + "/")):
            continue
        lista.append(Capitulo(r["id"], c, r["rotulo"] or c, contagem.get(c, 0)))
    return lista


def capitulo(con: sqlite3.Connection, manual_id: int, caminho: str) -> Capitulo | None:
    linha = con.execute(
        "SELECT id, caminho, rotulo FROM capitulos WHERE manual_id = ? AND caminho = ?",
        (manual_id, caminho),
    ).fetchone()
    if linha is None:
        linha = con.execute(
            "SELECT id, caminho, rotulo FROM capitulos WHERE manual_id = ? "
            "AND lower(caminho) = lower(?) ORDER BY caminho",
            (manual_id, caminho),
        ).fetchone()
    if linha is None:
        return None
    return Capitulo(linha["id"], linha["caminho"], linha["rotulo"] or linha["caminho"])


def capitulos_do_ata(
    con: sqlite3.Connection, categorias: Categorias, ata: str
) -> list[tuple[Manual, Capitulo]]:
    """O capítulo `ata` de cada manual que o tem, na ordem da página inicial."""
    achados = []
    # CHAPTER_34 na maioria; 040_FISEC_CHAPTER_34 no FIM
    da_pasta = re.compile(rf"(^|_)CHAPTER_{re.escape(ata)}$", re.IGNORECASE)
    com_ata = {
        r["manual_id"]
        for r in con.execute("SELECT manual_id, caminho FROM capitulos")
        if da_pasta.search(r["caminho"])
    }
    for m in manuais(con, categorias):
        if m.id in com_ata:
            achados += [
                (m, c) for c in capitulos(con, m.id) if c.documentos and da_pasta.search(c.caminho)
            ]
    return achados


def trilha_do_capitulo(con: sqlite3.Connection, manual_id: int, caminho: str) -> list[Capitulo]:
    """Os capítulos do primeiro nível até `caminho`, para a trilha."""
    partes = caminho.split("/")
    trilha = []
    for i in range(1, len(partes) + 1):
        c = capitulo(con, manual_id, "/".join(partes[:i]))
        if c is not None:
            trilha.append(c)
    return trilha


@dataclass(frozen=True)
class Documento:
    id: int
    caminho: str  # relativo a data/, com a caixa real
    titulo: str
    codigo: str | None
    revisao: str | None
    rev_temporaria: bool
    manual_id: int
    capitulo_id: int | None
    erro: str | None = None

    @property
    def nome(self) -> str:
        return self.caminho.rsplit("/", 1)[-1]


def _documento(r: sqlite3.Row) -> Documento:
    return Documento(
        r["id"],
        r["caminho"],
        r["titulo"],
        r["codigo"],
        r["revisao"],
        bool(r["rev_temporaria"]),
        r["manual_id"],
        r["capitulo_id"],
        r["erro"],
    )


def documentos(con: sqlite3.Connection, manual_id: int, capitulo_id: int | None) -> list[Documento]:
    if capitulo_id is None:
        linhas = con.execute(
            "SELECT * FROM documentos WHERE manual_id = ? AND capitulo_id IS NULL ORDER BY ordem",
            (manual_id,),
        )
    else:
        linhas = con.execute(
            "SELECT * FROM documentos WHERE capitulo_id = ? ORDER BY ordem", (capitulo_id,)
        )
    return [_documento(r) for r in linhas]


def documento(con: sqlite3.Connection, caminho: str) -> Documento | None:
    linha = con.execute("SELECT * FROM documentos WHERE caminho = ?", (caminho,)).fetchone()
    return _documento(linha) if linha else None


def manual_por_id(con: sqlite3.Connection, categorias: Categorias, id_: int) -> Manual | None:
    linha = con.execute("SELECT * FROM manuais WHERE id = ?", (id_,)).fetchone()
    return _manual(linha, categorias) if linha else None


def totais(con: sqlite3.Connection) -> dict[str, int]:
    um = con.execute(
        "SELECT (SELECT COUNT(*) FROM manuais), (SELECT COUNT(*) FROM documentos), "
        "(SELECT COUNT(*) FROM capitulos)"
    ).fetchone()
    return {"manuais": um[0], "documentos": um[1], "capitulos": um[2]}


def contagens(con: sqlite3.Connection) -> dict[str, int]:
    """Totais do índice — os números do CA-12, do relatório e de /api/status (M3)."""
    um = con.execute(
        """SELECT
             (SELECT COUNT(*) FROM manuais),
             (SELECT COUNT(*) FROM documentos),
             (SELECT COALESCE(SUM(paginas), 0) FROM documentos),
             (SELECT COUNT(*) FROM documentos WHERE indexado = 0),
             (SELECT COUNT(*) FROM documentos WHERE erro IS NOT NULL),
             (SELECT COUNT(*) FROM documentos WHERE md5 IS NOT NULL
                AND md5_declarado IS NOT NULL AND md5 <> md5_declarado),
             (SELECT COUNT(*) FROM links),
             (SELECT COUNT(*) FROM links WHERE resolucao = 'ausente'),
             (SELECT COUNT(*) FROM links WHERE resolucao = 'primeira_pagina'),
             (SELECT COUNT(*) FROM links WHERE por_caixa = 1),
             (SELECT COUNT(*) FROM links WHERE resolucao = 'pendente'),
             (SELECT COUNT(*) FROM destinos)"""
    ).fetchone()
    chaves = (
        "manuais",
        "documentos",
        "paginas",
        "a_indexar",
        "documentos_com_erro",
        "hash_divergente",
        "links",
        "links_arquivo_ausente",
        "destinos_nao_encontrados",
        "links_por_caixa",
        "links_pendentes",
        "destinos",
    )
    return dict(zip(chaves, um, strict=True))


def com_codigo(
    con: sqlite3.Connection, codigo: str, manual_id: int | None, limite: int = 20
) -> list[Documento]:
    """Documentos cujo código começa por `codigo` (F-33): primeiro no manual indicado."""
    for filtro, args in (
        ("AND manual_id = ?", (manual_id,)) if manual_id is not None else ("AND 0", ()),
        ("", ()),
    ):
        linhas = con.execute(
            f"SELECT * FROM documentos WHERE (codigo = ? OR codigo LIKE ? || '-%') {filtro} "
            "ORDER BY caminho LIMIT ?",
            (codigo, codigo, *args, limite),
        ).fetchall()
        if linhas:
            return [_documento(r) for r in linhas]
    return []


# ----------------------------------------------------------------------------- referências (F-35)


def _paginas(texto: str | None) -> list[int]:
    return sorted({int(p) for p in texto.split(",")}) if texto else []


def citado_por(con: sqlite3.Connection, documento_id: int, pagina: int | None = None) -> list[dict]:
    """Quem aponta para o documento (F-35), um item por documento de origem.

    Com `pagina`, só os links que chegam naquela página. A lista só está completa ao fim da
    etapa 2 da varredura (03-ARQUITETURA §1).
    """
    filtro, args = ("AND l.alvo_pagina = ?", (pagina,)) if pagina else ("", ())
    linhas = con.execute(
        f"""SELECT o.caminho, o.titulo, m.pasta, m.tipo, COUNT(*) AS vezes,
                   group_concat(DISTINCT l.origem_pagina) AS paginas
            FROM links l
            JOIN documentos o ON o.id = l.origem_id
            JOIN manuais m ON m.id = o.manual_id
            WHERE l.alvo_id = ? AND l.origem_id <> l.alvo_id {filtro}
            GROUP BY l.origem_id
            ORDER BY m.pasta, o.caminho""",
        (documento_id, *args),
    ).fetchall()
    return [
        {
            "origem": r["caminho"],
            "origem_titulo": r["titulo"],
            "manual": r["pasta"],
            "sigla": "" if r["pasta"] == PASTA_AVULSOS else sigla(r["tipo"]),
            "vezes": r["vezes"],
            "paginas": _paginas(r["paginas"]),
        }
        for r in linhas
    ]


def cita(con: sqlite3.Connection, documento_id: int) -> list[dict]:
    """Para onde o documento aponta, um item por documento de destino (F-35).

    Links para o próprio documento ficam de fora (são navegação interna); links para arquivo
    ausente vêm com `existe = False`, agrupados pelo caminho escrito no link.
    """
    linhas = con.execute(
        """SELECT COALESCE(a.caminho, l.alvo_caminho) AS alvo, a.titulo, m.pasta, m.tipo,
                  l.alvo_id IS NOT NULL AS existe, COUNT(*) AS vezes,
                  group_concat(DISTINCT l.origem_pagina) AS paginas,
                  MIN(l.alvo_pagina) AS alvo_pagina
           FROM links l
           LEFT JOIN documentos a ON a.id = l.alvo_id
           LEFT JOIN manuais m ON m.id = a.manual_id
           WHERE l.origem_id = ? AND (l.alvo_id IS NULL OR l.alvo_id <> l.origem_id)
           GROUP BY l.alvo_id, CASE WHEN l.alvo_id IS NULL THEN l.alvo_caminho END
           ORDER BY existe DESC, m.pasta, alvo""",
        (documento_id,),
    ).fetchall()
    return [
        {
            "alvo": r["alvo"],
            "alvo_titulo": r["titulo"] or (r["alvo"] or "").rsplit("/", 1)[-1],
            "manual": r["pasta"] or "",
            "sigla": sigla(r["tipo"]) if r["tipo"] and r["pasta"] != PASTA_AVULSOS else "",
            "existe": bool(r["existe"]),
            "vezes": r["vezes"],
            "paginas": _paginas(r["paginas"]),
            "alvo_pagina": r["alvo_pagina"],
        }
        for r in linhas
    ]


def links_da_pagina(con: sqlite3.Connection, documento_id: int, pagina: int) -> list[dict]:
    """Os links de saída de uma página, um a um, com a área clicável (§4, plano B)."""
    linhas = con.execute(
        """SELECT l.origem_pagina, l.x0, l.y0, l.x1, l.y1, l.alvo_caminho, a.caminho AS alvo,
                  a.titulo, l.alvo_pagina, l.resolucao
           FROM links l LEFT JOIN documentos a ON a.id = l.alvo_id
           WHERE l.origem_id = ? AND l.origem_pagina = ? ORDER BY l.id""",
        (documento_id, pagina),
    ).fetchall()
    return [
        {
            "pagina": r["origem_pagina"],
            "area": [r["x0"], r["y0"], r["x1"], r["y1"]],
            "alvo": r["alvo"] or r["alvo_caminho"],
            "alvo_titulo": r["titulo"],
            "alvo_pagina": r["alvo_pagina"],
            "resolucao": r["resolucao"],
        }
        for r in linhas
    ]


def links_completos(con: sqlite3.Connection) -> bool:
    """O índice de links cobre o acervo inteiro: nada a ler e nada a resolver."""
    um = con.execute(
        "SELECT (SELECT COUNT(*) FROM documentos WHERE indexado = 0), "
        "(SELECT COUNT(*) FROM meta WHERE chave = 'links_pendentes')"
    ).fetchone()
    return um[0] == 0 and um[1] == 0


# ----------------------------------------------------------------------------- F-05


@dataclass(frozen=True)
class SituacaoDeRevisao:
    """Uma linha do painel de revisões (F-05, §3.6): o manual e o que mudou na revisão vigente,
    pelos selos de cada documento (RN-11)."""

    manual: Manual
    documentos: int
    novos: int
    revisados: int
    temporarias: int

    @property
    def alterados(self) -> int:
        return self.novos + self.revisados


def revisoes(
    con: sqlite3.Connection, categorias: Categorias, colecao: str | None = None
) -> list[SituacaoDeRevisao]:
    """Todos os manuais, na ordem da página inicial, com as contagens de selos."""
    contagem = {
        r[0]: r[1:]
        for r in con.execute(
            "SELECT manual_id, COUNT(*), COALESCE(SUM(revisao = 'N'), 0), "
            "COALESCE(SUM(revisao = 'R'), 0), COALESCE(SUM(rev_temporaria = 1), 0) "
            "FROM documentos GROUP BY manual_id"
        )
    }
    return [
        SituacaoDeRevisao(m, *contagem.get(m.id, (0, 0, 0, 0)))
        for m in manuais(con, categorias, colecao)
    ]


SELOS_DO_PAINEL = {
    "novo": "d.revisao = 'N'",
    "revisado": "d.revisao = 'R'",
    "temporaria": "d.rev_temporaria = 1",
}


def alterados(
    con: sqlite3.Connection, manual_id: int, selo: str | None = None
) -> list[tuple[Capitulo | None, list[Documento]]]:
    """Documentos novos, revisados ou em revisão temporária do manual, por capítulo, na ordem
    da RN-05. `selo`: só um dos três (chave de SELOS_DO_PAINEL); None = os três."""
    condicao = SELOS_DO_PAINEL.get(selo or "", " OR ".join(SELOS_DO_PAINEL.values()))
    linhas = con.execute(
        "SELECT d.*, c.id AS cap_id, c.caminho AS cap_caminho, c.rotulo AS cap_rotulo "
        "FROM documentos d LEFT JOIN capitulos c ON c.id = d.capitulo_id "
        f"WHERE d.manual_id = ? AND ({condicao}) "
        "ORDER BY c.ordem IS NOT NULL, c.ordem, d.ordem",
        (manual_id,),
    ).fetchall()
    grupos: list[tuple[Capitulo | None, list[Documento]]] = []
    for r in linhas:
        cap = (
            Capitulo(r["cap_id"], r["cap_caminho"], r["cap_rotulo"] or r["cap_caminho"])
            if r["cap_id"] is not None
            else None
        )
        if not grupos or (grupos[-1][0] and grupos[-1][0].id) != (cap and cap.id):
            grupos.append((cap, []))
        grupos[-1][1].append(_documento(r))
    return grupos
