"""
Carga inicial de uma oficina, com as planilhas preenchidas de docs/modelos_carga.

    python -m scripts.oficinas.carga inventario.xlsx panes.xlsx --autor <login> --teste
    python -m scripts.oficinas.carga inventario.xlsx panes.xlsx --autor <login>

Com `--teste`, a carga vai para o banco de teste (scripts/oficinas/banco_teste.py). Sem
ele, vai para o banco em uso: feche o sistema antes. As duas planilhas podem ir juntas ou
separadas, em qualquer ordem.

O programa confere tudo, mostra o que vai entrar e só grava se for digitada a palavra
CARREGAR. Com um erro em qualquer linha, nada é gravado. Antes de gravar, guarda uma cópia
do banco. Rodar de novo não duplica: o que já entrou é reconhecido.
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.oficinas.ambiente import ambiente_teste, banco_de  # noqa: E402

PALAVRA = "CARREGAR"
LIMITE_LISTA = 40


def _listar(titulo: str, linhas: list[str]) -> None:
    if linhas:
        print(f"\n{titulo} ({len(linhas)}):")
        for linha in linhas[:LIMITE_LISTA]:
            print(f"   {linha}")
        if len(linhas) > LIMITE_LISTA:
            print(f"   e mais {len(linhas) - LIMITE_LISTA}. A lista completa vai para um arquivo com --lista.")


def _totais(titulo: str, contagem) -> None:
    itens = [f"{total} {nome}" for nome, total in contagem.items() if total]
    if itens:
        print(f"\n{titulo}")
        for item in itens:
            print(f"   {item}")


def mostrar(r) -> None:
    print(f"\nOficina: {r.oficina} ({'já ativa' if r.ativa else 'ainda inativa'})")
    if r.erros:
        _listar("Corrija antes de carregar", r.erros)
        return
    _totais("Vai entrar:", r.novos)
    _totais("Já está no sistema e fica como está:", r.existentes)
    _totais("Fica só na planilha:", r.na_planilha)
    _totais("Situação dos controles que entram:", r.situacoes)
    _listar("Controles que entram vencidos. Compare com o controle da oficina", r.vencidos)
    _listar("Avisos", r.avisos)


def _gravar_lista(arquivo: Path, r) -> None:
    secoes = (("ERROS", r.erros), ("VENCIDOS", r.vencidos), ("AVISOS", r.avisos))
    texto = "\n\n".join("\n".join([titulo, *linhas]) for titulo, linhas in secoes if linhas)
    arquivo.write_text(texto + "\n", encoding="utf-8-sig")
    print(f"\nLista completa em {arquivo}")


async def executar(arquivos: list[Path], login: str, transferir: frozenset[str], lista: Path | None = None) -> int:
    from sqlalchemy import func, select, text
    from sqlalchemy.exc import OperationalError

    from app.bootstrap.config import get_settings
    from app.bootstrap.database import dispose_engine, get_engine, get_session_factory
    from app.modules.auth.models import Usuario
    from scripts.maintenance.limpar_dados_producao import copiar_banco
    from scripts.oficinas.gravacao_carga import carregar
    from scripts.oficinas.planilhas_carga import CargaError, ler

    async def carga(db):
        # Transação aberta à mão: sem ela, o primeiro SAVEPOINT dos serviços gravaria sozinho
        # no SQLite, e o ensaio deixaria restos.
        await db.execute(text("BEGIN IMMEDIATE"))
        autor = await db.scalar(select(Usuario).where(func.lower(Usuario.username) == login.lower(), Usuario.ativo))
        if autor is None:
            raise CargaError(f"Não há conta ativa com o login {login}.")
        return await carregar(db, planilhas, autor, transferir)

    url = get_settings().database_url
    get_engine().sync_engine.echo = False  # com APP_DEBUG ligado, o SQL esconderia a prévia
    print("Conferindo. Pode levar um minuto.")
    print(f"Banco: {url.rsplit('///', 1)[-1]}")
    try:
        planilhas = [ler(arquivo) for arquivo in arquivos]
        async with get_session_factory()() as db:
            try:
                ensaio = await carga(db)
            finally:
                await db.rollback()
        mostrar(ensaio)
        if lista:
            _gravar_lista(lista, ensaio)
        if ensaio.erros:
            print("\nNada foi gravado.")
            return 1
        if not any(ensaio.novos.values()):
            print("\nTudo o que está na planilha já está no sistema. Nada a gravar.")
            return 0

        try:
            resposta = await asyncio.to_thread(input, f"\nDigite {PALAVRA} para gravar: ")
        except EOFError:
            resposta = ""
        if resposta.strip() != PALAVRA:
            print("Nada foi gravado.")
            return 1

        print(f"Cópia do banco: {await asyncio.to_thread(copiar_banco, url, 'pre_carga')}")
        async with get_session_factory()() as db:
            try:
                final = await carga(db)
                if final.erros or final.novos != ensaio.novos:
                    await db.rollback()
                    print("O banco mudou depois da conferência. Nada foi gravado: rode de novo.")
                    return 1
                await db.commit()
            except BaseException:
                await db.rollback()
                raise
        print("Carga gravada.")
        return 0
    except CargaError as exc:
        print(f"\n{exc}\nNada foi gravado.")
        return 1
    except OperationalError as exc:
        if "no such" in str(exc.orig):
            print("\nEste banco ainda não tem as oficinas. Rode antes: python -m alembic upgrade head")
        elif "locked" in str(exc.orig):
            print("\nO banco está em uso. Feche o sistema e tente de novo. Nada foi gravado.")
        else:
            raise
        return 1
    finally:
        await dispose_engine()


def main() -> int:
    parser = argparse.ArgumentParser(description="Carga inicial de uma oficina.")
    parser.add_argument("planilhas", nargs="+", type=Path, help="uma ou as duas planilhas preenchidas")
    parser.add_argument("--autor", required=True, help="login de quem faz a carga: fica como autor dos registros")
    parser.add_argument("--teste", action="store_true", help="usa o banco de teste das duas oficinas")
    parser.add_argument("--transferir", default="", help="P/N que mudam de oficina, separados por vírgula")
    parser.add_argument("--lista", type=Path, help="arquivo de texto para a lista completa de erros e avisos")
    opcoes = parser.parse_args()

    if opcoes.teste:
        if not banco_de().is_file():
            sys.exit("Ainda não há banco de teste. Crie com: python -m scripts.oficinas.banco_teste")
        os.environ.update(ambiente_teste())  # antes de importar a aplicação
    transferir = frozenset(pn.strip().upper() for pn in opcoes.transferir.split(",") if pn.strip())
    return asyncio.run(executar(opcoes.planilhas, opcoes.autor, transferir, opcoes.lista))


if __name__ == "__main__":
    sys.exit(main())
