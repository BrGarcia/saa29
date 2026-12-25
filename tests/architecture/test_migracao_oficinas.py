"""Migração das duas oficinas sobre um banco que já tem dados (ADR-007)."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ANTES = "b8e4d2c6a913"
AGORA = "2026-12-24 12:00:00"
NOMES_ANTIGOS = {
    "22": "VOO AUTOMÁTICO", "23": "COMUNICAÇÃO", "27": "COMANDOS DE VOO", "31": "INDICAÇÃO E REGISTRO",
    "34": "RÁDIO-NAVEGAÇÃO", "42": "AVIÔNICA INTEGRADA", "94": "HOTAS", "97": "SISTEMA DE GRAVAÇÃO",
}


@pytest.fixture
def banco(tmp_path):
    """Banco na versão anterior às oficinas, com `alembic(...)` e `sql(...)`."""
    caminho = tmp_path / "antigo.db"
    ambiente = {
        **os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{caminho.as_posix()}", "PYTHONUTF8": "1",
    }

    class Banco:
        def alembic(self, *argumentos):
            r = subprocess.run(  # noqa: S603  argumentos fixos deste arquivo
                [sys.executable, "-m", "alembic", *argumentos], cwd=RAIZ, env=ambiente,
                capture_output=True, text=True, encoding="utf-8", timeout=90,
            )
            assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]

        def sql(self, comando, *valores):
            conexao = sqlite3.connect(caminho)
            try:
                linhas = conexao.execute(comando, valores).fetchall()
                conexao.commit()
                return linhas
            finally:
                conexao.close()

        def usuario(self, id_, funcao):
            self.sql(
                "INSERT INTO usuarios (id, nome, posto, funcao, username, senha_hash, ativo, failed_login_attempts, "
                "created_at) VALUES (?, ?, 'Sgt', ?, ?, 'x', 1, 0, ?)", id_, funcao, funcao, id_, AGORA,
            )

    b = Banco()
    b.alembic("upgrade", ANTES)
    for id_, funcao in (("a" * 32, "ADMINISTRADOR"), ("b" * 32, "ENCARREGADO"), ("c" * 32, "MANTENEDOR")):
        b.usuario(id_, funcao)
    return b


def test_etapa_1_contas_e_capitulos_ata(banco):
    antigos = {**NOMES_ANTIGOS, "34": "NOME DA UNIDADE"}
    for i, (codigo, nome) in enumerate(antigos.items()):
        banco.sql("INSERT INTO sistemas_ata (id, codigo, descricao, ativo) VALUES (?, ?, ?, 1)", f"{i:032}", codigo, nome)
    banco.alembic("upgrade", "c1a7e5d3b901")

    assert banco.sql("SELECT sigla, nome, ativa FROM oficinas ORDER BY ordem") == [
        ("BET", "Eletrônica", 1), ("BEI", "Elétrica", 0)]
    vinculos = banco.sql("SELECT substr(usuario_id, 1, 1), oficina FROM usuario_oficinas ORDER BY 1, 2")
    assert vinculos == [("a", "BET"), ("b", "BEI"), ("b", "BET"), ("c", "BET")]
    assert banco.sql("SELECT COUNT(*) FROM usuario_consultas") == [(0,)]

    # O nome original muda; o que a unidade escreveu fica.
    ata = dict(banco.sql("SELECT codigo, descricao FROM sistemas_ata"))
    assert len(ata) == 42 and ata["94"] == "ARMAMENTO" and ata["34"] == "NOME DA UNIDADE"

    banco.alembic("downgrade", ANTES)
    assert dict(banco.sql("SELECT codigo, descricao FROM sistemas_ata")) == antigos


def test_banco_de_teste_e_uma_copia(banco, tmp_path):
    """O script só lê o banco em uso. A cópia tem a Elétrica ativa e as contas fictícias."""
    antes = (tmp_path / "antigo.db").read_bytes()
    r = subprocess.run(  # noqa: S603  argumentos fixos deste arquivo
        [sys.executable, "-m", "scripts.oficinas.banco_teste", "--pasta", str(tmp_path / "teste")], cwd=RAIZ,
        env={**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{(tmp_path / 'antigo.db').as_posix()}",
             "PYTHONUTF8": "1", "SAA29_SENHA_TESTE": "senha-de-teste"},
        capture_output=True, text=True, encoding="utf-8", timeout=90,
    )
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    assert (tmp_path / "antigo.db").read_bytes() == antes
    copia = sqlite3.connect(tmp_path / "teste" / "teste.db")
    try:
        assert copia.execute("SELECT ativa FROM oficinas WHERE sigla = 'BEI'").fetchone() == (1,)
        contas = copia.execute("SELECT COUNT(*) FROM usuarios WHERE username LIKE 't.%'").fetchone()
        assert contas == (7,)
        assert copia.execute("SELECT COUNT(*) FROM usuarios").fetchone() == (10,)
    finally:
        copia.close()
