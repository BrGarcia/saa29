#!/usr/bin/env python
"""
scripts/maintenance/r2_manager.py
Cópia do banco SQLite no Cloudflare R2.

    python scripts/maintenance/r2_manager.py backup
    python scripts/maintenance/r2_manager.py restore --se-ausente
    python scripts/maintenance/r2_manager.py restore --substituir

O banco em disco é o que vale; o R2 é a cópia de fora do servidor (LC-05). Por isso a
partida do servidor só restaura quando não há banco no disco, e trocar um banco que existe
exige `--substituir`, que guarda antes uma cópia dele ao lado.

Sai com código 1 em qualquer falha: quem chama não pode dar o backup como feito.
"""
import os
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.shared.core.trava import Trava  # noqa: E402

# Carrega as variáveis do .env (se existir)
load_dotenv()

R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_ENDPOINT = os.getenv("R2_ENDPOINT")
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./saa29_local.db")

CHAVE = "database/saa29_local.db"


class FalhaR2(Exception):
    """Mensagem pronta para o log, sem credencial nem endereço do bucket."""


def is_sqlite() -> bool:
    return "sqlite" in DATABASE_URL.lower()


def get_db_path() -> str:
    path = urlparse(DATABASE_URL).path
    # Tratamento para URLs do SQLite relativas clássicas contendo '/.' (ex: ///./db)
    if path.startswith("/."):
        return path[1:]
    # Se começar com mais de uma barra (ex: //app/data/saa29.db), reduzir para uma barra única para manter caminho absoluto
    if path.startswith("//"):
        return "/" + path.lstrip("/")
    return path


def get_s3_client():
    if not all([R2_ENDPOINT, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME]):
        raise FalhaR2("Variáveis de ambiente R2 incompletas.")
    return boto3.client(
        "s3",
        endpoint_url=R2_ENDPOINT,
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        region_name="auto",
    )


def _copiar(origem: str, destino: str) -> None:
    """Cópia consistente pela API do SQLite, com o sistema em uso ou não."""
    de, para = sqlite3.connect(origem), sqlite3.connect(destino)
    try:
        de.backup(para)
    finally:
        para.close()
        de.close()


def _guardar(db_path: str, destino: str) -> None:
    """Cópia do banco que vai sair. O estragado, que o SQLite não lê, é guardado como está."""
    try:
        _copiar(db_path, destino)
    except sqlite3.DatabaseError as erro:
        if erro.sqlite_errorcode in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            _remover(destino)
            raise FalhaR2("O banco está em uso. Feche o sistema e tente de novo.") from erro
        for sufixo in ("", "-wal"):
            if os.path.exists(db_path + sufixo):
                shutil.copy2(db_path + sufixo, destino + sufixo)
        print(f"O banco do disco está danificado ({erro}). Foi guardado como estava.")


def _conferir(arquivo: str) -> None:
    """Falha se o arquivo não for um banco inteiro com tabelas."""
    try:
        conexao = sqlite3.connect(Path(arquivo).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            resultado = conexao.execute("PRAGMA quick_check").fetchone()
            tabelas = conexao.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0]
        finally:
            conexao.close()
    except sqlite3.Error as erro:
        raise FalhaR2(f"O arquivo não é um banco válido: {erro}.") from erro
    if resultado != ("ok",) or not tabelas:
        raise FalhaR2("O banco está danificado ou vazio.")


def _remover(*arquivos: str) -> None:
    for arquivo in arquivos:
        if os.path.exists(arquivo):
            os.remove(arquivo)


def backup_db() -> None:
    """Envia uma cópia conferida e só termina bem se o R2 confirmar o tamanho recebido."""
    if not is_sqlite():
        raise FalhaR2("Backup abortado: o banco não é SQLite.")
    db_path = get_db_path()
    if not os.path.exists(db_path):
        raise FalhaR2(f"Banco {db_path} não encontrado para backup.")

    s3 = get_s3_client()
    copia = f"{db_path}.backup.r2tmp"
    # Um envio por vez, mesmo com dois processos no servidor: o mais novo fica por último.
    with Trava(Path(f"{db_path}.backup.lock")):
        try:
            _copiar(db_path, copia)
            _conferir(copia)
            tamanho = os.path.getsize(copia)
            s3.upload_file(copia, R2_BUCKET_NAME, CHAVE)
            recebido = s3.head_object(Bucket=R2_BUCKET_NAME, Key=CHAVE)["ContentLength"]
        except (ClientError, BotoCoreError, boto3.exceptions.Boto3Error) as erro:
            raise FalhaR2(f"O R2 não aceitou o backup ({type(erro).__name__}).") from erro
        finally:
            _remover(copia)
    if recebido != tamanho:
        raise FalhaR2(f"O R2 ficou com {recebido} bytes, e a cópia tem {tamanho}.")
    print(f"Backup confirmado no R2: {tamanho} bytes.")


def restore_db(substituir: bool = False) -> None:
    """
    Traz o banco do R2. Com banco no disco, só mexe nele com `substituir`, e guarda antes
    uma cópia ao lado (`<banco>.antes_do_restore_<data>`).
    """
    if not is_sqlite():
        raise FalhaR2("Restauração abortada: o banco não é SQLite.")
    db_path = get_db_path()
    existe = os.path.exists(db_path) and os.path.getsize(db_path) > 0
    if existe and not substituir:
        print(f"O banco {db_path} já existe e é o que vale. Nada foi restaurado.")
        return

    s3 = get_s3_client()
    if os.path.dirname(db_path):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
    baixado = f"{db_path}.r2tmp"
    try:
        s3.head_object(Bucket=R2_BUCKET_NAME, Key=CHAVE)
        s3.download_file(R2_BUCKET_NAME, CHAVE, baixado)
        _conferir(baixado)
        if existe:
            guardado = f"{db_path}.antes_do_restore_{datetime.now():%Y%m%d_%H%M%S}"
            _guardar(db_path, guardado)
            print(f"Banco anterior guardado em {guardado}.")
        os.replace(baixado, db_path)
        # Sobras do banco antigo: junto do novo, o SQLite as aplicaria nele.
        _remover(f"{db_path}-wal", f"{db_path}-shm")
    except ClientError as erro:
        if erro.response.get("Error", {}).get("Code") not in {"404", "NoSuchKey", "NotFound"}:
            raise FalhaR2("Sem acesso ao R2.") from erro
        if existe:
            raise FalhaR2("Não há banco no R2. O do disco continua como estava.") from erro
        print("Não há banco no R2. O sistema começa com um banco novo.")
        return
    except (BotoCoreError, boto3.exceptions.Boto3Error) as erro:
        raise FalhaR2(f"Falha de comunicação com o R2 ({type(erro).__name__}).") from erro
    finally:
        _remover(baixado)
    print("Banco restaurado do R2.")


def main(argumentos: list[str]) -> int:
    try:
        match argumentos:
            case ["backup"]:
                backup_db()
            case ["restore", "--se-ausente"]:
                restore_db()
            case ["restore", "--substituir"]:
                restore_db(substituir=True)
            case _:
                print(__doc__)
                return 1
    except (FalhaR2, OSError, sqlite3.Error) as erro:
        print(f"[R2] {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
