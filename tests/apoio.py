"""Apoio aos testes que chamam os serviços direto ou montam registros sem passar por eles."""

import itertools

from app.modules.inspecoes import service as inspecoes
from app.modules.inspecoes.models import Inspecao, InspecaoTarefa
from app.modules.panes.models import Pane, PaneOficina
from app.shared.core.escopo import Escopo

# Quem atua só na Eletrônica, com só ela ativa: o sistema como ele é hoje.
BET = Escopo.montar(["BET"], atua=["BET"])

_numero = itertools.count(1)


async def cartoes(db, inspecao: Inspecao) -> list[InspecaoTarefa]:
    """Os da BET. `inspecao.tarefas` não é usada: traz os de todas as oficinas."""
    return await inspecoes.listar_cartoes(db, inspecao.id, BET)


def nova_pane(*oficinas: str, **campos) -> Pane:
    """Pane pronta para o banco, com a BET se nenhuma oficina for dita. A primeira é a de origem."""
    oficinas = oficinas or ("BET",)
    if campos.get("status") == "RESOLVIDA":
        campos.setdefault("oficina_resolveu", oficinas[0])
    return Pane(
        codigo=f"{next(_numero)}/T/{oficinas[0]}", oficina_origem=oficinas[0],
        vinculos_oficina=[PaneOficina(oficina=o) for o in oficinas], **campos,
    )
