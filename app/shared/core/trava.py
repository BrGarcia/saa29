"""Trava que vale entre processos: dois servidores, o servidor e um script, dois fios.

Usa o bloqueio de arquivo do sistema operacional, solto sozinho se o processo morrer. Assim
uma queda no meio de uma atualização nunca deixa o acervo travado.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

if os.name == "nt":
    import msvcrt

    def _travar(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)

    def _soltar(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _travar(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _soltar(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)


class Trava:
    """O mesmo uso de `threading.Lock`. Pode ser pega num fio e solta em outro."""

    ESPERA = 0.1

    def __init__(self, arquivo: Path):
        self.arquivo = Path(arquivo)
        self._fios = threading.Lock()
        self._fd: int | None = None

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        limite = None if timeout is None or timeout < 0 else time.monotonic() + timeout
        if not self._fios.acquire(blocking, timeout if blocking and limite is not None else -1):
            return False
        try:
            self.arquivo.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.arquivo, os.O_RDWR | os.O_CREAT, 0o644)
        except BaseException:
            self._fios.release()
            raise
        while True:
            try:
                _travar(fd)
            except OSError:
                if blocking and (limite is None or time.monotonic() < limite):
                    time.sleep(self.ESPERA)
                    continue
                os.close(fd)
                self._fios.release()
                return False
            self._fd = fd
            return True

    def release(self) -> None:
        fd, self._fd = self._fd, None
        if fd is None:
            raise RuntimeError("a trava não está presa")
        try:
            _soltar(fd)
        finally:
            os.close(fd)
            self._fios.release()

    def presa(self) -> bool:
        """Alguém está com ela, neste processo ou em outro?"""
        if self.acquire(blocking=False):
            self.release()
            return False
        return True

    def __enter__(self) -> Trava:
        self.acquire()
        return self

    def __exit__(self, *_erro) -> None:
        self.release()


_travas: dict[Path, Trava] = {}
_guarda = threading.Lock()


def trava(arquivo: Path) -> Trava:
    """A trava deste arquivo; a mesma para todos os fios deste processo."""
    arquivo = Path(arquivo).resolve()
    with _guarda:
        return _travas.setdefault(arquivo, Trava(arquivo))
