"""Roda uma operação do acervo registrada pela tela de atualização. Quem chama é o servidor.

    python -m scripts.manuais.operar <id> --acervo <pasta> --indice <pasta>
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from app.modules.manuais import atualizacao, copia_r2


def main(argv: list[str] | None = None) -> int:
    opcoes = argparse.ArgumentParser(description="Roda uma operação do acervo de manuais.")
    opcoes.add_argument("id")
    opcoes.add_argument("--acervo", type=Path, required=True)
    opcoes.add_argument("--indice", type=Path, required=True)
    args = opcoes.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    balde = copia_r2.balde_das_configuracoes()
    try:
        reg = atualizacao.executar(
            atualizacao.Lugar.de(args.acervo, args.indice),
            args.id,
            copia_r2.copiar(balde) if balde else None,
        )
    except atualizacao.ErroDeAtualizacao as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2
    return 0 if reg["estado"] == "concluida" else 1


if __name__ == "__main__":
    sys.exit(main())
