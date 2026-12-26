"""Atualização do acervo: comparar, receber, conferir, trocar e desfazer.

Única parte do módulo que grava no acervo. Uma operação por vez, em qualquer processo:

    atualizar   manuais enviados pelo navegador;
    voltar      devolve ao acervo uma revisão guardada;
    retirar     tira um manual do acervo (a pasta fica guardada);
    verificar   relê o acervo e atualiza a busca;
    copiar      manda ao R2 o que ainda não está lá.

A troca é sempre do manual inteiro e por renomeação, no mesmo disco. O manual que sai fica em
`substituidos/`. Se algo falhar antes da troca, o acervo continua como estava.

Ao lado do acervo:

    acervo/               os manuais em uso
    preparo/<id>/         o que está chegando
    substituidos/<id>/    o que saiu, para poder voltar
    atualizacoes/<id>.json  o que foi feito, por quem e quando; o último é a operação em curso
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from app.shared.core.trava import Trava, trava

from . import catalogo, completar, extracao, falhas, indice, origem, varredura

log = logging.getLogger("manuais")

FOLGA_BYTES = 50 * 1024 * 1024  # livre no disco, além do que se copia
ENVIO_PARADO = 30 * 60  # segundos sem receber nada: o envio foi abandonado
PARTIDA = 60  # segundos para o processo da operação começar
ESPERA_PELA_VARREDURA = 30 * 60
INSISTIR = 20.0  # segundos: no Windows, um PDF aberto impede mover a pasta
PASTA_RAIZ_GUARDADA = "_raiz"

# situação → marcado por padrão
SITUACOES = {
    "novo": True,
    "mais_recente": True,
    "igual": False,
    "mais_antigo": False,
    "diferente": False,  # sem data para comparar, ou mesma revisão com arquivos diferentes
}
RECEBENDO = "recebendo"
FIM = ("concluida", "erro", "cancelada")


class ErroDeAtualizacao(Exception):
    """Impede a operação; a mensagem é mostrada a quem pediu."""


class Ocupado(ErroDeAtualizacao):
    """Já há uma operação em curso."""


class NaoExiste(ErroDeAtualizacao):
    """Operação, revisão guardada ou manual que não existe."""


@dataclass(frozen=True)
class Lugar:
    """O acervo, o índice e as pastas de trabalho ao lado do acervo."""

    data: Path
    index: Path

    @classmethod
    def de(cls, data: Path, index: Path) -> Lugar:
        return cls(Path(data).resolve(), Path(index).resolve())

    @property
    def preparo(self) -> Path:
        return self.data.parent / "preparo"

    @property
    def substituidos(self) -> Path:
        return self.data.parent / "substituidos"

    def pasta_guardada(self, id_: str) -> Path | None:
        """O que saiu do acervo na operação `id_`, se ainda estiver guardado."""
        pasta = self.substituidos / id_
        return pasta if _id_valido(id_) and pasta.is_dir() else None

    @property
    def registros(self) -> Path:
        return self.data.parent / "atualizacoes"

    @property
    def trava(self) -> Trava:
        """Presa enquanto uma operação roda."""
        return trava(self.registros / ".trava")

    @property
    def porteira(self) -> Trava:
        """Presa só no instante de começar uma operação ou de receber um lote."""
        return trava(self.registros / ".porteira")


# ----------------------------------------------------------------------------- arquivos


def _insistir(acao: Callable[[], None]) -> None:
    """Repete enquanto o arquivo estiver em uso por quem está lendo um manual."""
    limite = time.monotonic() + INSISTIR
    while True:
        try:
            return acao()
        except PermissionError:
            if time.monotonic() >= limite:
                raise
            time.sleep(0.2)


def _mover(de: Path, para: Path) -> None:
    para.parent.mkdir(parents=True, exist_ok=True)
    try:
        _insistir(lambda: os.rename(de, para))
    except PermissionError as erro:
        raise ErroDeAtualizacao(
            "o manual está aberto em outro programa; feche-o e tente de novo"
        ) from erro


def listagem(pasta: Path) -> tuple[dict[str, int], float | None]:
    """({caminho em minúsculas: bytes}, data do PDF mais novo) de uma pasta de manual, sem o que
    foi completado com a revisão anterior."""
    itens: dict[str, int] = {}
    recente: float | None = None
    for raiz, pastas, nomes in os.walk(pasta):
        pastas[:] = [p for p in pastas if origem.visivel(p)]
        for nome in nomes:
            if not origem.visivel(nome):
                continue
            st = os.stat(os.path.join(raiz, nome))
            relativo = os.path.relpath(os.path.join(raiz, nome), pasta).replace(os.sep, "/")
            itens[relativo.lower()] = st.st_size
            if nome.lower().endswith(".pdf"):
                recente = max(recente or 0, st.st_mtime)
    return completar.sem_os_completados(itens), recente


def pastas_de_manual(data: Path) -> list[str]:
    try:
        return sorted(
            p.name
            for p in data.iterdir()
            if p.is_dir() and origem.visivel(p.name) and p.name != catalogo.PASTA_VERSION
        )
    except OSError:
        return []


# ----------------------------------------------------------------------------- registros


def _agora() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def _idade(iso: str) -> float:
    try:
        return (dt.datetime.now(dt.UTC) - dt.datetime.fromisoformat(iso)).total_seconds()
    except ValueError:
        return float("inf")


def _id_valido(id_: str) -> bool:
    return bool(re.fullmatch(r"\d{8}-\d{6}-\d{6}", id_))


def gravar(lugar: Lugar, reg: dict) -> None:
    reg["atualizado_em"] = _agora()
    lugar.registros.mkdir(parents=True, exist_ok=True)
    destino = lugar.registros / f"{reg['id']}.json"
    temporario = destino.with_suffix(f".{os.getpid()}-{threading.get_ident()}.tmp")
    temporario.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    _insistir(lambda: os.replace(temporario, destino))


def ler(lugar: Lugar, id_: str) -> dict:
    if not _id_valido(id_):
        raise NaoExiste("Atualização não encontrada.")
    arquivo = lugar.registros / f"{id_}.json"
    limite = time.monotonic() + 2
    while True:
        try:
            return json.loads(arquivo.read_text(encoding="utf-8"))
        except FileNotFoundError as erro:
            raise NaoExiste("Atualização não encontrada.") from erro
        except (OSError, ValueError):  # trocado neste instante, no Windows
            if time.monotonic() >= limite:
                raise
            time.sleep(0.05)


def historico(lugar: Lugar, limite: int = 10) -> list[dict]:
    """As operações mais recentes primeiro."""
    try:
        ids = sorted((p.stem for p in lugar.registros.glob("*.json")), reverse=True)
    except OSError:
        return []
    lidos = []
    for id_ in ids:
        if len(lidos) >= limite:
            break
        if _id_valido(id_):
            with contextlib.suppress(OSError, ValueError, NaoExiste):
                lidos.append(ler(lugar, id_))
    return lidos


def _abandonada(lugar: Lugar, reg: dict) -> bool:
    """Ficou aberta, mas ninguém mais cuida dela."""
    if reg["estado"] in FIM:
        return False
    if reg["estado"] == RECEBENDO:
        return _idade(reg["atualizado_em"]) > ENVIO_PARADO
    if reg["estado"] == "iniciando" and _idade(reg["atualizado_em"]) <= PARTIDA:
        return False  # o processo dela ainda não pegou a trava
    return not lugar.trava.presa()


def em_curso(lugar: Lugar) -> dict | None:
    """A operação que ocupa o acervo agora."""
    ultimas = historico(lugar, 1)
    if ultimas and ultimas[0]["estado"] not in FIM and not _abandonada(lugar, ultimas[0]):
        return ultimas[0]
    return None


def _abrir(lugar: Lugar, tipo: str, usuario: dict, **campos) -> dict:
    """Registra a operação, se nenhuma outra estiver em curso. Exige a porteira."""
    ultimas = historico(lugar, 1)
    if ultimas and ultimas[0]["estado"] not in FIM:
        if not _abandonada(lugar, ultimas[0]):
            raise Ocupado("Há outra atualização dos manuais em curso.")
        recuperar(lugar)
    # um comando do servidor (cópia no R2) também ocupa o acervo, sem registro
    if not lugar.trava.acquire(timeout=5):
        raise Ocupado("O acervo dos manuais está em uso por um comando no servidor.")
    lugar.trava.release()
    shutil.rmtree(lugar.preparo, ignore_errors=True)  # sobra de uma operação que caiu
    agora = dt.datetime.now(dt.UTC)
    reg = {
        "id": f"{agora:%Y%m%d-%H%M%S-%f}",  # a ordem dos nomes é a das operações
        "tipo": tipo,
        "estado": "iniciando",
        "usuario": usuario,
        "criado_em": _agora(),
        "fim": "",
        "manuais": [],
        "manual": "",
        "feitos": 0,
        "total": 0,
        "novos": [],
        "substituidos": [],
        "retirados": [],
        "falhas": [],
        "avisos": [],
        "troca": None,
        **campos,
    }
    gravar(lugar, reg)
    return reg


@contextlib.contextmanager
def _porteira(lugar: Lugar) -> Iterator[None]:
    if not lugar.porteira.acquire(timeout=10):
        raise Ocupado("Há outra atualização dos manuais em curso.")
    try:
        yield
    finally:
        lugar.porteira.release()


# ----------------------------------------------------------------------------- comparação


def _numero(rotulo: str) -> int:
    m = re.search(r"\d+", rotulo or "")
    return int(m.group()) if m else 0


def comparar(atual: catalogo.Revisao, nova: catalogo.Revisao, mesmos: Callable[[], bool]) -> str:
    """Pela data da revisão e, na mesma data, pelo número do rótulo."""
    if atual.data and nova.data and not atual.aprox and not nova.aprox:
        a, n = (atual.data, _numero(atual.rotulo)), (nova.data, _numero(nova.rotulo))
        if n != a:
            return "mais_recente" if n > a else "mais_antigo"
    return "igual" if mesmos() else "diferente"


def rotulo(rev: catalogo.Revisao) -> str:
    data = ("≈ " if rev.aprox else "") + rev.data_br if rev.data else ""
    return " · ".join(x for x in (rev.rotulo, data) if x) or "revisão não informada"


def _por_extenso(rev: catalogo.Revisao) -> str:
    """'Rev. 10, 25/04/2016': como a marca de um documento completado aparece."""
    return rotulo(rev).replace(" · ", ", ")


def _livre(lugar: Lugar) -> int:
    pasta = lugar.data
    while not pasta.exists():
        pasta = pasta.parent
    return shutil.disk_usage(pasta).free


def comparar_com_o_acervo(lugar: Lugar, trazido: origem.Origem) -> dict:
    """O que muda, manual a manual. Não grava nada."""
    atuais = {origem.chave(p): p for p in pastas_de_manual(lugar.data)}
    raiz = catalogo.Raiz.ler(lugar.data)
    manuais = []
    for nome, fonte in sorted(trazido.fontes.items()):
        pasta = atuais.get(origem.chave(nome))
        de = None
        if pasta is None:
            situacao = "novo"
        else:
            itens, recente = listagem(lugar.data / pasta)
            rev = catalogo.revisao_do_manual(lugar.data, pasta, recente)
            de = rotulo(rev)
            situacao = comparar(rev, fonte.revisao, lambda i=itens, f=fonte: i == f.listagem())
        final = pasta or nome  # o manual mantém o nome que já tem no acervo
        descricao = raiz.descricao(final)
        if descricao == final:
            descricao = trazido.raiz_xml.descricao(final)
        manuais.append(
            {
                "nome": nome,
                "pasta": final,
                "descricao": "" if descricao == final else descricao,
                "situacao": situacao,
                "de": de,
                "para": rotulo(fonte.revisao),
                "bytes": fonte.bytes,
                "arquivos": len(fonte.arquivos),
                "marcado": SITUACOES[situacao],
            }
        )
    return {
        "manuais": manuais,
        "discos": trazido.discos,
        "avisos": trazido.avisos,
        "livre": max(_livre(lugar) - FOLGA_BYTES, 0),
    }


# ----------------------------------------------------------------------------- envio


def iniciar(
    lugar: Lugar, usuario: dict, trazido: origem.Origem, escolhidos: Iterable[str], de: str
) -> dict:
    """Abre o envio dos manuais escolhidos → {id, arquivos}: posições a mandar, em ordem."""
    escolhidos = set(escolhidos)
    plano = [m for m in comparar_com_o_acervo(lugar, trazido)["manuais"] if m["nome"] in escolhidos]
    if not plano:
        raise ErroDeAtualizacao("Escolha pelo menos um manual.")
    total = sum(m["bytes"] for m in plano)
    if total + FOLGA_BYTES > _livre(lugar):
        raise ErroDeAtualizacao(
            f"Espaço livre insuficiente: o envio tem {total / 1e6:.0f} MB e há "
            f"{_livre(lugar) / 1e6:.0f} MB livres no disco dos manuais."
        )
    lista: list[dict] = []
    for m in plano:
        fonte = trazido.fontes[m["nome"]]
        for caminho, a in fonte.arquivos.items():
            lista.append(_item(a, f"manuais/{m['pasta']}/{caminho}"))
        if fonte.version_txt:
            lista.append(_item(fonte.version_txt, f"version/{m['pasta']}.txt"))
        for n, antiga in enumerate(fonte.anteriores):
            for caminho, a in antiga.arquivos.items():
                lista.append(_item(a, f"anteriores/{m['pasta']}/{n}/{caminho}"))
        m["anteriores"] = [_por_extenso(f.revisao) for f in fonte.anteriores]
    lista += [_item(a, f"raiz/{nome}") for nome, a in trazido.raiz.items()]
    with _porteira(lugar):
        reg = _abrir(
            lugar,
            "atualizar",
            usuario,
            estado=RECEBENDO,
            de=" e ".join(f"DVD {d}" for d in trazido.discos) or de[:200],
            manuais=[
                {k: m[k] for k in ("pasta", "situacao", "de", "para", "bytes", "anteriores")}
                for m in plano
            ],
            total=sum(i["bytes"] for i in lista),
        )
        try:
            pasta = lugar.preparo / reg["id"]
            pasta.mkdir(parents=True)
            (pasta / "lista.json").write_text(
                json.dumps({str(i["indice"]): i for i in lista}, ensure_ascii=False),
                encoding="utf-8",
            )
            for item in lista:  # um arquivo vazio não chega em lote nenhum
                if item["bytes"] == 0:
                    alvo = pasta / item["destino"]
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    alvo.touch()
        except OSError:
            _encerrar(lugar, reg, "erro")
            raise
    return {"id": reg["id"], "arquivos": [i["indice"] for i in lista if i["bytes"]]}


def _item(a: origem.Arquivo, destino: str) -> dict:
    return {"indice": a.indice, "bytes": a.bytes, "mtime": a.mtime, "destino": destino}


def _lista(lugar: Lugar, id_: str) -> dict[str, dict]:
    return json.loads((lugar.preparo / id_ / "lista.json").read_text(encoding="utf-8"))


def _recebendo(lugar: Lugar, id_: str) -> dict:
    reg = ler(lugar, id_)
    if reg["estado"] != RECEBENDO:
        raise Ocupado("Este envio já terminou ou foi cancelado.")
    return reg


def receber(lugar: Lugar, id_: str, partes: Iterable[tuple[int, int, bytes]]) -> dict:
    """Grava pedaços de arquivos: (posição na lista, início, conteúdo).

    Repetir um lote é seguro: o pedaço vai para o mesmo lugar. Um pedaço que deixaria um
    buraco ou passaria do tamanho declarado é recusado.
    """
    with _porteira(lugar):
        reg = _recebendo(lugar, id_)
        lista = _lista(lugar, id_)
        for indice_, inicio, conteudo in partes:
            item = lista.get(str(indice_))
            if item is None:
                raise ErroDeAtualizacao("Arquivo fora da lista deste envio.")
            alvo = lugar.preparo / id_ / item["destino"]
            tem = alvo.stat().st_size if alvo.exists() else 0
            fim = inicio + len(conteudo)
            if inicio < 0 or inicio > tem or fim > item["bytes"]:
                raise ErroDeAtualizacao("Pedaço de arquivo fora do lugar. Comece o envio de novo.")
            alvo.parent.mkdir(parents=True, exist_ok=True)
            with open(alvo, "r+b" if alvo.exists() else "wb") as arq:
                arq.seek(inicio)
                arq.write(conteudo)
            if fim == item["bytes"] and item["mtime"] > 0:
                os.utime(alvo, (item["mtime"], item["mtime"]))
            reg["feitos"] += max(fim - tem, 0)
        gravar(lugar, reg)
    return reg


def concluir(lugar: Lugar, id_: str, disparar: Callable[[Lugar, dict], None]) -> dict:
    """Todos os arquivos chegaram: a conferência e a troca seguem num processo à parte."""
    with _porteira(lugar):
        reg = _recebendo(lugar, id_)
        pasta = lugar.preparo / id_
        for item in _lista(lugar, id_).values():
            alvo = pasta / item["destino"]
            if not alvo.is_file() or alvo.stat().st_size != item["bytes"]:
                raise ErroDeAtualizacao("Faltam arquivos neste envio.")
        reg.update(estado="iniciando", feitos=0, total=0)
        gravar(lugar, reg)
    _disparar(lugar, reg, disparar)
    return reg


def cancelar(lugar: Lugar, id_: str) -> dict:
    with _porteira(lugar):
        reg = _recebendo(lugar, id_)
        _encerrar(lugar, reg, "cancelada")
    return reg


def _encerrar(lugar: Lugar, reg: dict, estado: str) -> None:
    shutil.rmtree(lugar.preparo / reg["id"], ignore_errors=True)
    reg.update(estado=estado, fim=_agora(), manual="", troca=None)
    gravar(lugar, reg)


# ----------------------------------------------------------------------------- pedidos


def _disparar(lugar: Lugar, reg: dict, disparar: Callable[[Lugar, dict], None]) -> None:
    try:
        disparar(lugar, reg)
    except OSError as erro:
        log.exception("não foi possível iniciar a atualização dos manuais")
        reg["falhas"].append(["", "o servidor não conseguiu iniciar a atualização"])
        _encerrar(lugar, reg, "erro")
        raise ErroDeAtualizacao("O servidor não conseguiu iniciar a atualização.") from erro


def pedir(
    lugar: Lugar, tipo: str, usuario: dict, disparar: Callable[[Lugar, dict], None], **campos
) -> dict:
    """Começa uma operação que não depende de envio: verificar, voltar, retirar ou copiar."""
    if tipo == "retirar" and campos["pasta"] not in pastas_de_manual(lugar.data):
        raise NaoExiste("Este manual não está no acervo.")
    if tipo == "voltar":
        _guardado(lugar, campos["guardado"], campos["pasta"])
    with _porteira(lugar):
        reg = _abrir(lugar, tipo, usuario, **campos)
    _disparar(lugar, reg, disparar)
    return reg


def disparar_processo(lugar: Lugar, reg: dict) -> None:
    """Roda a operação fora do servidor: a leitura dos PDFs não pesa nas outras telas, e a
    operação termina mesmo se o servidor reiniciar."""
    comando = [
        sys.executable, "-m", "scripts.manuais.operar", reg["id"],
        "--acervo", str(lugar.data), "--indice", str(lugar.index),
    ]  # fmt: skip
    opcoes: dict = {}
    if os.name == "nt":
        opcoes["creationflags"] = (
            subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        opcoes["start_new_session"] = True
    with open(lugar.registros / f"{reg['id']}.log", "wb") as saida:
        processo = subprocess.Popen(  # noqa: S603 (só valores do próprio servidor)
            comando,
            cwd=Path(__file__).resolve().parents[3],
            stdin=subprocess.DEVNULL,
            stdout=saida,
            stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONUTF8": "1"},
            **opcoes,
        )
    # alguém precisa esperar o filho, ou ele fica como processo morto no Linux
    threading.Thread(target=processo.wait, daemon=True).start()


# ----------------------------------------------------------------------------- guardados


def _guardado(lugar: Lugar, id_: str, pasta: str) -> Path:
    if _id_valido(id_) and any(
        g["id"] == id_ and g["pasta"] == pasta for g in guardados(lugar, medir=False)
    ):
        return lugar.substituidos / id_ / pasta
    raise NaoExiste("Esta revisão não está mais guardada.")


def guardados(lugar: Lugar, *, medir: bool = True) -> list[dict]:
    """As pastas que saíram do acervo, da mais recente para a mais antiga."""
    lista = []
    try:
        operacoes = sorted((p for p in lugar.substituidos.iterdir() if p.is_dir()), reverse=True)
    except OSError:
        return []
    for op in operacoes:
        if not _id_valido(op.name):
            continue
        for pasta in pastas_de_manual(op):
            if pasta == PASTA_RAIZ_GUARDADA:
                continue
            item = {"id": op.name, "pasta": pasta, "quando": _quando(op.name)}
            if medir:
                itens, recente = listagem(op / pasta)
                rev = catalogo.revisao_do_manual(op, pasta, recente)
                item.update(revisao=rotulo(rev), bytes=sum(itens.values()))
            lista.append(item)
    return lista


def _quando(id_: str) -> str:
    return dt.datetime.strptime(id_[:15], "%Y%m%d-%H%M%S").replace(tzinfo=dt.UTC).isoformat()


def apagar_guardado(lugar: Lugar, id_: str, pasta: str) -> None:
    """Libera o espaço de uma revisão guardada. Não tem volta."""
    with _porteira(lugar):
        if em_curso(lugar):
            raise Ocupado("Há outra atualização dos manuais em curso.")
        alvo = _guardado(lugar, id_, pasta)
        try:
            _insistir(lambda: shutil.rmtree(alvo))
        except OSError as erro:
            raise ErroDeAtualizacao("Não foi possível apagar agora. Tente de novo.") from erro
        (alvo.parent / catalogo.PASTA_VERSION / f"{pasta}.txt").unlink(missing_ok=True)
        if not pastas_de_manual(alvo.parent):
            shutil.rmtree(alvo.parent, ignore_errors=True)


# ----------------------------------------------------------------------------- operação


def recuperar(lugar: Lugar) -> list[dict]:
    """Arruma o que uma operação interrompida deixou → as que ficaram sem atualizar a busca.

    Se a queda foi entre tirar o manual antigo e pôr o novo, o antigo volta ao lugar.
    """
    sem_busca = []
    for reg in historico(lugar, 5):
        if reg["estado"] in FIM or not _abandonada(lugar, reg):
            continue
        if reg.get("troca"):
            pasta = reg["troca"]
            guarda = lugar.substituidos / reg["id"]
            if not (lugar.data / pasta).exists() and (guarda / pasta).is_dir():
                _mover(guarda / pasta, lugar.data / pasta)
                txt = guarda / catalogo.PASTA_VERSION / f"{pasta}.txt"
                if txt.is_file():
                    _mover(txt, lugar.data / catalogo.PASTA_VERSION / txt.name)
        if reg["estado"] == RECEBENDO:
            _encerrar(lugar, reg, "cancelada")
            continue
        if reg["novos"] or reg["substituidos"] or reg["retirados"] or reg.get("troca"):
            sem_busca.append(reg)
        reg["falhas"].append([reg["manual"], "interrompida: o servidor parou"])
        _encerrar(lugar, reg, "erro")
    return sem_busca


def recuperar_na_partida(lugar: Lugar, disparar: Callable[[Lugar, dict], None]) -> None:
    """Ao iniciar o servidor. Com vários processos, só o primeiro encontra algo a fazer."""
    if not lugar.registros.is_dir():
        return
    with _porteira(lugar):
        sem_busca = recuperar(lugar)
        if not sem_busca:
            return
        reg = _abrir(lugar, "verificar", {"id": "", "nome": "sistema"})
    _disparar(lugar, reg, disparar)


def executar(lugar: Lugar, id_: str, copiar: Callable[[Lugar, dict], str] | None = None) -> dict:
    """O corpo de uma operação, no processo dela. `copiar` manda a cópia ao R2, se houver."""
    if not lugar.trava.acquire(timeout=10):
        raise Ocupado("Há outra atualização dos manuais em curso.")
    try:
        reg = ler(lugar, id_)
        if reg["estado"] != "iniciando":
            raise ErroDeAtualizacao("Esta operação já foi executada.")
        try:
            if reg["tipo"] != "copiar":
                _com_o_indice(lugar, reg)
            if copiar:
                reg.update(estado="copiando", manual="")
                gravar(lugar, reg)
                try:
                    reg["r2"] = copiar(lugar, reg)
                except Exception:  # a troca já valeu: a cópia fica para a próxima vez
                    log.exception("falha ao copiar os manuais para o R2")
                    reg["r2"] = "falhou"
                    (reg["falhas"] if reg["tipo"] == "copiar" else reg["avisos"]).append(
                        ["", "a cópia no R2 não terminou"]
                        if reg["tipo"] == "copiar"
                        else "A cópia no R2 não terminou. Use Copiar para o R2 para tentar de novo."
                    )
            _encerrar(lugar, reg, "erro" if _nada_feito(reg) else "concluida")
        except Exception as erro:
            log.exception("falha na atualização dos manuais")
            motivo = str(erro) if isinstance(erro, ErroDeAtualizacao) else type(erro).__name__
            reg["falhas"].append([reg["manual"], motivo])
            _encerrar(lugar, reg, "erro")
        return reg
    finally:
        lugar.trava.release()


def _nada_feito(reg: dict) -> bool:
    return bool(reg["falhas"]) and not (reg["novos"] or reg["substituidos"] or reg["retirados"])


def _com_o_indice(lugar: Lugar, reg: dict) -> None:
    trava_do_indice = varredura._trava(lugar.index)
    if not trava_do_indice.acquire(blocking=False):
        reg["estado"] = "aguardando"
        gravar(lugar, reg)
        if not trava_do_indice.acquire(timeout=ESPERA_PELA_VARREDURA):
            raise ErroDeAtualizacao("outra leitura do acervo não terminou")
    try:
        if reg["tipo"] == "atualizar":
            _trocar_pelos_enviados(lugar, reg)
        elif reg["tipo"] == "voltar":
            guarda = _guardado(lugar, reg["guardado"], reg["pasta"])
            txt = guarda.parent / catalogo.PASTA_VERSION / f"{reg['pasta']}.txt"
            _trocar(lugar, reg, reg["pasta"], guarda, txt if txt.is_file() else None)
            if not pastas_de_manual(guarda.parent):
                shutil.rmtree(guarda.parent, ignore_errors=True)
        elif reg["tipo"] == "retirar":
            _trocar(lugar, reg, reg["pasta"], None, None)
        _reler(lugar, reg)
    finally:
        trava_do_indice.release()


def _trocar(lugar: Lugar, reg: dict, pasta: str, nova: Path | None, txt: Path | None) -> None:
    """Guarda o manual atual, se houver, e põe `nova` no lugar. Só renomeações."""
    atual, guarda = lugar.data / pasta, lugar.substituidos / reg["id"]
    txt_atual = lugar.data / catalogo.PASTA_VERSION / f"{pasta}.txt"
    reg.update(manual=pasta, troca=pasta)
    gravar(lugar, reg)  # antes de mexer: é daqui que `recuperar` sabe o que desfazer
    havia = atual.is_dir()
    if havia:
        _mover(atual, guarda / pasta)
    if nova is not None:
        try:
            _mover(nova, atual)
        except (OSError, ErroDeAtualizacao):
            if havia:
                _mover(guarda / pasta, atual)
            reg["troca"] = None
            raise
    # a revisão declarada fora da pasta acompanha o manual
    if txt_atual.is_file():
        _mover(txt_atual, guarda / catalogo.PASTA_VERSION / txt_atual.name)
    if txt is not None:
        _mover(txt, txt_atual)
    chave = "retirados" if nova is None else "substituidos" if havia else "novos"
    reg[chave].append(pasta)
    reg["troca"] = None
    gravar(lugar, reg)


def _trocar_pelos_enviados(lugar: Lugar, reg: dict) -> None:
    preparo = lugar.preparo / reg["id"]
    lugar.data.mkdir(parents=True, exist_ok=True)
    reg["total"] = len(reg["manuais"])
    for n, m in enumerate(reg["manuais"]):
        pasta = m["pasta"]
        reg.update(estado="conferindo", manual=pasta, feitos=n)
        gravar(lugar, reg)
        copia = preparo / "manuais" / pasta
        try:
            _conferir(copia, lugar.data / pasta, reg, pasta)
            txt = preparo / "version" / f"{pasta}.txt"
            _completar(lugar, reg, m, copia, txt)
            _trocar(lugar, reg, pasta, copia, txt if txt.is_file() else None)
        except (OSError, ErroDeAtualizacao) as erro:
            motivo = erro.strerror if isinstance(erro, OSError) and erro.strerror else str(erro)
            reg["falhas"].append([pasta, motivo])
            reg["troca"] = None
            shutil.rmtree(copia, ignore_errors=True)
    if reg["novos"] or reg["substituidos"]:
        _trocar_raiz(lugar, reg, preparo / "raiz")


def _conferir(copia: Path, atual: Path, reg: dict, pasta: str) -> None:
    """Todo PDF é mesmo um PDF e bate com o MD5 que a Embraer declara.

    Um MD5 diferente só passa se o arquivo for igual ao que já está no acervo: há um defeito
    conhecido desses na própria mídia.
    """
    for raiz, _pastas, nomes in os.walk(copia):
        for nome in nomes:
            if not nome.lower().endswith(".pdf"):
                continue
            pdf = Path(raiz) / nome
            relativo = pdf.relative_to(copia)
            with open(pdf, "rb") as arq:
                if b"%PDF" not in arq.read(1024):
                    raise ErroDeAtualizacao(f"{relativo.as_posix()} não é um PDF")
            declarado = catalogo.ler_auxiliar(pdf).md5_declarado
            if not declarado:
                continue
            md5 = extracao.md5_do_arquivo(pdf)
            if md5.lower() == declarado.lower():
                continue
            antigo = atual / relativo
            if not antigo.is_file() or extracao.md5_do_arquivo(antigo) != md5:
                raise ErroDeAtualizacao(
                    f"{relativo.as_posix()} está diferente do que a Embraer declara (MD5)"
                )
            reg["avisos"].append(
                f"{pasta}/{relativo.as_posix()}: MD5 diferente do declarado, igual ao do "
                "acervo anterior (defeito conhecido da mídia)."
            )


def _completar(lugar: Lugar, reg: dict, m: dict, copia: Path, txt: Path) -> None:
    """Acrescenta à revisão que chega o que ela cita e não trouxe, tirado das mais antigas: a
    que está em uso e as outras gerações da mesma mídia."""
    pasta = m["pasta"]
    nova = catalogo.revisao_declarada(copia, txt)
    em_uso = catalogo.revisao_do_manual(lugar.data, pasta, None)
    fontes = [
        (lugar.preparo / reg["id"] / "anteriores" / pasta / str(n), revisao)
        for n, revisao in enumerate(m["anteriores"])
    ]
    if (lugar.data / pasta).is_dir() and not (em_uso.data and em_uso.data > nova.data):
        mais_antiga = bool(em_uso.data) and em_uso.data < nova.data
        fontes.insert(0, (lugar.data / pasta, _por_extenso(em_uso) if mais_antiga else ""))
    feitos, faltando = completar.completar(copia, fontes)
    if feitos:
        reg["avisos"].append(
            f"{pasta}: documentos que o sumário cita e não vieram, completados com a revisão "
            f"anterior e com o aviso em cada um: {len(feitos)}."
            + (f" Citados que continuam faltando: {faltando}." if faltando else "")
        )


def _cobertos(raiz: catalogo.Raiz, pastas: list[str]) -> set[str]:
    return {p for p in pastas if catalogo.tipo_e_pn(p)[0] in raiz.catids and raiz.descricao(p) != p}


def _trocar_raiz(lugar: Lugar, reg: dict, nova: Path) -> None:
    """Os XML da raiz dão nome e categoria aos manuais. Só entram se descreverem todos os que
    os atuais descrevem; senão um manual que não veio agora perderia o nome."""
    if not nova.is_dir():
        return
    pastas = pastas_de_manual(lugar.data)
    if not _cobertos(catalogo.Raiz.ler(lugar.data), pastas) <= _cobertos(
        catalogo.Raiz.ler(nova), pastas
    ):
        reg["avisos"].append("Os nomes e as categorias dos manuais foram mantidos.")
        return
    for nome in origem.ARQUIVOS_DA_RAIZ:
        fonte, alvo = nova / nome, lugar.data / nome
        if not fonte.is_file() or (alvo.is_file() and alvo.read_bytes() == fonte.read_bytes()):
            continue
        if alvo.is_file():
            _mover(alvo, lugar.substituidos / reg["id"] / PASTA_RAIZ_GUARDADA / nome)
        _mover(fonte, alvo)


def _reler(lugar: Lugar, reg: dict) -> None:
    """Atualiza catálogo, busca, links e códigos de falha. O andamento vai para o registro."""
    reg.update(estado="lendo", manual="", feitos=0, total=0)
    gravar(lugar, reg)
    antes = _links_ausentes(lugar)
    andamento = varredura.andamento(lugar.index)
    resultado: dict = {}
    fim = threading.Event()

    def acompanhar() -> None:
        while not fim.wait(1):
            reg.update(
                estado="ligando" if andamento.estado == "links" else "lendo",
                feitos=andamento.indexados,
                total=andamento.a_indexar,
            )
            gravar(lugar, reg)

    fio = threading.Thread(target=acompanhar, daemon=True)
    fio.start()
    try:
        varredura.varrer_com_trava(
            lugar.data, lugar.index, None, threading.Event(),
            lambda cat: resultado.update(catalogo=cat), lambda res: resultado.update(indice=res),
        )  # fmt: skip
        if "indice" not in resultado:
            raise ErroDeAtualizacao("a leitura do acervo falhou; use Verificar acervo")
        if falhas.precisa_gerar(lugar.data, lugar.index):
            falhas.gravar(lugar.data, lugar.index)
    finally:
        fim.set()
        fio.join()
    cat, res = resultado["catalogo"], resultado["indice"]
    reg["leitura"] = {
        "novos": cat.novos,
        "alterados": cat.alterados,
        "removidos": cat.removidos,
        "com_erro": len(res.erros),
        "md5_divergente": len(res.hash_divergente),
        "links_ausentes_antes": antes,
        "links_ausentes": _links_ausentes(lugar),
    }
    reg["avisos"] += [f"Não foi possível ler: {e}" for e in cat.erros]


def _links_ausentes(lugar: Lugar) -> int | None:
    if not (lugar.index / indice.ARQUIVO).exists():
        return None
    try:
        with contextlib.closing(indice.conectar(lugar.index)) as con:
            return con.execute("SELECT COUNT(*) FROM links WHERE resolucao = 'ausente'").fetchone()[0]
    except Exception:  # índice danificado ou ainda sem as tabelas
        return None


def situacao(lugar: Lugar, disparar: Callable[[Lugar, dict], None]) -> dict | None:
    """A operação em curso. Se a última caiu no meio, arruma antes de responder."""
    ultimas = historico(lugar, 1)
    if ultimas and _abandonada(lugar, ultimas[0]):
        with contextlib.suppress(Ocupado):
            recuperar_na_partida(lugar, disparar)
    return em_curso(lugar)
