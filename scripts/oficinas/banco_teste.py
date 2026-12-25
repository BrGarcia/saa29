"""
Cria o banco de teste das duas oficinas: uma cópia do banco em uso, com a Elétrica ativa,
contas fictícias de cada perfil e registros fictícios da Elétrica.

    python -m scripts.oficinas.banco_teste
    python scripts/run_app.py --teste        # abre a cópia em http://127.0.0.1:8001

O banco em uso só é lido. A cópia fica em var/tmp/oficinas, fora do Git, com os dados
reais que o original tem: apague a pasta quando não precisar mais dela. Os anexos das
panes copiadas não abrem no teste, porque a pasta de anexos é outra.
"""

import argparse
import asyncio
import getpass
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.oficinas.ambiente import PASTA_TESTE, ambiente_teste, banco_de  # noqa: E402


def _pedir_senha() -> str:
    senha = os.environ.get("SAA29_SENHA_TESTE") or getpass.getpass("Senha das contas de teste (mínimo 6): ")
    if len(senha) < 6:
        sys.exit("A senha precisa ter pelo menos 6 caracteres. Nada foi criado.")
    return senha


def copiar(origem: Path, destino: Path) -> None:
    """Cópia pela API de backup do SQLite: pega também o que ainda está no arquivo -wal."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    for sobra in destino.parent.glob(destino.name + "*"):
        sobra.unlink()
    fonte = sqlite3.connect(f"file:{origem.as_posix()}?mode=ro", uri=True)
    copia = sqlite3.connect(destino)
    try:
        fonte.backup(copia)
    finally:
        fonte.close()
        copia.close()


async def _preencher(senha: str) -> None:
    import app.bootstrap.main  # noqa: F401  registra todos os modelos
    from app.bootstrap.database import dispose_engine, get_session_factory
    from scripts.oficinas.registros_teste import CONTAS, preparar

    async with get_session_factory()() as db:
        await preparar(db, senha)
        await db.commit()
    await dispose_engine()
    print("Contas criadas, todas com a senha informada:")
    for username, nome, *_ in CONTAS:
        print(f"   {username:<12} {nome}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cria o banco de teste das duas oficinas.")
    parser.add_argument("--pasta", type=Path, default=PASTA_TESTE)
    pasta: Path = parser.parse_args().pasta

    from sqlalchemy.engine import make_url

    from app.bootstrap.config import get_settings
    origem = Path(make_url(get_settings().database_url).database or "")
    destino = banco_de(pasta)
    if not origem.is_file():
        sys.exit(f"Banco não encontrado: {origem}")
    if origem.resolve() == destino.resolve():
        sys.exit("O banco configurado já é o de teste. Nada foi feito.")
    senha = _pedir_senha()

    print(f"Copiando {origem} para {destino}...")
    copiar(origem, destino)

    # A partir daqui, só a cópia: as variáveis valem para o Alembic e para a aplicação.
    os.environ.update(ambiente_teste(pasta))
    get_settings.cache_clear()
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT_DIR, check=True)  # noqa: S603
    asyncio.run(_preencher(senha))
    print("\nPronto. Abra com: python scripts/run_app.py --teste")


if __name__ == "__main__":
    main()
