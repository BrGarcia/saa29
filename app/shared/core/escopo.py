"""
app/shared/core/escopo.py
O que cada pessoa enxerga e altera, por oficina (ADR-007).

O escopo é montado a cada requisição por `get_escopo` (app/bootstrap/dependencies.py),
com o cadastro do momento. Os serviços o recebem pronto e nunca o ampliam:

- `visiveis(janela)`: oficinas das listas e dos totais, já com o seletor da tela;
- `exigir_visao(...)`: para abrir um registro. Quem não pode ver recebe 404, como
  se ele não existisse;
- `exigir_atuacao(...)`: para alterar. Quem só consulta recebe 403.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field

from app.shared.core.enums import Janela
from app.shared.core.exceptions import (
    ConflitoNegocioError,
    EntidadeNaoEncontradaError,
    PermissaoNegadaError,
)


@dataclass(frozen=True)
class Escopo:
    """Acesso de uma pessoa. As siglas seguem a ordem do cadastro de oficinas."""

    ativas: tuple[str, ...]
    atua: tuple[str, ...] = ()
    consultas: frozenset[tuple[str, Janela]] = field(default_factory=frozenset)
    # Marcadas na barra superior: só estreitam as listas. Vazio vale para todas.
    selecionadas: frozenset[str] = frozenset()

    @classmethod
    def montar(
        cls,
        ativas: Iterable[str],
        *,
        administrador: bool = False,
        atua: Iterable[str] = (),
        consultas: Iterable[tuple[str, Janela]] = (),
        selecionadas: Iterable[str] = (),
    ) -> "Escopo":
        """Oficina inativa não aparece para ninguém; o Administrador atua em todas as ativas."""
        ativas = tuple(ativas)
        atua = set(ativas) if administrador else set(atua)
        return cls(
            ativas=ativas,
            atua=tuple(s for s in ativas if s in atua),
            consultas=frozenset((s, Janela(j)) for s, j in consultas if s in ativas),
            selecionadas=frozenset(filter(None, selecionadas)),
        )

    def permitidas(self, janela: Janela) -> tuple[str, ...]:
        """Oficinas que a pessoa pode ver na janela, com o seletor em qualquer posição."""
        return tuple(s for s in self.ativas if s in self.atua or (s, janela) in self.consultas)

    def visiveis(self, janela: Janela) -> tuple[str, ...]:
        """O mesmo, estreitado pelo seletor. Vale para listas, totais e exportações."""
        return self._estreitar(self.permitidas(janela))

    @property
    def atuacao_visivel(self) -> tuple[str, ...]:
        """Oficinas em que a pessoa atua, estreitadas pelo seletor."""
        return self._estreitar(self.atua)

    def _estreitar(self, oficinas: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(s for s in oficinas if not self.selecionadas or s in self.selecionadas)

    def ve_todas(self, janela: Janela) -> bool:
        return self.permitidas(janela) == self.ativas

    def pode_ver(self, janela: Janela, *oficinas: str | None) -> bool:
        """Basta uma das oficinas do registro."""
        return any(o in self.permitidas(janela) for o in oficinas)

    def pode_atuar(self, *oficinas: str | None) -> bool:
        return any(o in self.atua for o in oficinas)

    def exigir_visao(self, janela: Janela, oficinas: Iterable[str | None], mensagem: str) -> None:
        """404 com a mesma mensagem do registro que não existe."""
        if not self.pode_ver(janela, *oficinas):
            raise EntidadeNaoEncontradaError(mensagem)

    def exigir_atuacao(
        self, janela: Janela, oficinas: Iterable[str | None], mensagem: str, *, tambem_veem: Iterable[str | None] = ()
    ) -> None:
        """`tambem_veem`: oficinas que só consultam o registro, como a de origem de uma pane passada adiante."""
        oficinas = tuple(oficinas)
        if self.pode_atuar(*oficinas):
            return
        self.exigir_visao(janela, (*oficinas, *tambem_veem), mensagem)
        raise PermissaoNegadaError("Você só consulta os registros desta oficina.")

    def oficina_do_registro(self, informada: str | None) -> str:
        """
        Oficina de um registro novo: a informada, se a pessoa atua nela, ou a única
        em que ela atua. Nunca assume uma oficina por conta própria.
        """
        if informada:
            if informada not in self.atua:
                raise PermissaoNegadaError(f"Você não atua na oficina {informada}.")
            return informada
        if len(self.atua) == 1:
            return self.atua[0]
        if not self.atua:
            raise PermissaoNegadaError("Sua conta não atua em nenhuma oficina. Fale com o Administrador.")
        raise ConflitoNegocioError(f"Informe a oficina: {', '.join(self.atua)}.")

    def exigir_ativas(self, oficinas: Iterable[str]) -> None:
        """Para quem escolhe oficinas em que não atua, como na pane em conjunto."""
        for oficina in oficinas:
            if oficina not in self.ativas:
                raise ConflitoNegocioError(f"Oficina desconhecida ou inativa: {oficina}.")
