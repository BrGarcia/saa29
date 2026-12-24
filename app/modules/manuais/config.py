"""Coleções, categorias e rodapé de impressão. Onde ficam o acervo e o índice: `Settings`."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

PASTA_CONFIG = Path(__file__).resolve().parents[3] / "config" / "manuais"
PREFIXO = "/manuais"  # endereço das telas do módulo

COLECOES = ("manutencao", "operacional", "boletins")
ROTULO_COLECAO = {
    "manutencao": "Manutenção",
    "operacional": "Operacional",
    "boletins": "Boletins",
}
CATEGORIA_OUTROS = "Outros"


def ler_texto(caminho: Path) -> str:
    """RN-07: UTF-8 e, falhando, cp1252; erro de decodificação nunca interrompe."""
    bruto = caminho.read_bytes()
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            return bruto.decode(codificacao)
        except UnicodeDecodeError:
            pass
    return bruto.decode("latin-1", "replace")


@dataclass(frozen=True)
class Categoria:
    catid: str
    nome: str
    ordem: int
    colecao: str


@dataclass
class Categorias:
    """config/categorias.toml — RN-04."""

    por_catid: dict[str, Categoria] = field(default_factory=dict)
    catid_por_tipo: dict[str, str] = field(default_factory=dict)

    @classmethod
    def carregar(cls, caminho: Path | None = None) -> Categorias:
        caminho = caminho or PASTA_CONFIG / "categorias.toml"
        if not caminho.exists():
            return cls.padrao()
        dados = tomllib.loads(ler_texto(caminho))
        por_catid = {}
        for catid, c in dados.get("categoria", {}).items():
            colecao = c.get("colecao", "manutencao")
            if colecao not in COLECOES:
                raise ValueError(
                    f"{caminho.name}: coleção desconhecida '{colecao}' na categoria {catid} "
                    f"(use {', '.join(COLECOES)})"
                )
            por_catid[str(catid)] = Categoria(
                str(catid), c.get("nome", f"Categoria {catid}"), int(c.get("ordem", 99)), colecao
            )
        catid_por_tipo = {
            tipo: str(t["categoria"])
            for tipo, t in dados.get("tipo", {}).items()
            if "categoria" in t
        }
        return cls(por_catid, catid_por_tipo)

    @classmethod
    def padrao(cls) -> Categorias:
        """Padrão da RN-04: 7 → Operacional, 4 → Boletins, demais → Manutenção."""
        por_catid = {
            str(n): Categoria(
                str(n),
                f"Categoria {n}",
                n,
                {7: "operacional", 4: "boletins"}.get(n, "manutencao"),
            )
            for n in range(1, 8)
        }
        return cls(por_catid, {"5NPO_ALX": "4"})

    def de(self, tipo: str, catid_da_midia: str | None) -> Categoria:
        """Categoria de um tipo de manual: remanejamento > manual_type.xml > Outros."""
        catid = self.catid_por_tipo.get(tipo, catid_da_midia)
        if catid is not None and str(catid) in self.por_catid:
            return self.por_catid[str(catid)]
        return Categoria("?", CATEGORIA_OUTROS, 999, "manutencao")


AVISO_IMPRESSAO = "CÓPIA NÃO CONTROLADA — válida só na data da impressão"


@dataclass(frozen=True)
class Impressao:
    """config/manuais/impressao.toml — rodapé das páginas impressas, ligado por padrão."""

    rodape: bool = True
    aviso: str = AVISO_IMPRESSAO

    @classmethod
    def carregar(cls, caminho: Path | None = None) -> Impressao:
        caminho = caminho or PASTA_CONFIG / "impressao.toml"
        if not caminho.exists():
            return cls()
        dados = tomllib.loads(ler_texto(caminho))
        aviso = str(dados.get("aviso", AVISO_IMPRESSAO)).strip()
        return cls(bool(dados.get("rodape", True)), aviso or AVISO_IMPRESSAO)
