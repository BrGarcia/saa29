"""Resolução de arquivo e de destino de um link (RN-12, RN-13).

As duas regras são aplicadas NA HORA, sobre os arquivos de data/: a primeira consulta o
sistema de arquivos; a segunda lê os destinos nomeados do próprio PDF de destino. Nenhuma
depende do índice (D-11).
"""

from __future__ import annotations

import os
import posixpath
import threading
import time
import urllib.parse
from collections import OrderedDict
from dataclasses import asdict, dataclass
from pathlib import Path

from . import leitura_pdf

# Separador usado pelo "Embraer Publishing System" em parte dos destinos nomeados. Na cadeia
# bruta é o byte 0x19; lido como PDFDocEncoding (é o que o PDF.js faz) vira U+02C7.
SEPARADORES_LEGADOS = ("\x19", "ˇ")


# ----------------------------------------------------------------------------- RN-12


@dataclass(frozen=True)
class Arquivo:
    caminho: str | None  # relativo a data/, com a caixa real do disco; None se não resolveu
    resolucao: str  # exato | caixa | ausente | invalido


_listagens: dict[str, tuple[int, dict[str, str], set[str]]] = {}
_trava_listagens = threading.Lock()
_MTIME_RECENTE_NS = 2_000_000_000


def _listar(pasta: str) -> tuple[dict[str, str], set[str]]:
    """Nomes de uma pasta: {minúsculas: nome real} e o conjunto dos nomes reais.

    Guardado por pasta e invalidado pelo mtime dela — um manual copiado para data/ aparece
    sem reiniciar nada. Pasta que mudou há menos de 2 s não é guardada: outra mudança no
    mesmo instante do relógio do disco teria o mesmo mtime e passaria despercebida.
    """
    try:
        mtime = os.stat(pasta).st_mtime_ns
    except OSError:
        return {}, set()
    with _trava_listagens:
        guardado = _listagens.get(pasta)
        if guardado and guardado[0] == mtime:
            return guardado[1], guardado[2]
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return {}, set()
    por_minuscula: dict[str, str] = {}
    for nome in sorted(nomes):
        por_minuscula.setdefault(nome.lower(), nome)
    reais = set(nomes)
    if time.time_ns() - mtime < _MTIME_RECENTE_NS:
        return por_minuscula, reais
    with _trava_listagens:
        if len(_listagens) > 4096:
            _listagens.clear()
        _listagens[pasta] = (mtime, por_minuscula, reais)
    return por_minuscula, reais


def _percorrer(data: Path, caminho: str) -> tuple[str, str, bool] | None:
    """Segue o caminho segmento a segmento na listagem real das pastas.

    Devolve (caminho com a caixa real, caminho no disco, bateu exato?) ou None se não existe.
    Em disco que não distingue maiúsculas (Windows, macOS), a listagem é o único jeito de
    saber a caixa verdadeira (RN-15).
    """
    atual = str(data)
    reais: list[str] = []
    exato = True
    for segmento in caminho.split("/"):
        por_minuscula, nomes = _listar(atual)
        if segmento in nomes:
            real = segmento
        elif segmento.lower() in por_minuscula:
            real, exato = por_minuscula[segmento.lower()], False
        else:
            return None
        reais.append(real)
        atual = os.path.join(atual, real)
    return "/".join(reais), atual, exato


def _limpar(caminho: str) -> str | None:
    """Normaliza um caminho relativo a data/; None se vazio ou se escapa da raiz (passo 4)."""
    caminho = posixpath.normpath(caminho.replace("\\", "/")).lstrip("/")
    if caminho in ("", ".", "..") or caminho.startswith("../") or "\x00" in caminho:
        return None
    return caminho


def localizar(data: Path, caminho: str) -> Arquivo:
    """RN-12, passos 4 a 6: acha em data/ o arquivo de um caminho relativo."""
    limpo = _limpar(caminho)
    if limpo is None:
        return Arquivo(None, "invalido")
    achado = _percorrer(data, limpo)
    if achado is None or not os.path.isfile(achado[1]):
        return Arquivo(None, "ausente")
    return Arquivo(achado[0], "exato" if achado[2] else "caixa")


def localizar_pasta(data: Path, caminho: str) -> str | None:
    """Uma pasta dentro de data/, com a caixa real; None se não existe ou escapa da raiz."""
    limpo = _limpar(caminho)
    if limpo is None:
        return None
    achado = _percorrer(data, limpo)
    if achado is None or not os.path.isdir(achado[1]):
        return None
    return achado[0]


def caminho_do_alvo(origem: str, alvo: str) -> tuple[str | None, str]:
    """RN-12, passos 1 a 4: o alvo escrito no link → (caminho relativo a data/, fragmento).

    `origem` é o caminho do documento que contém o link, relativo a data/. Caminho None =
    inválido (vazio, ou sairia de data/). Não consulta o disco.
    """
    caminho, _, fragmento = alvo.partition("#")  # 1. separar o fragmento
    caminho = urllib.parse.unquote(caminho).replace("\\", "/")  # 2. decodificar %XX; \ → /
    if not caminho or "\x00" in caminho:
        return None, fragmento
    # 3. resolver em relação à pasta do documento de origem; normalizar . e ..
    resolvido = posixpath.normpath(posixpath.join(posixpath.dirname(origem), caminho))
    if resolvido.startswith(("../", "/")) or resolvido in ("..", "."):  # 4. saiu de data/
        return None, fragmento
    return resolvido, fragmento


def resolver_link(data: Path, origem: str, alvo: str) -> tuple[Arquivo, str]:
    """RN-12 completa: do alvo escrito no link ao arquivo em data/ → (arquivo, fragmento)."""
    resolvido, fragmento = caminho_do_alvo(origem, alvo)
    if resolvido is None:
        return Arquivo(None, "invalido"), fragmento
    return localizar(data, resolvido), fragmento  # 5 e 6


# ----------------------------------------------------------------------------- RN-13


@dataclass(frozen=True)
class Destino:
    pagina: int  # 1 = primeira
    resolucao: str  # exato | normalizado | prefixo | pagina | primeira_pagina
    nome_real: str | None = None  # nome existente no PDF que atendeu (pode diferir do pedido)
    x: float | None = None  # ponto na página, em coordenadas do PDF (origem embaixo, à esquerda)
    y: float | None = None

    def como_dict(self) -> dict:
        return asdict(self)


def normalizar(nome: str) -> str:
    """RN-13, nível 2: o separador legado vale como hífen."""
    for sep in SEPARADORES_LEGADOS:
        nome = nome.replace(sep, "-")
    return nome


def _coordenada(valor: float | None) -> float | None:
    """Coordenada de um destino, ou None para "sem coordenada".

    Um 0 seria a borda da folha, que não é alvo de ninguém: vale como "sem coordenada", e o
    visualizador abre no topo da página, encostado à esquerda.
    """
    return None if valor is None or abs(valor) < 0.01 else valor


class _Nomes:
    """Destinos nomeados de um PDF: {nome: (página, x, y)}."""

    __slots__ = ("exatos", "normalizados", "paginas")

    def __init__(self, caminho: str):
        self.paginas, destinos = leitura_pdf.destinos_nomeados(caminho)
        self.exatos: dict[str, tuple[int, float | None, float | None]] = {
            nome: (pagina, _coordenada(x), _coordenada(y))
            for nome, (pagina, x, y) in destinos.items()
        }
        self.normalizados: dict[str, str] = {}
        for nome in self.exatos:
            self.normalizados.setdefault(normalizar(nome), nome)


_nomes: OrderedDict[tuple[str, int, int], _Nomes] = OrderedDict()
_trava_nomes = threading.Lock()
_MAX_DOCUMENTOS_EM_MEMORIA = 128


def _chave(arquivo: Path) -> tuple[str, int, int]:
    """(caminho, mtime, bytes): arquivo trocado em data/ invalida o que estava guardado."""
    st = arquivo.stat()
    return (str(arquivo), st.st_mtime_ns, st.st_size)


def _nomes_guardados(chave: tuple[str, int, int]) -> _Nomes | None:
    with _trava_nomes:
        if chave in _nomes:
            _nomes.move_to_end(chave)
            return _nomes[chave]
    return None


def _nomes_de(arquivo: Path) -> _Nomes:
    """Todos os destinos do PDF, lidos na primeira vez e guardados."""
    chave = _chave(arquivo)
    guardado = _nomes_guardados(chave)
    if guardado is not None:
        return guardado
    nomes = _Nomes(str(arquivo))
    with _trava_nomes:
        _nomes[chave] = nomes
        while len(_nomes) > _MAX_DOCUMENTOS_EM_MEMORIA:
            _nomes.popitem(last=False)
    return nomes


def _ordem_de_leitura(item: tuple[str, tuple[int, float | None, float | None]]):
    _nome, (pagina, _x, y) = item
    # menor página; na mesma página, o mais alto (y maior, com a origem embaixo)
    return (pagina, -(y if y is not None else float("inf")), _nome)


def resolver_destino(arquivo: Path, nome: str) -> Destino:
    """RN-13: exato → normalizado → prefixo → primeira página."""
    if not nome:
        return Destino(1, "pagina")  # link sem destino nem página: página 1, sem aviso
    return _na_tabela(_nomes_de(arquivo), nome)


def _na_tabela(nomes: _Nomes, nome: str) -> Destino:
    """RN-13 sobre a tabela de destinos já lida do PDF."""
    if not nome:
        return Destino(1, "pagina")

    def achado(real: str, resolucao: str) -> Destino:
        pagina, x, y = nomes.exatos[real]
        return Destino(pagina, resolucao, real, x, y)

    if nome in nomes.exatos:  # 1. exato
        return achado(nome, "exato")
    pedido = normalizar(nome)
    if pedido in nomes.normalizados:  # 2. normalizado (nos dois lados)
        return achado(nomes.normalizados[pedido], "normalizado")
    candidatos = [
        (real, nomes.exatos[real])
        for norm, real in nomes.normalizados.items()
        if norm.startswith(pedido)
    ]
    if candidatos:  # 3. prefixo
        real, _ = min(candidatos, key=_ordem_de_leitura)
        return achado(real, "prefixo")
    return Destino(1, "primeira_pagina")  # 4. com aviso ao usuário


def resolver_em_lote(arquivo: Path, pedidos: list[str]) -> dict[str, Destino]:
    """RN-13 para vários nomes do mesmo PDF, lendo a tabela de destinos uma vez só.

    É o que a varredura usa para preencher a tabela `destinos` do índice (RN-09). Não guarda
    a tabela em memória: a varredura passa por milhares de documentos, um de cada vez.
    """
    nomes = _nomes_guardados(_chave(arquivo)) or _Nomes(str(arquivo))
    return {nome: _na_tabela(nomes, nome) for nome in pedidos}


def paginas_do_pdf(arquivo: Path) -> int:
    return _nomes_de(arquivo).paginas


def resolver_pagina(arquivo: Path, indice: int) -> Destino:
    """Link GoToR com número de página: o PDF conta de 0, a tela de 1 (RN-13)."""
    nomes = _nomes_de(arquivo)
    return Destino(min(max(indice + 1, 1), max(nomes.paginas, 1)), "pagina")
