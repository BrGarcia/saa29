"""Cópia do acervo de manuais no Cloudflare R2.

    python -m scripts.manuais.r2 enviar    manda o que mudou
    python -m scripts.manuais.r2 baixar    traz o que falta neste disco (servidor novo)

Depois de baixar, rode `python -m scripts.manuais.varrer` para montar a busca.
Código de saída: 0 tudo certo · 2 não rodou.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.bootstrap.config import get_settings
from app.modules.manuais import atualizacao, copia_r2


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    opcoes = argparse.ArgumentParser(description="Cópia dos manuais no R2.")
    opcoes.add_argument("acao", choices=("enviar", "baixar"))
    opcoes.add_argument("--acervo", type=Path, default=Path(settings.manuais_acervo_dir))
    args = opcoes.parse_args(argv)
    balde = copia_r2.balde_das_configuracoes()
    if balde is None:
        print("ERRO: o R2 não está configurado no .env (STORAGE_BACKEND=r2).", file=sys.stderr)
        return 2
    lugar = atualizacao.Lugar.de(args.acervo, Path(settings.manuais_indice_dir))
    if not lugar.trava.acquire(blocking=False):
        print("ERRO: há uma atualização dos manuais em curso.", file=sys.stderr)
        return 2

    def ao_andar(nome: str, n: int, total: int) -> None:
        print(f"  {n + 1} de {total}: {nome}", flush=True)

    try:
        acao = copia_r2.enviar if args.acao == "enviar" else copia_r2.baixar
        feitos = acao(lugar, balde, ao_andar)
    except (copia_r2.CopiaInvalida, OSError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2
    finally:
        lugar.trava.release()
    print(f"{len(feitos)} pacote(s) copiado(s).")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # o console do Windows não vem em UTF-8
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
