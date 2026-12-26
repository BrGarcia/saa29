"""Cópia do banco no R2 (LC-05), com bancos SQLite de verdade e uma pasta no lugar do bucket."""

import shutil
import sqlite3
from pathlib import Path

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

import scripts.maintenance.r2_manager as r2m


class Balde:
    """O pouco do boto3 que o programa usa, guardando em uma pasta."""

    def __init__(self, pasta: Path):
        self.pasta = pasta
        self.erro: Exception | None = None
        self.corta = 0

    def _arquivo(self, chave: str) -> Path:
        return self.pasta / chave.replace("/", "_")

    def upload_file(self, origem, bucket, chave):
        if self.erro:
            raise self.erro
        shutil.copy(origem, self._arquivo(chave))

    def head_object(self, Bucket, Key):  # noqa: N803  (nomes do boto3)
        if self.erro:
            raise self.erro
        if not self._arquivo(Key).exists():
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        return {"ContentLength": self._arquivo(Key).stat().st_size - self.corta}

    def download_file(self, bucket, chave, destino):
        shutil.copy(self._arquivo(chave), destino)


def _banco(arquivo: Path, *linhas: str) -> None:
    conexao = sqlite3.connect(arquivo)
    conexao.execute("CREATE TABLE t (v TEXT)")
    conexao.executemany("INSERT INTO t VALUES (?)", [(v,) for v in linhas])
    conexao.commit()
    conexao.close()


def _linhas(arquivo: Path) -> list[str]:
    conexao = sqlite3.connect(arquivo)
    try:
        return [v for v, in conexao.execute("SELECT v FROM t")]
    finally:
        conexao.close()


@pytest.fixture
def disco(tmp_path, monkeypatch) -> Path:
    """Caminho do banco do servidor, ainda sem arquivo."""
    arquivo = tmp_path / "disco" / "saa29.db"
    arquivo.parent.mkdir()
    monkeypatch.setattr(r2m, "get_db_path", lambda: str(arquivo))
    return arquivo


@pytest.fixture
def balde(tmp_path, monkeypatch) -> Balde:
    pasta = tmp_path / "balde"
    pasta.mkdir()
    balde = Balde(pasta)
    monkeypatch.setattr(r2m, "get_s3_client", lambda: balde)
    return balde


@pytest.mark.parametrize(("url", "caminho"), [
    ("sqlite+aiosqlite:///./saa29_local.db", "./saa29_local.db"),
    ("sqlite+aiosqlite:////app/data/saa29.db", "/app/data/saa29.db"),
    ("sqlite+aiosqlite:///./data.db?timeout=30&cache=shared", "./data.db"),
    ("sqlite+aiosqlite:///app/data/saa29.db", "/app/data/saa29.db"),
])
def test_caminho_do_banco(monkeypatch, url, caminho):
    monkeypatch.setattr(r2m, "DATABASE_URL", url)
    assert r2m.is_sqlite() and r2m.get_db_path() == caminho


def test_outro_banco_nao_e_copiado(monkeypatch, balde):
    monkeypatch.setattr(r2m, "DATABASE_URL", "postgresql://user:pass@host/db")
    assert r2m.main(["backup"]) == 1 and r2m.main(["restore", "--se-ausente"]) == 1


def test_backup_e_restauracao_em_servidor_novo(disco, balde):
    _banco(disco, "a", "b")
    assert r2m.main(["backup"]) == 0
    disco.unlink()
    assert r2m.main(["restore", "--se-ausente"]) == 0
    assert _linhas(disco) == ["a", "b"]
    assert [a.name for a in disco.parent.iterdir() if "r2tmp" in a.name] == []


def test_partida_nao_troca_o_banco_que_existe(disco, balde):
    """O caso do LC-05: o R2 está atrasado e o contêiner reinicia."""
    _banco(disco, "antigo")
    assert r2m.main(["backup"]) == 0
    conexao = sqlite3.connect(disco)
    conexao.execute("INSERT INTO t VALUES ('novo')")
    conexao.commit()
    conexao.close()
    assert r2m.main(["restore", "--se-ausente"]) == 0
    assert _linhas(disco) == ["antigo", "novo"]


def test_restaurar_por_cima_exige_a_opcao_e_guarda_o_anterior(disco, balde):
    _banco(disco, "do r2")
    assert r2m.main(["backup"]) == 0
    disco.unlink()
    _banco(disco, "do disco")
    assert r2m.main(["restore"]) == 1, "Sem opção, não faz nada."
    assert _linhas(disco) == ["do disco"]

    # Sobra de escrita do banco antigo: aplicada no restaurado, estragaria os dados.
    Path(f"{disco}-wal").write_bytes(b"sobra")
    assert r2m.main(["restore", "--substituir"]) == 0
    assert _linhas(disco) == ["do r2"]
    guardado, = disco.parent.glob("saa29.db.antes_do_restore_*")
    assert _linhas(guardado) == ["do disco"]


def test_restaurar_por_cima_de_banco_estragado(disco, balde):
    """É o caso em que a restauração mais importa: o do disco não abre, e é guardado como está."""
    _banco(disco, "do r2")
    assert r2m.main(["backup"]) == 0
    disco.write_bytes(b"isto nao e um banco" * 300)
    assert r2m.main(["restore", "--substituir"]) == 0
    assert _linhas(disco) == ["do r2"]
    guardado, = disco.parent.glob("saa29.db.antes_do_restore_*")
    assert guardado.read_bytes() == b"isto nao e um banco" * 300


@pytest.mark.parametrize("erro", [
    ClientError({"Error": {"Code": "403"}}, "PutObject"), EndpointConnectionError(endpoint_url="https://r2"),
])
def test_falha_do_r2_nao_passa_por_backup_feito(disco, balde, capsys, erro):
    _banco(disco, "a")
    balde.erro = erro
    assert r2m.main(["backup"]) == 1
    assert "https://" not in capsys.readouterr().err
    assert not list(disco.parent.glob("*r2tmp"))


def test_backup_confere_o_que_chegou(disco, balde):
    _banco(disco, "a")
    balde.corta = 100
    assert r2m.main(["backup"]) == 1


def test_backup_sem_banco_ou_com_banco_estragado_falha(disco, balde):
    assert r2m.main(["backup"]) == 1
    disco.write_bytes(b"isto nao e um banco" * 100)
    assert r2m.main(["backup"]) == 1
    assert list(balde.pasta.iterdir()) == []


def test_banco_estragado_no_r2_nao_entra(disco, balde):
    (balde.pasta / r2m.CHAVE.replace("/", "_")).write_bytes(b"estragado" * 100)
    assert r2m.main(["restore", "--se-ausente"]) == 1
    assert not disco.exists()


def test_sem_copia_no_r2_comeca_com_banco_novo(disco, balde):
    assert r2m.main(["restore", "--se-ausente"]) == 0
    assert not disco.exists()


def test_r2_fora_do_ar_impede_a_partida_do_servidor_novo(disco, balde):
    """Sem saber se há uma cópia, começar vazio poderia apagá-la no backup seguinte."""
    balde.erro = ClientError({"Error": {"Code": "403"}}, "HeadObject")
    assert r2m.main(["restore", "--se-ausente"]) == 1


def test_credenciais_incompletas(disco, monkeypatch):
    _banco(disco, "a")
    monkeypatch.setattr(r2m, "R2_BUCKET_NAME", None)
    assert r2m.main(["backup"]) == 1
