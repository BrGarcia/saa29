"""Consultas das telas e da API de manuais, sem nada de HTTP.

Navegar e buscar leem o índice, que a varredura mantém. Abrir um documento e seguir um link
leem direto do acervo: um PDF que ainda não está no índice abre do mesmo jeito.
"""

from __future__ import annotations

import re
import sqlite3
import unicodedata
import urllib.parse
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from . import busca, catalogo, extracao, falhas, indice, links
from .config import COLECOES, PREFIXO, Categorias, Impressao

# Links de uma página do PDF consultados por vez para mostrar o título do destino.
MAX_ITENS = 2000
MAX_SUGESTOES = 8

# Como cada tipo de entrada do índice de falhas do FIM aparece na tela.
TIPO_FALHA = {
    "manutencao": "Mensagem de manutenção",
    "cas": "Mensagem CAS",
    "observada": "Falha observada",
    "codigo": "Código de falha",
    "procedimento": "Procedimento do FIM",
}


# ----------------------------------------------------------------------------- textos


def url(caminho: str) -> str:
    """Caminho do acervo para usar em endereço: espaços e acentos vão codificados."""
    return urllib.parse.quote(caminho, safe="/")


def url_doc(caminho: str) -> str:
    return f"{PREFIXO}/doc/{url(caminho)}"


def url_manual(pasta: str, capitulo: str = "") -> str:
    return f"{PREFIXO}/manual/{url(pasta)}" + (f"/{url(capitulo)}" if capitulo else "")


def milhar(n: int | None) -> str:
    return f"{n or 0:,}".replace(",", ".")


def revisao(rev: catalogo.Revisao) -> str:
    """'TSN 17 · 17/06/2020'; data aproximada com '≈'."""
    data = ("≈ " if rev.aprox else "") + rev.data_br if rev.data else ""
    return " · ".join(x for x in (rev.rotulo, data) if x) or "revisão não informada"


def codigo_sugerido(caminho: str) -> str:
    """Código contido no nome do arquivo, para sugerir uma busca.

    'WM1647_76-12-51-01.PDF' → '76-12-51': os três primeiros grupos, que identificam o
    assunto (capítulo-seção-assunto); sem código, o nome do arquivo.
    """
    nome = caminho.rsplit("/", 1)[-1]
    m = re.search(r"(?<!\d)\d{2}-\d{2}(?:-\d{2})?(?!\d)", nome) or re.search(
        r"(?<!\d)\d{2}-\d{2}(?:-\d{2})?", nome
    )
    return m.group(0) if m else re.sub(r"\.pdf$", "", nome, flags=re.IGNORECASE)


def endereco_interno(endereco: str) -> str:
    """Endereço de uma tela de manuais, para abrir num dos lados; senão, a página inicial.

    Só caminho absoluto do próprio módulo: nada de esquema (javascript:, http:), de outro
    site, de caractere de controle, nem da própria tela lado a lado.
    """
    if (
        not re.match(rf"{PREFIXO}(?:[/?#]|$)", endereco)
        or "\\" in endereco
        or any(ord(c) < 32 or ord(c) == 127 for c in endereco)
        or re.match(rf"{PREFIXO}/lado(?:[/?#]|$)", endereco)
    ):
        return PREFIXO
    return endereco


def _sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c)
    )


# ----------------------------------------------------------------------------- acervo


@dataclass
class Acervo:
    """O acervo (PDFs) e o índice em uso, com o que se guarda em memória entre pedidos."""

    data: Path
    pasta_indice: Path
    categorias: Categorias
    impressao: Impressao
    _falhas: tuple[float, falhas.IndiceDeFalhas | None] | None = field(default=None, repr=False)

    @classmethod
    def abrir(cls, data: Path, pasta_indice: Path, impressao: Impressao | None = None) -> Acervo:
        return cls(
            Path(data).resolve(),
            Path(pasta_indice).resolve(),
            Categorias.carregar(),
            impressao or Impressao.carregar(),
        )

    @contextmanager
    def conexao(self) -> Iterator[sqlite3.Connection]:
        """O índice; antes da primeira varredura, um índice vazio que não é gravado."""
        con = None
        try:
            if (self.pasta_indice / indice.ARQUIVO).exists():
                con = indice.conectar(self.pasta_indice)
            else:
                con = sqlite3.connect(":memory:", check_same_thread=False)
                con.row_factory = sqlite3.Row
                con.executescript(indice.ESQUEMA)
            yield con
        except sqlite3.DatabaseError as erro:
            if indice.danificado(erro):
                raise indice.IndiceDanificado(str(erro)) from erro
            raise
        finally:
            if con is not None:
                con.close()

    def codigos_de_falha(self) -> falhas.IndiceDeFalhas | None:
        """Os códigos de falha do FIM, relidos só quando o arquivo muda; None sem ele."""
        try:
            mtime = (self.pasta_indice / falhas.ARQUIVO).stat().st_mtime
        except OSError:
            return None
        if self._falhas is None or self._falhas[0] != mtime:
            self._falhas = (mtime, falhas.IndiceDeFalhas.carregar(self.pasta_indice))
        return self._falhas[1]

    def localizar_pdf(self, caminho: str) -> str | None:
        """Caminho real do PDF pedido, com a caixa certa; None se não existe ou não é PDF.

        Nunca sai da pasta do acervo.
        """
        achado = links.localizar(self.data, caminho).caminho
        return achado if achado and achado.lower().endswith(".pdf") else None

    def arquivo(self, caminho: str) -> Path:
        return self.data.joinpath(*caminho.split("/"))

    def revisao_anterior(self, caminho: str) -> str:
        """'Revisão anterior: Rev. 10, 25/04/2016' se o documento não é da revisão em uso."""
        rev = catalogo.revisao_anterior(self.arquivo(caminho))
        return f"Revisão anterior: {rev}" if rev else ""


def andamento(con: sqlite3.Connection) -> dict | None:
    """Quantos documentos a busca no texto já vê; None quando vê todos."""
    pendentes, total = con.execute(
        "SELECT COALESCE(SUM(indexado = 0), 0), COUNT(*) FROM documentos"
    ).fetchone()
    return {"indexados": total - pendentes, "total": total} if pendentes else None


# ----------------------------------------------------------------------------- situação de itens


def situacao_de_documentos(ac: Acervo, caminhos: list[str]) -> dict[str, dict]:
    """Título, manual e revisão de cada documento pedido, ou que ele não existe."""
    resposta: dict[str, dict] = {}
    with ac.conexao() as con:
        for caminho in caminhos:
            achado = ac.localizar_pdf(caminho)
            if achado is None:
                resposta[caminho] = {"existe": False}
                continue
            d = indice.documento(con, achado)
            m = indice.manual_por_id(con, ac.categorias, d.manual_id) if d else None
            resposta[caminho] = {
                "existe": True,
                "caminho": achado,
                "url": url_doc(achado),
                "titulo": d.titulo if d else catalogo.titulo_pelo_nome(achado.rsplit("/", 1)[-1]),
                "manual": m.nome_curto if m else "",
                "revisao": ac.revisao_anterior(achado) or (revisao(m.revisao) if m else ""),
            }
    return resposta


def situacao_de_revisao(x: indice.SituacaoDeRevisao) -> dict:
    m = x.manual
    return {
        "pasta": m.pasta,
        "sigla": m.sigla,
        "descricao": m.descricao,
        "colecao": m.colecao,
        "categoria": m.categoria.nome,
        "revisao": revisao(m.revisao),
        "data": m.revisao.data or None,
        "data_aproximada": m.revisao.aprox,
        "documentos": x.documentos,
        "novos": x.novos,
        "revisados": x.revisados,
        "temporarias": x.temporarias,
        "url": f"{PREFIXO}/revisoes/{url(m.pasta)}",
    }


# ----------------------------------------------------------------------------- referências


def _cita_lendo_o_pdf(
    ac: Acervo, con: sqlite3.Connection, caminho: str, pagina: int | None
) -> list[dict]:
    """Saída de um documento que a varredura ainda não leu: direto do PDF, na hora.

    Só o arquivo de destino é resolvido; a página de destino fica para o clique.
    """
    ext = extracao.extrair(ac.arquivo(caminho))
    grupos: dict[str, dict] = {}
    resolvidos: dict[str, tuple[str, str | None]] = {}
    por_link = []
    for lk in ext.links:
        if pagina and lk.pagina != pagina:
            continue
        if lk.arquivo not in resolvidos:  # cada arquivo escrito no PDF, uma vez só
            escrito = links.caminho_do_alvo(caminho, lk.arquivo)[0] or ""
            resolvidos[lk.arquivo] = (
                escrito,
                links.localizar(ac.data, escrito).caminho if escrito else None,
            )
        escrito, achado = resolvidos[lk.arquivo]
        alvo = achado or escrito
        if achado == caminho:
            continue  # link para o próprio documento: navegação interna
        d = indice.documento(con, achado) if achado else None
        titulo = d.titulo if d else alvo.rsplit("/", 1)[-1]
        if pagina:
            por_link.append(
                {
                    "pagina": lk.pagina,
                    "area": list(lk.area),
                    "alvo": alvo,
                    "alvo_titulo": titulo if achado else None,
                    "alvo_pagina": None,
                    "resolucao": "pendente" if achado else "ausente",
                }
            )
            continue
        g = grupos.setdefault(
            alvo,
            {
                "alvo": alvo,
                "alvo_titulo": titulo,
                "existe": achado is not None,
                "manual": achado.split("/", 1)[0] if achado and "/" in achado else "",
                "sigla": "",
                "vezes": 0,
                "paginas": set(),
                "alvo_pagina": None,
            },
        )
        g["vezes"] += 1
        g["paginas"].add(lk.pagina)
    if pagina:
        return por_link
    for g in grupos.values():
        g["paginas"] = sorted(g["paginas"])
        m = indice.manual(con, ac.categorias, g["manual"]) if g["manual"] else None
        g["sigla"] = m.sigla if m else ""
    return sorted(grupos.values(), key=lambda g: (not g["existe"], g["manual"], g["alvo"]))


def referencias(ac: Acervo, caminho: str, pagina: int | None = None) -> dict:
    """Para onde o documento aponta e quem aponta para ele.

    Sem `pagina`, um item por documento (o painel de referências): um diagrama do WM tem
    56 mil links de saída, mas só ~130 documentos de destino. Com `pagina`, a saída vem link
    a link, com a área clicável. A saída vem do índice quando o documento já foi lido pela
    varredura, senão do próprio PDF; a entrada só existe no índice.
    """
    with ac.conexao() as con:
        d = indice.documento(con, caminho)
        completo = indice.links_completos(con)
        lido = d is not None and bool(
            con.execute("SELECT indexado = 1 FROM documentos WHERE id = ?", (d.id,)).fetchone()[0]
        )
        if lido:
            saida = indice.links_da_pagina(con, d.id, pagina) if pagina else indice.cita(con, d.id)
        else:
            try:
                saida = _cita_lendo_o_pdf(ac, con, caminho, pagina)
            except Exception:  # PDF com defeito não derruba o painel
                saida = []
        entrada = indice.citado_por(con, d.id, pagina) if d is not None else []
    return {
        "doc": caminho,
        "completo": completo and lido,
        "saida_do": "indice" if lido else "pdf",
        "saida": saida,
        "entrada": entrada,
    }


# ----------------------------------------------------------------------------- busca


def filtros(
    colecao: str | None, manual: str | None, capitulo: str | None, categoria: int | None
) -> busca.Filtros:
    return busca.Filtros(
        colecao if colecao in COLECOES else None,
        manual or None,
        (capitulo or "").strip("/") or None,
        categoria,
    )


def falhas_da_consulta(ac: Acervo, q: str) -> tuple[list[falhas.Achado], list[str]]:
    """Falhas do FIM cuja mensagem ou código é a consulta; sem nenhuma, as mensagens que
    começam com ela ("ADC" → ADC 001, ADC 002…), para consultas curtas."""
    ix = ac.codigos_de_falha()
    q = q.strip()
    if ix is None or not q:
        return [], []
    achados = ix.procurar(q)
    return achados, [] if achados or len(q) > 12 else ix.sugerir(q)


def procedimentos_do_fim(ac: Acervo, q: str, ata: str) -> dict:
    """Os procedimentos da mensagem `q` ou do capítulo `ata`. Sem mensagem igual a `q`, as que
    começam com ela."""
    ix = ac.codigos_de_falha()
    if ix is None:
        return {"disponivel": False, "procedimentos": [], "sugestoes": []}
    sugestoes: list[str] = []
    if q.strip():
        achados, sugestoes = falhas_da_consulta(ac, q)
        vistos = {p["codigo"]: p for a in achados for p in a.procedimentos}
        lista = list(vistos.values())
    else:
        lista = ix.do_ata(ata)
    campos = ("codigo", "assunto", "url", "mensagens")
    return {
        "disponivel": True,
        "procedimentos": [{k: p[k] for k in campos} for p in lista],
        "sugestoes": sugestoes,
    }


def publicacoes_do_ata(ac: Acervo, ata: str) -> list[dict]:
    """Os manuais com capítulo do sistema `ata`, já com o link para ele."""
    with ac.conexao() as con:
        achados = indice.capitulos_do_ata(con, ac.categorias, ata)
    return [
        {
            "sigla": m.sigla,
            "descricao": m.descricao,
            "documentos": c.documentos,
            "url": url_manual(m.pasta, c.caminho),
        }
        for m, c in achados
    ]


def _sigla(o: busca.Ocorrencia) -> str:
    return catalogo.sigla(o.manual_tipo) if o.manual != indice.PASTA_AVULSOS else ""


def _ocorrencia(o: busca.Ocorrencia) -> dict:
    return {
        "caminho": o.caminho,
        "titulo": o.titulo,
        "manual": o.manual,
        "sigla": _sigla(o),
        "colecao": o.colecao,
        "capitulo": o.capitulo,
    }


def buscar(ac: Acervo, q: str, f: busca.Filtros, limite: int, inicio: int) -> dict:
    achados, sugestoes_falha = falhas_da_consulta(ac, q)
    with ac.conexao() as con:
        r = busca.buscar(con, q, f, limite=limite, inicio=inicio)
    return {
        "consulta": r.consulta.texto,
        "ms": r.ms,
        "documentos": [{**_ocorrencia(o), "url": url_doc(o.caminho)} for o in r.documentos],
        "total_documentos": r.total_documentos,
        "total_paginas": r.total_paginas,
        "paginas": [
            {
                **_ocorrencia(o),
                "pagina": o.pagina,
                "trecho": o.trecho_html,
                "url": url_doc(o.caminho) + busca.fragmento(r.consulta, o.pagina),
            }
            for o in r.paginas
        ],
        "parcial": r.parcial,
        "indexados": r.total_acervo - r.a_indexar,
        "total_acervo": r.total_acervo,
        "falhas": [{**a.falha, "procedimentos": a.procedimentos} for a in achados],
        "sugestoes_falha": sugestoes_falha,
    }


def sugerir(ac: Acervo, q: str, colecao: str | None, manual: str | None) -> list[dict]:
    """O que oferecer enquanto se digita: mensagens de falha, manuais e documentos."""
    texto = q.strip()
    if not 2 <= len(texto) <= 80:
        return []
    itens: list[dict] = []
    ix = ac.codigos_de_falha()
    for msg in ix.sugerir(texto, 3) if ix else []:
        itens.append(
            {
                "tipo": "falha",
                "rotulo": msg,
                "sub": "código de falha",
                "url": f"{PREFIXO}/busca?q={urllib.parse.quote(msg)}",
            }
        )
    f = filtros(colecao, manual, None, None)
    alvo = _sem_acento(texto).lower()
    with ac.conexao() as con:
        achados = [
            m
            for m in indice.manuais(con, ac.categorias, f.colecao)
            if alvo in _sem_acento(f"{m.sigla} {m.descricao} {m.pasta}").lower()
        ]
        docs, _ = busca.buscar_documentos(con, busca.converter(texto), f, limite=MAX_SUGESTOES)
    for m in achados[:2]:
        itens.append(
            {
                "tipo": "manual",
                "rotulo": m.nome_curto,
                "sub": m.descricao if m.sigla else "manual",
                "url": url_manual(m.pasta),
            }
        )
    for o in docs:
        itens.append(
            {
                "tipo": "documento",
                "rotulo": o.titulo,
                "sub": " › ".join(x for x in (_sigla(o), o.capitulo) if x),
                "url": url_doc(o.caminho),
            }
        )
    return itens[:MAX_SUGESTOES]


@dataclass
class OpcoesDeFiltro:
    """O que cada filtro da tela de busca oferece, já de acordo com os de cima."""

    categorias: list[tuple[int, str]]
    manuais: list[indice.Manual]
    capitulos: list[indice.Capitulo]
    manual: indice.Manual | None
    capitulo: indice.Capitulo | None


def opcoes_de_filtro(
    ac: Acervo, con: sqlite3.Connection, f: busca.Filtros
) -> tuple[busca.Filtros, OpcoesDeFiltro]:
    """Os filtros com a caixa real do acervo e o que a tela oferece em cada um."""
    manuais = indice.manuais(con, ac.categorias, f.colecao)
    categorias: list[tuple[int, str]] = []
    for m in manuais:
        cid = m.categoria.catid
        if cid.isdigit() and (int(cid), m.categoria.nome) not in categorias:
            categorias.append((int(cid), m.categoria.nome))
    if f.categoria is not None:
        manuais = [m for m in manuais if m.categoria.catid == str(f.categoria)]
    manual = indice.manual(con, ac.categorias, f.manual) if f.manual else None
    capitulos: list[indice.Capitulo] = []
    capitulo = None
    if manual is not None:
        f.manual = manual.pasta
        capitulos = indice.capitulos(con, manual.id)
        if f.capitulo:
            capitulo = indice.capitulo(con, manual.id, f.capitulo)
    f.capitulo = capitulo.caminho if capitulo else None  # só faz sentido dentro de um manual
    return f, OpcoesDeFiltro(categorias, manuais, capitulos, manual, capitulo)


def agrupar_por_categoria(manuais: list[indice.Manual]) -> list[tuple[str, list[indice.Manual]]]:
    grupos: list[tuple[str, list[indice.Manual]]] = []
    for m in manuais:
        if not grupos or grupos[-1][0] != m.categoria.nome:
            grupos.append((m.categoria.nome, []))
        grupos[-1][1].append(m)
    return grupos
