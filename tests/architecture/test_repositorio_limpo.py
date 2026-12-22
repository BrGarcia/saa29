"""
tests/architecture/test_repositorio_limpo.py
Impede que bancos, credenciais e scripts destrutivos voltem a ficar expostos.
"""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PROIBIDOS = re.compile(r"(\.db$|\.db[.-]|\.bak|(^|/)var/db|(^|/)\.env($|\.)|\.sqlite3?$)")
PERMITIDOS = {".env.example"}


def test_banco_backup_e_env_fora_do_versionamento():
    if not shutil.which("git") or not (RAIZ / ".git").exists():
        pytest.skip("Fora de um repositório Git.")
    saida = subprocess.run(["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True).stdout
    versionados = [a for a in saida.decode("utf-8").split("\0") if a]
    assert [a for a in versionados if PROIBIDOS.search(a) and a not in PERMITIDOS] == []
