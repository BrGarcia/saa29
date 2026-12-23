"""Lê o acervo de manuais e atualiza o índice de busca, links e códigos de falha.

    python -m scripts.manuais.varrer

Só relê o que mudou. Pode ser interrompido: a execução seguinte continua de onde parou.
Código de saída: 0 tudo certo · 1 há PDF com erro ou MD5 divergente · 2 não rodou.
"""

from __future__ import annotations

import argparse
import sys
import threading
from pathlib import Path

from app.bootstrap.config import get_settings
from app.modules.manuais import falhas, indice, relatorio, varredura


def _acompanhar(index: Path, fim: threading.Event) -> None:
    andamento = varredura.andamento(index)
    while not fim.wait(5):
        if andamento.estado == "indice" and andamento.a_indexar:
            print(f"  lendo PDFs: {andamento.indexados} de {andamento.a_indexar}", flush=True)
        elif andamento.estado == "links":
            print("  resolvendo os links", flush=True)


def _mostrar_catalogo(cat: varredura.Resultado) -> None:
    print(cat.resumo())
    for pasta in cat.manuais_novos:
        print(f"  + manual {pasta}")
    for pasta in cat.manuais_removidos:
        print(f"  - manual {pasta}")
    for pasta, antes, agora in cat.revisoes_mudadas:
        print(f"  ~ {pasta}: {antes} → {agora}")
    for erro in cat.erros:
        print(f"  ! {erro}")


def _mostrar_indice(index: Path, res: varredura.ResultadoIndice) -> None:
    print(res.resumo())
    con = indice.conectar(index)
    try:
        c = indice.contagens(con)
    finally:
        con.close()
    print(
        f"Links: {c['links']:,} · arquivo ausente: {c['links_arquivo_ausente']:,} · "
        f"destino não encontrado: {c['destinos_nao_encontrados']:,}".replace(",", ".")
    )
    for caminho, erro in res.erros:
        print(f"  ! PDF com erro: {caminho} — {erro}")
    for caminho in res.hash_divergente:
        print(f"  ! MD5 divergente: {caminho}")
    if (index / relatorio.ARQUIVO).exists():
        print(f"Relatório: {index / relatorio.ARQUIVO}")


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    opcoes = argparse.ArgumentParser(description="Atualiza o índice dos manuais.")
    opcoes.add_argument("--acervo", type=Path, default=Path(settings.manuais_acervo_dir))
    opcoes.add_argument("--indice", type=Path, default=Path(settings.manuais_indice_dir))
    args = opcoes.parse_args(argv)
    data, index = args.acervo.resolve(), args.indice.resolve()
    if not data.is_dir():
        print(f"A pasta do acervo não existe: {data}", file=sys.stderr)
        return 2
    print(f"Acervo: {data}\nÍndice: {index}")

    fim = threading.Event()
    threading.Thread(target=_acompanhar, args=(index, fim), daemon=True).start()
    try:
        cat = varredura.varrer_catalogo(data, index)
        _mostrar_catalogo(cat)
        res = varredura.varrer_indice(data, index, catalogo_res=cat)
        _mostrar_indice(index, res)
        if falhas.precisa_gerar(data, index):
            resumo = falhas.gravar(data, index)[1]["resumo"]
            print(
                f"Códigos de falha: {resumo['falhas']}, em {resumo['procedimentos']} procedimentos"
            )
    except (indice.ErroDeIndice, varredura.VarreduraEmCurso) as erro:
        print(f"ERRO: {erro or 'já há uma varredura em curso neste índice'}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrompida; o que faltou continua na próxima varredura.", file=sys.stderr)
        return 2
    finally:
        fim.set()
    return 1 if res.erros or res.hash_divergente else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # o console do Windows não vem em UTF-8
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
