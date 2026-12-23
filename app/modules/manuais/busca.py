"""Busca no acervo — RN-10, F-40 a F-42, E-06, E-07, E-21 (04-ESPECIFICACAO §3.4 e §4).

Dois blocos:
- **Documentos** (F-41): título, código e nome do arquivo casam (`documentos_fts`, preenchida
  na etapa 1 da varredura — funciona logo depois da partida);
- **No texto** (F-40): ocorrências por página (`paginas_fts`, preenchida na etapa 2), com
  trecho e termo marcado.

A consulta digitada nunca chega crua ao FTS5: `converter` monta uma expressão em que todo
termo vai entre aspas, de modo que operadores, parênteses, aspas abertas e asteriscos não
têm efeito (E-06). Consulta que não sobra nada → resultado vazio, nunca erro.
"""

from __future__ import annotations

import html
import re
import sqlite3
import time
import urllib.parse
from dataclasses import dataclass, field

# Limites contra consulta exagerada (E-06): o resto é ignorado.
MAX_CARACTERES = 200
MAX_TERMOS = 12
# Palavra com menos letras que isto não ganha prefixo: "do*" casaria com milhares de termos e
# deixaria a busca lenta sem ajudar quem procura.
MIN_PREFIXO = 3
TRECHO_PALAVRAS = 30  # RN-10: trecho de ~30 palavras
# Contagem de ocorrências: acima disto mostra "mais de N" (contar tudo custaria caro).
MAX_CONTAGEM = 1000

# Pedaço que o indexador considera uma palavra (unicode61: letras e dígitos; "_" separa).
_PALAVRA = re.compile(r"[^\W_]+")
_ASPAS = re.compile(r'"([^"]*)"')
# Código: letras/dígitos ligados por hífen, ponto ou barra (75-30-00, MS21042-3, 1.2/3).
_LIGADOS = re.compile(r"[-./]")
_INICIO_MARCA, _FIM_MARCA = "\x02", "\x03"


@dataclass(frozen=True)
class Consulta:
    """Uma consulta já convertida."""

    texto: str  # como digitada (aparada)
    fts: str | None  # expressão FTS5 segura; None = nada a buscar
    destaque: str  # o que o visualizador destaca no PDF (#search=)
    frase: bool  # destacar como frase única (#phrase=true)


def _frase(pedacos: list[str], prefixo: bool = False) -> str:
    termo = '"' + " ".join(pedacos) + '"'
    return termo + "*" if prefixo else termo


def converter(texto: str) -> Consulta:
    """RN-10: consulta digitada → expressão FTS5 segura.

    - palavras soltas → cada uma com prefixo (`sangri*`), unidas por E;
    - trecho entre aspas → frase exata;
    - sequência com hífen, ponto ou barra (`75-30-00`) → frase exata dos seus pedaços;
    - qualquer outro sinal é descartado (o FTS nunca vê um operador vindo do usuário).
    """
    texto = (texto or "").strip()[:MAX_CARACTERES]
    termos: list[str] = []
    destaques: list[str] = []
    frases = 0

    def acrescentar_frase(trecho: str) -> None:
        nonlocal frases
        pedacos = _PALAVRA.findall(trecho)
        if pedacos:
            termos.append(_frase(pedacos))
            destaques.append(trecho.strip())
            frases += 1

    resto = []
    posicao = 0
    for m in _ASPAS.finditer(texto):
        resto.append(texto[posicao : m.start()])
        acrescentar_frase(m.group(1))
        posicao = m.end()
    resto.append(texto[posicao:].replace('"', " "))  # aspas abertas: ignoradas (E-06)

    for bloco in " ".join(resto).split():
        pedacos = _PALAVRA.findall(bloco)
        if not pedacos:
            continue
        nucleo = bloco.strip("-./,;:()[]{}!?'*+^~<>=|\\")
        if len(pedacos) > 1 and _LIGADOS.search(nucleo):
            acrescentar_frase(nucleo)  # código: frase exata dos pedaços
            continue
        for p in pedacos:
            termos.append(_frase([p], prefixo=len(p) >= MIN_PREFIXO))
            destaques.append(p)

    termos = termos[:MAX_TERMOS]
    if not termos:
        return Consulta(texto, None, "", False)
    frase = frases == 1 and len(termos) == 1
    destaque = destaques[0] if frase else " ".join(destaques[:MAX_TERMOS])
    return Consulta(texto, " ".join(termos), destaque, frase)


@dataclass
class Filtros:
    colecao: str | None = None
    manual: str | None = None  # pasta do manual
    capitulo: str | None = None  # caminho do capítulo dentro do manual (e os de baixo)
    categoria: int | None = None

    def sql(self) -> tuple[str, list]:
        partes, args = [], []
        if self.colecao:
            partes.append("m.colecao = ?")
            args.append(self.colecao)
        if self.manual:
            partes.append("m.pasta = ?")
            args.append(self.manual)
        if self.capitulo:
            partes.append("(c.caminho = ? OR c.caminho LIKE ? || '/%')")
            args += [self.capitulo, self.capitulo]
        if self.categoria is not None:
            partes.append("m.categoria = ?")
            args.append(self.categoria)
        return "".join(" AND " + p for p in partes), args


@dataclass
class Ocorrencia:
    caminho: str
    titulo: str
    manual: str  # pasta
    manual_tipo: str
    colecao: str
    capitulo: str | None
    pagina: int | None = None
    trecho_html: str = ""  # já escapado, com <mark>


@dataclass
class Resultado:
    consulta: Consulta
    documentos: list[Ocorrencia] = field(default_factory=list)
    total_documentos: int = 0
    paginas: list[Ocorrencia] = field(default_factory=list)
    total_paginas: int = 0
    ms: int = 0
    # E-21: documentos ainda não lidos pela etapa 2 (a busca no texto não os vê)
    a_indexar: int = 0
    total_acervo: int = 0

    @property
    def parcial(self) -> bool:
        return self.a_indexar > 0


def trecho_html(bruto: str) -> str:
    """Trecho do FTS (com marcas internas) → HTML escapado, com o termo em <mark>."""
    return (
        html.escape(bruto, quote=False)
        .replace(_INICIO_MARCA, "<mark>")
        .replace(_FIM_MARCA, "</mark>")
    )


_BASE = """
    FROM {fts} f
    JOIN {tabela}
    JOIN documentos d ON d.id = {doc_id}
    JOIN manuais m ON m.id = d.manual_id
    LEFT JOIN capitulos c ON c.id = d.capitulo_id
    WHERE {fts} MATCH ? AND {liga} {filtros}
"""


def _contar(con: sqlite3.Connection, sql_base: str, args: list) -> int:
    return con.execute(
        f"SELECT COUNT(*) FROM (SELECT 1 {sql_base} LIMIT {MAX_CONTAGEM + 1})", args
    ).fetchone()[0]


def buscar_documentos(
    con: sqlite3.Connection, c: Consulta, filtros: Filtros, limite: int = 20, inicio: int = 0
) -> tuple[list[Ocorrencia], int]:
    if not c.fts:
        return [], 0
    onde, args = filtros.sql()
    base = _BASE.format(
        fts="documentos_fts", tabela="(SELECT 1)", doc_id="f.rowid", liga="1", filtros=onde
    )
    args = [c.fts, *args]
    # Código pesa mais que título, que pesa mais que o nome do arquivo (F-41).
    linhas = con.execute(
        "SELECT d.caminho, d.titulo, m.pasta, m.tipo, m.colecao, c.rotulo "
        f"{base} ORDER BY bm25(documentos_fts, 2.0, 5.0, 1.0), d.caminho LIMIT ? OFFSET ?",
        [*args, limite, inicio],
    ).fetchall()
    lista = [Ocorrencia(r[0], r[1], r[2], r[3], r[4], r[5]) for r in linhas]
    return lista, _contar(con, base, args)


def buscar_paginas(
    con: sqlite3.Connection, c: Consulta, filtros: Filtros, limite: int = 20, inicio: int = 0
) -> tuple[list[Ocorrencia], int]:
    if not c.fts:
        return [], 0
    onde, args = filtros.sql()
    base = _BASE.format(
        fts="paginas_fts",
        tabela="paginas p",
        doc_id="p.documento_id",
        liga="p.id = f.rowid",
        filtros=onde,
    )
    args = [c.fts, *args]
    linhas = con.execute(
        "SELECT d.caminho, d.titulo, m.pasta, m.tipo, m.colecao, c.rotulo, p.numero, "
        f"snippet(paginas_fts, 0, '{_INICIO_MARCA}', '{_FIM_MARCA}', '…', {TRECHO_PALAVRAS}) "
        f"{base} ORDER BY f.rank LIMIT ? OFFSET ?",
        [*args, limite, inicio],
    ).fetchall()
    lista = [
        Ocorrencia(r[0], r[1], r[2], r[3], r[4], r[5], r[6], trecho_html(r[7])) for r in linhas
    ]
    return lista, _contar(con, base, args)


def buscar(
    con: sqlite3.Connection,
    texto: str,
    filtros: Filtros | None = None,
    *,
    limite: int = 20,
    inicio: int = 0,
    blocos: tuple[str, ...] = ("documentos", "paginas"),
) -> Resultado:
    """Os dois blocos da busca, com filtros e paginação. Nunca levanta erro de sintaxe (E-06)."""
    t0 = time.perf_counter()
    c = converter(texto)
    filtros = filtros or Filtros()
    res = Resultado(c)
    limite = max(1, min(limite, 100))
    inicio = max(0, inicio)
    try:
        if "documentos" in blocos:
            res.documentos, res.total_documentos = buscar_documentos(
                con, c, filtros, limite, inicio
            )
        if "paginas" in blocos:
            res.paginas, res.total_paginas = buscar_paginas(con, c, filtros, limite, inicio)
    except sqlite3.OperationalError:
        # A conversão já impede erro de sintaxe; isto é a última rede (E-06): sem resultado.
        res.documentos, res.paginas, res.total_documentos, res.total_paginas = [], [], 0, 0
    res.a_indexar, res.total_acervo = con.execute(
        "SELECT COALESCE(SUM(indexado = 0), 0), COUNT(*) FROM documentos"
    ).fetchone()
    res.ms = round((time.perf_counter() - t0) * 1000)
    return res


def fragmento(c: Consulta, pagina: int | None) -> str:
    """'#page=3&search=sangria%20compressor' — F-17: abre na página com o termo destacado."""
    partes = []
    if pagina:
        partes.append(f"page={pagina}")
    if c.destaque:
        partes.append("search=" + urllib.parse.quote(c.destaque, safe=""))
        if c.frase:
            partes.append("phrase=true")
    return "#" + "&".join(partes) if partes else ""
