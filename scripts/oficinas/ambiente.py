"""
Ambiente do banco de teste das duas oficinas: banco e anexos próprios, sem envio ao R2.

Usado por `scripts/run_app.py --teste` e por `scripts/oficinas/banco_teste.py`. O banco
em uso e a pasta dos anexos reais nunca são abertos por aqui.
"""

from pathlib import Path

PASTA_TESTE = Path("var/tmp/oficinas")  # fora do Git


def banco_de(pasta: Path = PASTA_TESTE) -> Path:
    return pasta / "teste.db"


def ambiente_teste(pasta: Path = PASTA_TESTE) -> dict[str, str]:
    """Variáveis que precisam valer antes de importar a aplicação."""
    return {
        "DATABASE_URL": f"sqlite+aiosqlite:///{banco_de(pasta).resolve().as_posix()}",
        "UPLOAD_DIR": str((pasta / "anexos").resolve()),
        "STORAGE_BACKEND": "local",
        "APP_ENV": "development",
    }
