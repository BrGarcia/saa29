"""Relatório da varredura — index/relatorio-varredura.md (F-34, F-52, RN-09, RN-14, E-18).

Lista o que mudou, os PDFs com erro, os MD5 divergentes, os links para arquivo ausente e os
destinos não encontrados. Só caminhos, nomes de destino e contagens: nenhum texto de manual.
Fica em index/, que tem a mesma restrição de divulgação de data/ (R-1).
"""

from __future__ import annotations

import collections
import datetime as dt
import os
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING

from . import indice

if TYPE_CHECKING:
    from .varredura import Resultado, ResultadoIndice

ARQUIVO = "relatorio-varredura.md"
_MAX_NOMES_POR_DOCUMENTO = 5


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


def duplicados(con: sqlite3.Connection) -> list[list[str]]:
    """E-18: o mesmo manual (tipo + PN) em duas pastas de data/ — o sistema não escolhe."""
    grupos: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    for pasta, tipo, pn in con.execute("SELECT pasta, tipo, part_number FROM manuais"):
        if pasta != indice.PASTA_AVULSOS:
            grupos[(tipo, pn or "0000")].append(pasta)
    return sorted(sorted(v) for v in grupos.values() if len(v) > 1)


def texto(
    con: sqlite3.Connection,
    data: Path,
    catalogo_res: Resultado | None,
    res: ResultadoIndice | None,
) -> str:
    c = indice.contagens(con)
    L: list[str] = []
    w = L.append
    agora = dt.datetime.now().strftime("%d/%m/%Y %H:%M")
    w("# Relatório da varredura")
    w("")
    w(f"Gerado em {agora} · acervo `{data}`")
    w("")
    w("## Resumo")
    w("")
    w("| | |")
    w("|---|---:|")
    for rotulo, chave in (
        ("Manuais", "manuais"),
        ("Documentos", "documentos"),
        ("Páginas", "paginas"),
        ("Documentos ainda não lidos", "a_indexar"),
        ("PDFs com erro", "documentos_com_erro"),
        ("MD5 divergente do declarado", "hash_divergente"),
        ("Links para outro PDF", "links"),
        ("… com arquivo ausente", "links_arquivo_ausente"),
        ("… com destino não encontrado (abrem na página 1)", "destinos_nao_encontrados"),
        ("… achados só ignorando maiúsculas", "links_por_caixa"),
    ):
        w(f"| {rotulo} | {_n(c[chave])} |")
    w("")

    if catalogo_res is not None:
        w("## O que mudou nesta varredura")
        w("")
        w(
            f"Documentos: {_n(catalogo_res.novos)} novos, {_n(catalogo_res.alterados)} "
            f"alterados, {_n(catalogo_res.removidos)} removidos."
        )
        w("")
        for pasta in catalogo_res.manuais_novos:
            w(f"- manual novo: `{pasta}`")
        for pasta in catalogo_res.manuais_removidos:
            w(f"- manual removido: `{pasta}`")
        for pasta, antes, agora_rev in catalogo_res.revisoes_mudadas:
            w(f"- `{pasta}`: revisão {antes or '—'} → {agora_rev or '—'}")
        for erro in catalogo_res.erros:
            w(f"- erro de leitura: {erro}")
        w("")

    dup = duplicados(con)
    if dup:
        w("## Mesmo manual em mais de uma pasta (E-18)")
        w("")
        w("O sistema mostra as duas; apague a pasta que não vale (RN-08).")
        w("")
        for grupo in dup:
            w("- " + " · ".join(f"`{p}`" for p in grupo))
        w("")

    erros = con.execute(
        "SELECT caminho, erro FROM documentos WHERE erro IS NOT NULL ORDER BY caminho"
    ).fetchall()
    w(f"## PDFs com erro ({_n(len(erros))})")
    w("")
    if erros:
        w("Aparecem na lista e podem ser baixados, mas não abrem (E-02). Se a pasta estava sendo")
        w("copiada, refaça a varredura quando a cópia terminar (E-20).")
        w("")
        for caminho, erro in erros:
            w(f"- `{caminho}` — {erro}")
    else:
        w("Nenhum.")
    w("")

    divergentes = con.execute(
        "SELECT caminho, md5, md5_declarado FROM documentos WHERE md5 IS NOT NULL "
        "AND md5_declarado IS NOT NULL AND md5 <> md5_declarado ORDER BY caminho"
    ).fetchall()
    w(f"## MD5 divergente do declarado ({_n(len(divergentes))})")
    w("")
    if divergentes:
        w("O arquivo não é o que o arquivo auxiliar diz que é (RN-14). Ele abre normalmente;")
        w("confira a origem da cópia.")
        w("")
        for caminho, md5, declarado in divergentes:
            w(f"- `{caminho}` — calculado `{md5}`, declarado `{declarado}`")
    else:
        w("Nenhum.")
    w("")

    ausentes = con.execute(
        """SELECT l.alvo_caminho, COUNT(*), MIN(d.caminho), COUNT(DISTINCT l.origem_id)
           FROM links l JOIN documentos d ON d.id = l.origem_id
           WHERE l.resolucao = 'ausente'
           GROUP BY l.alvo_caminho ORDER BY l.alvo_caminho"""
    ).fetchall()
    w(f"## Links para arquivo ausente ({_n(c['links_arquivo_ausente'])})")
    w("")
    if ausentes:
        w('Abrem a página "documento não encontrado" (F-33). Por arquivo apontado:')
        w("")
        w("| Arquivo apontado | Links | Documentos de origem | Um deles |")
        w("|---|---:|---:|---|")
        for alvo, n, origem, n_origens in ausentes:
            w(f"| `{alvo or '(caminho inválido)'}` | {n} | {n_origens} | `{origem}` |")
    else:
        w("Nenhum.")
    w("")

    nao_achados = con.execute(
        """SELECT d.caminho, COUNT(*), GROUP_CONCAT(DISTINCT l.destino_nome)
           FROM links l JOIN documentos d ON d.id = l.alvo_id
           WHERE l.resolucao = 'primeira_pagina'
           GROUP BY l.alvo_id ORDER BY COUNT(*) DESC, d.caminho"""
    ).fetchall()
    w(f"## Destinos não encontrados ({_n(c['destinos_nao_encontrados'])})")
    w("")
    if nao_achados:
        w("O link chega ao documento certo, mas o ponto não existe nele: abre na página 1, com")
        w("aviso (RN-13, nível 4). Por documento de destino:")
        w("")
        w("| Documento de destino | Links | Alguns dos nomes pedidos |")
        w("|---|---:|---|")
        for caminho, n, nomes in nao_achados:
            lista = sorted(set((nomes or "").split(",")))
            amostra = ", ".join(f"`{x}`" for x in lista[:_MAX_NOMES_POR_DOCUMENTO])
            if len(lista) > _MAX_NOMES_POR_DOCUMENTO:
                amostra += f" e mais {len(lista) - _MAX_NOMES_POR_DOCUMENTO}"
            w(f"| `{caminho}` | {n} | {amostra} |")
    else:
        w("Nenhum.")
    w("")
    if res is not None and res.interrompida:
        w("> A varredura foi interrompida; continua na próxima partida do programa.")
        w("")
    return "\n".join(L)


def gravar(
    con: sqlite3.Connection,
    data: Path,
    index: Path,
    catalogo_res: Resultado | None,
    res: ResultadoIndice | None,
) -> Path:
    """Grava o relatório em index/ de uma vez (arquivo temporário + troca de nome)."""
    destino = Path(index) / ARQUIVO
    temporario = destino.with_suffix(".md.tmp")
    temporario.write_text(texto(con, data, catalogo_res, res), encoding="utf-8")
    os.replace(temporario, destino)
    return destino
