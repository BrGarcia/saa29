"""
Varredura das rotas dos nove módulos com registro de oficina (ADR-007).

Cada rota depende de `get_escopo` ou é exceção com o motivo escrito. Rota nova sem
classificação reprova.
"""

import re

from app.bootstrap.dependencies import get_escopo
from app.bootstrap.main import app

MODULOS = {
    "/auth": "auth", "/panes": "panes", "/equipamentos": "equipamentos", "/vencimentos": "vencimentos",
    "/inspecoes": "inspecoes", "/pedidos": "pedidos", "/api/v1/encarregado": "encarregado",
    "/dashboard": "dashboard", "/api/v1/calendario": "calendario",
}

EXCECOES = {
    "auth": "Sessão e Efetivo são de todos; a tela de contas é só do Administrador.",
    "GET /vencimentos/tipos-controle": "Catálogo único das duas oficinas: nome, aviso e descrição.",
} | dict.fromkeys(
    (
        "GET /equipamentos/auditoria", "DELETE /equipamentos/{equipamento_id}",
        "POST /equipamentos/slots/", "PATCH /equipamentos/slots/{slot_id}",
        "POST /equipamentos/slots/{slot_id}/remover", "POST /equipamentos/slots/{slot_id}/inativar",
        "POST /equipamentos/slots/{slot_id}/reativar", "GET /equipamentos/slots/{slot_id}/ocupacao",
        "POST /equipamentos/itens/", "PATCH /equipamentos/itens/{item_id}",
        "POST /equipamentos/itens/{item_id}/excluir",
        "POST /vencimentos/tipos-controle", "PUT /vencimentos/tipos-controle/{tipo_id}",
        "POST /vencimentos/regras", "DELETE /vencimentos/regras/{modelo_id}/{tipo_controle_id}",
    ),
    "Só o Administrador, que atua em todas as oficinas.",
) | dict.fromkeys(
    (
        "POST /inspecoes/tipos", "PUT /inspecoes/tipos/{tipo_id}", "PATCH /inspecoes/tipos/{tipo_id}",
        "DELETE /inspecoes/tipos/{tipo_id}",
    ),
    "Os tipos de inspeção são os mesmos para todas as oficinas.",
) | dict.fromkeys(
    (
        "GET /api/v1/calendario/tipos", "POST /api/v1/calendario/tipos", "PUT /api/v1/calendario/tipos/{type_id}",
        "DELETE /api/v1/calendario/tipos/{type_id}", "GET /api/v1/calendario/indisponiveis",
        "POST /api/v1/calendario/eventos", "PUT /api/v1/calendario/eventos/{event_id}",
        "DELETE /api/v1/calendario/eventos/{event_id}",
    ),
    "Férias, serviços e dispensas são de todos.",
)


def _usa_escopo(dependencia) -> bool:
    return dependencia.call is get_escopo or any(_usa_escopo(d) for d in dependencia.dependencies)


def _rotas():
    """(módulo, "MÉTODO /caminho", rota) da API. As páginas HTML só abrem uma tela vazia."""
    for rota in app.routes:
        if not getattr(rota, "dependant", None) or not rota.include_in_schema:
            continue
        prefixo = next((p for p in MODULOS if re.match(rf"{p}(/|$)", rota.path)), None)
        if prefixo:
            for metodo in sorted(rota.methods):
                yield MODULOS[prefixo], f"{metodo} {rota.path}", rota


def test_toda_rota_esta_classificada():
    rotas = list(_rotas())
    assert len(rotas) >= 115
    sem_filtro = [
        nome for modulo, nome, rota in rotas
        if not _usa_escopo(rota.dependant)
        and not {modulo, nome} & EXCECOES.keys()
    ]
    assert not sem_filtro, f"Rotas sem filtro de oficina nem exceção escrita: {sem_filtro}"


def test_lista_de_excecoes_nao_tem_sobra():
    nomes = {n for modulo, nome, _ in _rotas() for n in (modulo, nome)}
    assert not EXCECOES.keys() - nomes
    ja_filtradas = {nome for _, nome, rota in _rotas() if _usa_escopo(rota.dependant)}
    assert not ja_filtradas & EXCECOES.keys(), "Rota filtrada não precisa de exceção."
