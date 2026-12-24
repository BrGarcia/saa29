"""Leitura das edições guardadas em `substituidos/`, direto das pastas, sem o índice."""

from __future__ import annotations

import dataclasses
from collections import Counter
from pathlib import Path

from . import atualizacao, catalogo, origem, service, varredura


def abrir(ac: service.Acervo, id_: str) -> service.Acervo | None:
    """Um acervo só com o que saiu naquela atualização."""
    pasta = atualizacao.Lugar(ac.data, ac.pasta_indice).pasta_guardada(id_)
    return dataclasses.replace(ac, data=pasta) if pasta else None


def revisao(data: Path, pasta: str) -> str:
    rev = catalogo.revisao_do_manual(data, pasta, None)
    if not rev.data:  # nenhuma declarada: a do PDF mais recente
        rev = catalogo.revisao_do_manual(data, pasta, atualizacao.listagem(data / pasta)[1])
    return atualizacao.rotulo(rev)


def nome_curto(pasta: str) -> str:
    return catalogo.sigla(catalogo.tipo_e_pn(pasta)[0])


def do_manual(ac: service.Acervo, pasta: str) -> list[dict]:
    """As edições antigas de um manual, da mais recente para a mais antiga."""
    lugar = atualizacao.Lugar(ac.data, ac.pasta_indice)
    return [
        {**g, "revisao": revisao(lugar.substituidos / g["id"], g["pasta"])}
        for g in atualizacao.guardados(lugar, medir=False)
        if origem.chave(g["pasta"]) == origem.chave(pasta)
    ]


def conteudo(ac: service.Acervo, em_uso: Path, pasta: str, capitulo: str) -> dict | None:
    """O que a tela de um manual ou capítulo guardado mostra; None se não existe.
    `em_uso`: a pasta do acervo, que dá o nome por extenso do manual."""
    if pasta not in atualizacao.pastas_de_manual(ac.data):
        return None
    achado = varredura.percorrer_manual(ac.data, pasta)
    if capitulo and capitulo not in achado.pastas:
        return None
    nomes = catalogo.nomes_dos_capitulos(ac.data / pasta)

    def rotulo(caminho: str) -> str:
        return nomes.get(caminho) or caminho.rsplit("/", 1)[-1]

    por_pasta: Counter[str] = Counter()
    documentos = []
    for pdf in achado.pdfs:
        dentro = pdf.caminho.split("/")[1:]
        for n in range(1, len(dentro)):
            por_pasta["/".join(dentro[:n])] += 1
        if "/".join(dentro[:-1]) == capitulo:
            arquivo = ac.arquivo(pdf.caminho)
            titulo = catalogo.titulo(arquivo, catalogo.ler_auxiliar(arquivo))
            documentos.append({"caminho": pdf.caminho, "nome": dentro[-1], "titulo": titulo})
    documentos.sort(key=lambda d: catalogo.ordem_do_documento(d["nome"]))
    filhos = sorted(
        (c for c in achado.pastas if c.rpartition("/")[0] == capitulo),
        key=lambda c: catalogo.ordem_da_pasta(c.rsplit("/", 1)[-1]),
    )
    partes = capitulo.split("/") if capitulo else []
    descricao = catalogo.Raiz.ler(em_uso).descricao(pasta)
    return {
        "pasta": pasta,
        "nome_curto": nome_curto(pasta),
        "descricao": "" if descricao == pasta else descricao,
        "revisao_texto": revisao(ac.data, pasta),
        "capitulo": rotulo(capitulo) if capitulo else "",
        "trilha": [
            {"caminho": c, "rotulo": rotulo(c)}
            for c in ("/".join(partes[:n]) for n in range(1, len(partes) + 1))
        ],
        "capitulos": [
            {"caminho": c, "rotulo": rotulo(c), "documentos": por_pasta[c]} for c in filhos
        ],
        "documentos": documentos,
    }
