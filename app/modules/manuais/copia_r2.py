"""Cópia do acervo no Cloudflare R2, para montar um servidor novo sem o CD.

Um arquivo .tar por manual, porque a atualização troca sempre o manual inteiro:

    manuais/acervo/<PASTA>.tar     o manual
    manuais/acervo/_raiz.tar       os XML da raiz e as revisões declaradas em version/
    manuais/acervo/conteudo.json   o que faz parte do acervo, com a impressão de cada um

Só sobe o que mudou. Nada é apagado do R2: um manual retirado sai apenas de conteudo.json.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import tarfile
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import origem
from .atualizacao import Lugar, gravar, pastas_de_manual

log = logging.getLogger("manuais")

PREFIXO = "manuais/acervo/"
CONTEUDO = PREFIXO + "conteudo.json"
RAIZ = "_raiz"
SITUACAO = "r2.json"  # em atualizacoes/: o que já foi enviado, para a tela


class CopiaInvalida(Exception):
    """O que veio do R2 não é o que foi enviado."""


class Balde:
    """As poucas operações do R2 que a cópia usa."""

    def __init__(self, cliente: Any, nome: str):
        self.cliente, self.nome = cliente, nome

    def ler_json(self, chave: str) -> dict | None:
        from botocore.exceptions import ClientError

        try:
            corpo = self.cliente.get_object(Bucket=self.nome, Key=chave)["Body"].read()
        except ClientError as erro:
            if erro.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                return None
            raise
        return json.loads(corpo)

    def gravar_json(self, chave: str, dados: dict) -> None:
        self.cliente.put_object(
            Bucket=self.nome, Key=chave, ContentType="application/json",
            Body=json.dumps(dados, ensure_ascii=False, indent=1).encode(),
        )  # fmt: skip

    def enviar(self, arquivo: Path, chave: str) -> None:
        self.cliente.upload_file(str(arquivo), self.nome, chave)

    def baixar(self, chave: str, arquivo: Path) -> None:
        self.cliente.download_file(self.nome, chave, str(arquivo))


def balde_das_configuracoes() -> Balde | None:
    """None quando o R2 não está configurado: os manuais ficam só no disco."""
    from app.bootstrap.config import get_settings

    s = get_settings()
    dados = (s.r2_endpoint, s.r2_access_key_id, s.r2_secret_access_key, s.r2_bucket_name)
    if s.storage_backend.lower() != "r2" or not all(dados):
        return None
    import boto3
    from botocore.config import Config

    cliente = boto3.client(
        "s3", endpoint_url=s.r2_endpoint, aws_access_key_id=s.r2_access_key_id,
        aws_secret_access_key=s.r2_secret_access_key, region_name="auto",
        config=Config(signature_version="s3v4"),
    )  # fmt: skip
    return Balde(cliente, s.r2_bucket_name)


# ----------------------------------------------------------------------------- conteúdo


def _arquivos(base: Path) -> list[Path]:
    achados = []
    for raiz, pastas, nomes in os.walk(base):
        pastas[:] = [p for p in pastas if origem.visivel(p)]
        achados += [Path(raiz) / n for n in nomes if origem.visivel(n)]
    return sorted(achados)


def partes(data: Path) -> dict[str, list[Path]]:
    """Cada .tar da cópia → os arquivos dele."""
    pacotes = {pasta: _arquivos(data / pasta) for pasta in pastas_de_manual(data)}
    soltos = sorted(p for p in data.iterdir() if p.is_file() and origem.visivel(p.name))
    pacotes[RAIZ] = soltos + _arquivos(data / "version")
    return {nome: arquivos for nome, arquivos in pacotes.items() if arquivos}


def impressao(data: Path, arquivos: list[Path]) -> str:
    """Muda quando um arquivo entra, sai ou muda de tamanho ou data."""
    h = hashlib.sha256()
    for a in arquivos:
        st = a.stat()
        h.update(f"{a.relative_to(data).as_posix()}\0{st.st_size}\0{int(st.st_mtime)}\n".encode())
    return h.hexdigest()


def pendentes(lugar: Lugar) -> list[str]:
    """O que mudou desde a última cópia, sem consultar o R2."""
    try:
        enviado = json.loads((lugar.registros / SITUACAO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        enviado = {}
    if not lugar.data.is_dir():
        return []
    return [n for n, a in partes(lugar.data).items() if enviado.get(n) != impressao(lugar.data, a)]


# ----------------------------------------------------------------------------- envio


def enviar(lugar: Lugar, balde: Balde, ao_andar: Callable[[str, int, int], None]) -> list[str]:
    """Manda os manuais que mudaram → os enviados."""
    no_r2 = (balde.ler_json(CONTEUDO) or {}).get("pacotes", {})
    pacotes = partes(lugar.data)
    atuais = {nome: impressao(lugar.data, arquivos) for nome, arquivos in pacotes.items()}
    faltam = [nome for nome in pacotes if no_r2.get(nome) != atuais[nome]]
    feitos = {nome: marca for nome, marca in atuais.items() if nome not in faltam}
    lugar.preparo.mkdir(parents=True, exist_ok=True)
    for n, nome in enumerate(faltam):
        ao_andar(nome, n, len(faltam))
        with tempfile.TemporaryDirectory(dir=lugar.preparo) as tmp:
            pacote = Path(tmp) / "pacote.tar"
            with tarfile.open(pacote, "w") as tar:
                for a in pacotes[nome]:
                    tar.add(a, a.relative_to(lugar.data).as_posix(), recursive=False)
            balde.enviar(pacote, f"{PREFIXO}{nome}.tar")
        feitos[nome] = atuais[nome]
        # a cada manual: se a rede cair, o que já subiu não sobe de novo
        balde.gravar_json(CONTEUDO, {"pacotes": {**no_r2, **feitos}})
    if not faltam and set(no_r2) == set(atuais):
        _anotar(lugar, feitos)
        return []
    balde.gravar_json(CONTEUDO, {"pacotes": feitos})
    _anotar(lugar, feitos)
    return faltam


def _anotar(lugar: Lugar, feitos: dict[str, str]) -> None:
    lugar.registros.mkdir(parents=True, exist_ok=True)
    (lugar.registros / SITUACAO).write_text(json.dumps(feitos, indent=1), encoding="utf-8")


def copiar(balde: Balde) -> Callable[[Lugar, dict], str]:
    """A cópia como etapa de uma atualização."""

    def etapa(lugar: Lugar, reg: dict) -> str:
        def ao_andar(nome: str, n: int, total: int) -> None:
            reg.update(manual=nome if nome != RAIZ else "", feitos=n, total=total)
            gravar(lugar, reg)

        enviar(lugar, balde, ao_andar)
        return "enviada"

    return etapa


# ----------------------------------------------------------------------------- volta


def baixar(lugar: Lugar, balde: Balde, ao_andar: Callable[[str, int, int], None]) -> list[str]:
    """Traz do R2 os manuais que faltam no disco → os trazidos. Nunca troca um que já existe."""
    conteudo = (balde.ler_json(CONTEUDO) or {}).get("pacotes", {})
    lugar.data.mkdir(parents=True, exist_ok=True)
    lugar.preparo.mkdir(parents=True, exist_ok=True)
    tem = set(partes(lugar.data))
    faltam = sorted(n for n in conteudo if n not in tem)
    for n, nome in enumerate(faltam):
        if origem.caminho_seguro(nome) is None or "/" in nome:
            raise CopiaInvalida(f"nome de manual inválido no R2: {nome!r}")
        ao_andar(nome, n, len(faltam))
        with tempfile.TemporaryDirectory(dir=lugar.preparo) as tmp:
            pacote, saida = Path(tmp) / "pacote.tar", Path(tmp) / "saida"
            balde.baixar(f"{PREFIXO}{nome}.tar", pacote)
            saida.mkdir()
            with tarfile.open(pacote) as tar:
                tar.extractall(saida, filter="data")
            if impressao(saida, partes(saida).get(nome, [])) != conteudo[nome]:
                raise CopiaInvalida(f"a cópia de {nome} no R2 está incompleta ou foi alterada")
            for item in sorted(saida.iterdir()):
                shutil.move(item, lugar.data / item.name)
    return faltam
