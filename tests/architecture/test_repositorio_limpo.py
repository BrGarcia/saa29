"""
tests/architecture/test_repositorio_limpo.py
Impede que bancos, credenciais e scripts destrutivos voltem a ficar expostos.
"""
import ast
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PROIBIDOS = re.compile(r"(\.db$|\.db[.-]|\.bak|(^|/)var/db|(^|/)\.env($|\.)|\.sqlite3?$)")
PERMITIDOS = {".env.example"}


def test_banco_backup_e_env_fora_do_versionamento():
    git = shutil.which("git")
    if not git or not (RAIZ / ".git").exists():
        pytest.skip("Fora de um repositório Git.")
    saida = subprocess.run(  # noqa: S603 — comando fixo, sem entrada externa
        [git, "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True
    ).stdout
    versionados = [a for a in saida.decode("utf-8").split("\0") if a]
    assert [a for a in versionados if PROIBIDOS.search(a) and a not in PERMITIDOS] == []


@pytest.mark.parametrize("script", sorted((RAIZ / "docs/legacy/scripts").glob("*.py")), ids=lambda p: p.name)
def test_script_aposentado_nao_executa(script: Path):
    """Só lê o código: executar um script destrutivo para testá-lo seria o próprio risco."""
    docstring, trava = ast.parse(script.read_text(encoding="utf-8")).body[:2]
    assert isinstance(docstring, ast.Expr)
    assert isinstance(trava, ast.Raise) and trava.exc.func.id == "SystemExit"
