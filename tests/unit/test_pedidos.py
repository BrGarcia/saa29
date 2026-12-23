"""
tests/unit/test_pedidos.py
Testes da Central de Pedidos — SAA29.

Cobertura (docs/backlog/resolvidos/modulo_pedidos/plano_implementacao.md §12):
    - test_criar_pedido_normal_sucesso                 — 201, PENDENTE, sem emergência
    - test_criar_pedido_emergencia_sem_numero_falha     — 422 (RN-03)
    - test_criar_pedido_emergencia_com_numero_sucesso   — 201, numero_emergencia preservado
    - test_numero_emergencia_forcado_null_quando_normal — RN-04
    - test_numero_pedido_manual_preservado              — número informado volta idêntico (RN-02)
    - test_criar_pedido_sem_numero_falha                — 422, numero_pedido obrigatório (RN-02)
    - test_numero_pedido_duplicado_conflito             — 409, unicidade (RN-02)
    - test_editar_numero_pedido_sucesso                 — PUT troca numero_pedido (RN-02)
    - test_editar_numero_pedido_duplicado_conflito      — 409 ao editar para nº já usado (RN-02)
    - test_atender_pedido_pendente                      — RN-11
    - test_atender_pedido_ja_atendido_conflito           — 409 (RN-10)
    - test_editar_pedido_atendido_conflito               — 409 (RN-09)
    - test_cancelar_sem_motivo_falha                     — 422 (RN-12)
    - test_cancelar_pedido_pendente                      — RN-12
    - test_mantenedor_nao_pode_criar/atender/cancelar    — 403 (RBAC)
    - test_soft_delete_e_restauracao                     — RN-13
    - test_excluir_pedido_ja_excluido_conflito           — 409 (RN-13, idempotência)
    - test_restaurar_pedido_ativo_conflito               — 409 (RN-13, idempotência)
    - test_listar_pedidos_com_filtros                    — filtros de listagem
    - test_resumo_contadores                             — GET /pedidos/resumo
    - test_export_csv_e_xlsx                             — GET /pedidos/export
    - test_atender_nao_altera_inventario                 — RN-11 (desacoplamento)
    - TestRegrasEtapa8                                   — LC-75, LC-93 e LC-94
"""

import uuid
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.equipamentos.models import Instalacao
from app.shared.core import tempo
from app.shared.core.enums import StatusAeronave

PEDIDOS_URL = "/pedidos/"
AERONAVES_URL = "/aeronaves/"


# ------------------------------------------------------------------ #
#  Helpers
# ------------------------------------------------------------------ #

async def criar_aeronave(client: AsyncClient, headers: dict, dados: dict) -> dict:
    """Helper: cria uma aeronave com matrícula única e retorna o body JSON."""
    dados_copy = dados.copy()
    dados_copy["matricula"] = f"ANV-{uuid.uuid4().hex[:8].upper()}"
    resp = await client.post(AERONAVES_URL, json=dados_copy, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def criar_pedido(client: AsyncClient, headers: dict, aeronave_id: str, **kwargs) -> dict:
    """Helper: cria um pedido NORMAL (por padrão) e retorna o body JSON.

    `numero_pedido` recebe um valor único por chamada quando não informado —
    os testes compartilham a mesma base e um valor fixo colidiria (RN-02:
    número é informado manualmente e único).
    """
    payload = {
        "numero_pedido": kwargs.get("numero_pedido", f"FAB-{uuid.uuid4().hex[:8].upper()}"),
        "aeronave_id": aeronave_id,
        "part_number": kwargs.get("part_number", "PN-0001"),
        "nomenclatura": kwargs.get("nomenclatura", "Rádio VUHF"),
        "quantidade": kwargs.get("quantidade", 1),
        "tipo_pedido": kwargs.get("tipo_pedido", "NORMAL"),
        "numero_emergencia": kwargs.get("numero_emergencia"),
        "observacao": kwargs.get("observacao"),
    }
    resp = await client.post(PEDIDOS_URL, json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


# ================================================================== #
#  Criação
# ================================================================== #

class TestCriarPedido:

    @pytest.mark.asyncio
    async def test_criar_pedido_normal_sucesso(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO payload NORMAL válido QUANDO criar ENTÃO 201, status PENDENTE, sem emergência."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        numero = f"FAB-{uuid.uuid4().hex[:8].upper()}"
        pedido = await criar_pedido(client, headers, aeronave["id"], numero_pedido=numero)

        assert pedido["status"] == "PENDENTE"
        assert pedido["tipo_pedido"] == "NORMAL"
        assert pedido["numero_emergencia"] is None
        assert pedido["numero_pedido"] == numero
        assert pedido["ativo"] is True

    @pytest.mark.asyncio
    async def test_criar_pedido_emergencia_sem_numero_falha(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO tipo EMERGENCIA sem numero_emergencia QUANDO criar ENTÃO 422 (RN-03)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        payload = {
            "numero_pedido": f"FAB-{uuid.uuid4().hex[:8].upper()}",
            "aeronave_id": aeronave["id"],
            "part_number": "PN-0002",
            "nomenclatura": "GPS",
            "tipo_pedido": "EMERGENCIA",
        }
        resp = await client.post(PEDIDOS_URL, json=payload, headers=headers)
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_criar_pedido_emergencia_com_numero_sucesso(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO tipo EMERGENCIA com numero_emergencia QUANDO criar ENTÃO 201, número preservado."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        pedido = await criar_pedido(
            client, headers, aeronave["id"], tipo_pedido="EMERGENCIA", numero_emergencia="EMG-0099"
        )
        assert pedido["tipo_pedido"] == "EMERGENCIA"
        assert pedido["numero_emergencia"] == "EMG-0099"

    @pytest.mark.asyncio
    async def test_numero_emergencia_forcado_null_quando_normal(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO tipo NORMAL com numero_emergencia informado QUANDO criar ENTÃO campo forçado a NULL (RN-04)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        payload = {
            "numero_pedido": f"FAB-{uuid.uuid4().hex[:8].upper()}",
            "aeronave_id": aeronave["id"],
            "part_number": "PN-0003",
            "nomenclatura": "Bateria",
            "tipo_pedido": "NORMAL",
            "numero_emergencia": "EMG-9999",
        }
        resp = await client.post(PEDIDOS_URL, json=payload, headers=headers)
        assert resp.status_code == 201, resp.text
        assert resp.json()["numero_emergencia"] is None

    @pytest.mark.asyncio
    async def test_numero_pedido_manual_preservado(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO numero_pedido informado manualmente QUANDO criar ENTÃO volta idêntico (RN-02)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        numero = f"FAB-{uuid.uuid4().hex[:8].upper()}"
        pedido = await criar_pedido(client, headers, aeronave["id"], numero_pedido=numero)
        assert pedido["numero_pedido"] == numero

    @pytest.mark.asyncio
    async def test_criar_pedido_sem_numero_falha(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO payload sem numero_pedido QUANDO criar ENTÃO 422 (RN-02)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        payload = {
            "aeronave_id": aeronave["id"],
            "part_number": "PN-0004",
            "nomenclatura": "Sem número",
        }
        resp = await client.post(PEDIDOS_URL, json=payload, headers=headers)
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_numero_pedido_duplicado_conflito(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO numero_pedido já usado QUANDO criar outro pedido com o mesmo número ENTÃO 409 (RN-02)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        numero = f"FAB-{uuid.uuid4().hex[:8].upper()}"
        await criar_pedido(client, headers, aeronave["id"], numero_pedido=numero, part_number="PN-DUP1")

        payload = {
            "numero_pedido": numero,
            "aeronave_id": aeronave["id"],
            "part_number": "PN-DUP2",
            "nomenclatura": "Item duplicado",
        }
        resp = await client.post(PEDIDOS_URL, json=payload, headers=headers)
        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_criar_pedido_aeronave_inexistente(
        self, client: AsyncClient, usuario_e_token: dict
    ):
        """DADO aeronave_id inexistente QUANDO criar ENTÃO 404 (RN-01)."""
        headers = usuario_e_token["headers"]
        payload = {
            "numero_pedido": f"FAB-{uuid.uuid4().hex[:8].upper()}",
            "aeronave_id": str(uuid.uuid4()),
            "part_number": "PN-9999",
            "nomenclatura": "Peça Fantasma",
        }
        resp = await client.post(PEDIDOS_URL, json=payload, headers=headers)
        assert resp.status_code == 404


# ================================================================== #
#  Atender / Cancelar / Editar
# ================================================================== #

class TestCicloDeVida:

    @pytest.mark.asyncio
    async def test_atender_pedido_pendente(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido PENDENTE QUANDO atender ENTÃO status ATENDIDO + data_atendimento (RN-11)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        resp = await client.post(f"{PEDIDOS_URL}{pedido['id']}/atender", headers=headers)
        assert resp.status_code == 200, resp.text
        atendido = resp.json()
        assert atendido["status"] == "ATENDIDO"
        assert atendido["data_atendimento"] is not None
        assert "atendido_por_trigrama" in atendido

    @pytest.mark.asyncio
    async def test_atender_pedido_ja_atendido_conflito(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido já ATENDIDO QUANDO atender novamente ENTÃO 409 (RN-10)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        await client.post(f"{PEDIDOS_URL}{pedido['id']}/atender", headers=headers)
        resp = await client.post(f"{PEDIDOS_URL}{pedido['id']}/atender", headers=headers)
        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_editar_pedido_atendido_conflito(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido ATENDIDO QUANDO editar ENTÃO 409 — somente leitura (RN-09)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])
        await client.post(f"{PEDIDOS_URL}{pedido['id']}/atender", headers=headers)

        resp = await client.put(
            f"{PEDIDOS_URL}{pedido['id']}", json={"observacao": "tentativa de edição"}, headers=headers
        )
        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_editar_pedido_pendente_sucesso(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido PENDENTE QUANDO editar ENTÃO campos atualizados (RN-09)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        resp = await client.put(
            f"{PEDIDOS_URL}{pedido['id']}",
            json={"quantidade": 5, "observacao": "atualizado"},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
        atualizado = resp.json()
        assert atualizado["quantidade"] == 5
        assert atualizado["observacao"] == "atualizado"

    @pytest.mark.asyncio
    async def test_editar_numero_pedido_sucesso(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido PENDENTE QUANDO editar numero_pedido para um valor livre ENTÃO 200 (RN-02)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        novo_numero = f"FAB-{uuid.uuid4().hex[:8].upper()}"
        resp = await client.put(
            f"{PEDIDOS_URL}{pedido['id']}", json={"numero_pedido": novo_numero}, headers=headers
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["numero_pedido"] == novo_numero

    @pytest.mark.asyncio
    async def test_editar_numero_pedido_duplicado_conflito(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO numero_pedido de outro pedido QUANDO editar ENTÃO 409 (RN-02).

        A chamada que gera o 409 é a última ação do teste — um HTTPException
        atravessa a yield-dependency e o override_get_db de teste faz
        rollback() na sessão compartilhada (ver nota em TestPermissoes).
        """
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido_a = await criar_pedido(client, headers, aeronave["id"], part_number="PN-EDITA")
        pedido_b = await criar_pedido(client, headers, aeronave["id"], part_number="PN-EDITB")

        resp = await client.put(
            f"{PEDIDOS_URL}{pedido_b['id']}",
            json={"numero_pedido": pedido_a["numero_pedido"]},
            headers=headers,
        )
        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_cancelar_sem_motivo_falha(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO cancelamento sem motivo QUANDO cancelar ENTÃO 422 (RN-12)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        resp = await client.post(f"{PEDIDOS_URL}{pedido['id']}/cancelar", json={"motivo": ""}, headers=headers)
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_cancelar_pedido_pendente(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido PENDENTE QUANDO cancelar com motivo ENTÃO status CANCELADO (RN-12)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        resp = await client.post(
            f"{PEDIDOS_URL}{pedido['id']}/cancelar",
            json={"motivo": "Pane resolvida sem necessidade de substituição."},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
        cancelado = resp.json()
        assert cancelado["status"] == "CANCELADO"
        assert cancelado["data_cancelamento"] is not None
        assert cancelado["motivo_cancelamento"] == "Pane resolvida sem necessidade de substituição."

    @pytest.mark.asyncio
    async def test_atender_nao_altera_inventario(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido PENDENTE QUANDO atender ENTÃO nenhuma linha é criada em `instalacoes` (RN-11)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        antes = (await db.execute(select(func.count()).select_from(Instalacao))).scalar_one()
        resp = await client.post(f"{PEDIDOS_URL}{pedido['id']}/atender", headers=headers)
        assert resp.status_code == 200
        depois = (await db.execute(select(func.count()).select_from(Instalacao))).scalar_one()

        assert antes == depois


# ================================================================== #
#  RBAC
# ================================================================== #

class TestPermissoes:

    # Nota (as três variações abaixo): um HTTPException 403 atravessa a
    # yield-dependency `get_db` e o `override_get_db` de teste captura essa
    # exceção com rollback() na sessão COMPARTILHADA (mesma sessão dos
    # fixtures de usuário/aeronave) — inclusive derrubando o próprio usuário
    # que fez a chamada, ainda não commitado. Por isso cada variação de RBAC
    # é um teste isolado com exatamente UM disparo de 403, sempre como
    # última ação — nenhuma chamada autenticada acontece depois dele.

    @pytest.mark.asyncio
    async def test_mantenedor_nao_pode_criar(
        self,
        client: AsyncClient,
        usuario_e_token: dict,
        usuario_mantenedor_e_token: dict,
        dados_aeronave_valida: dict,
    ):
        """DADO usuário MANTENEDOR QUANDO criar pedido ENTÃO 403."""
        headers_admin = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers_admin, dados_aeronave_valida)

        payload = {
            "numero_pedido": f"FAB-{uuid.uuid4().hex[:8].upper()}",
            "aeronave_id": aeronave["id"],
            "part_number": "PN-M",
            "nomenclatura": "Item",
        }
        resp = await client.post(PEDIDOS_URL, json=payload, headers=usuario_mantenedor_e_token["headers"])
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_mantenedor_nao_pode_atender(
        self,
        client: AsyncClient,
        usuario_e_token: dict,
        usuario_mantenedor_e_token: dict,
        dados_aeronave_valida: dict,
    ):
        """DADO usuário MANTENEDOR QUANDO atender pedido ENTÃO 403."""
        headers_admin = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers_admin, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers_admin, aeronave["id"])

        resp = await client.post(
            f"{PEDIDOS_URL}{pedido['id']}/atender", headers=usuario_mantenedor_e_token["headers"]
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_mantenedor_nao_pode_cancelar(
        self,
        client: AsyncClient,
        usuario_e_token: dict,
        usuario_mantenedor_e_token: dict,
        dados_aeronave_valida: dict,
    ):
        """DADO usuário MANTENEDOR QUANDO cancelar pedido ENTÃO 403."""
        headers_admin = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers_admin, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers_admin, aeronave["id"])

        resp = await client.post(
            f"{PEDIDOS_URL}{pedido['id']}/cancelar",
            json={"motivo": "x"},
            headers=usuario_mantenedor_e_token["headers"],
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_encarregado_pode_gerir(
        self,
        client: AsyncClient,
        usuario_e_token: dict,
        usuario_encarregado_e_token: dict,
        dados_aeronave_valida: dict,
    ):
        """DADO usuário ENCARREGADO QUANDO criar pedido ENTÃO 201 (RBAC)."""
        headers_admin = usuario_e_token["headers"]
        headers_encarregado = usuario_encarregado_e_token["headers"]
        aeronave = await criar_aeronave(client, headers_admin, dados_aeronave_valida)

        pedido = await criar_pedido(client, headers_encarregado, aeronave["id"])
        assert pedido["status"] == "PENDENTE"

    @pytest.mark.asyncio
    async def test_criar_pedido_requer_autenticacao(self, client: AsyncClient):
        """DADO payload válido sem Authorization QUANDO criar ENTÃO 401."""
        payload = {
            "numero_pedido": f"FAB-{uuid.uuid4().hex[:8].upper()}",
            "aeronave_id": str(uuid.uuid4()),
            "part_number": "PN-X",
            "nomenclatura": "Item",
        }
        resp = await client.post(PEDIDOS_URL, json=payload)
        assert resp.status_code == 401


# ================================================================== #
#  Soft Delete / Restauração
# ================================================================== #

class TestSoftDelete:

    @pytest.mark.asyncio
    async def test_soft_delete_e_restauracao(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido ativo QUANDO excluir ENTÃO some da listagem padrão, aparece em
        `excluidos=true` e reaparece na listagem padrão após restaurar (RN-13)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])
        pedido_id = pedido["id"]

        resp_del = await client.delete(f"{PEDIDOS_URL}{pedido_id}", headers=headers)
        assert resp_del.status_code == 204

        resp_lista = await client.get(
            PEDIDOS_URL, params={"aeronave_id": aeronave["id"]}, headers=headers
        )
        assert all(p["id"] != pedido_id for p in resp_lista.json())

        resp_excluidos = await client.get(
            PEDIDOS_URL, params={"aeronave_id": aeronave["id"], "excluidos": "true"}, headers=headers
        )
        assert any(p["id"] == pedido_id for p in resp_excluidos.json())

        resp_restaurar = await client.post(f"{PEDIDOS_URL}{pedido_id}/restaurar", headers=headers)
        assert resp_restaurar.status_code == 200

        resp_lista2 = await client.get(
            PEDIDOS_URL, params={"aeronave_id": aeronave["id"]}, headers=headers
        )
        assert any(p["id"] == pedido_id for p in resp_lista2.json())

    @pytest.mark.asyncio
    async def test_excluir_pedido_ja_excluido_conflito(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido já excluído QUANDO excluir novamente ENTÃO 409 (RN-13, idempotência).

        O 409 (HTTPException) é o disparo que aciona o rollback do
        override_get_db de teste sobre a sessão compartilhada — mantido como
        última chamada do teste (ver nota em TestPermissoes.test_mantenedor_sem_permissao).
        """
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        resp_del = await client.delete(f"{PEDIDOS_URL}{pedido['id']}", headers=headers)
        assert resp_del.status_code == 204

        resp_del_dup = await client.delete(f"{PEDIDOS_URL}{pedido['id']}", headers=headers)
        assert resp_del_dup.status_code == 409

    @pytest.mark.asyncio
    async def test_restaurar_pedido_ativo_conflito(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedido ativo QUANDO restaurar ENTÃO 409 (RN-13, idempotência)."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])

        resp_restaurar = await client.post(f"{PEDIDOS_URL}{pedido['id']}/restaurar", headers=headers)
        assert resp_restaurar.status_code == 409


# ================================================================== #
#  Listagem, Resumo e Exportação
# ================================================================== #

class TestListagemEResumo:

    @pytest.mark.asyncio
    async def test_listar_pedidos_com_filtros(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedidos de tipos e status distintos QUANDO filtrar ENTÃO retorna apenas os correspondentes."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        normal = await criar_pedido(client, headers, aeronave["id"], part_number="PN-NORMAL")
        emergencia = await criar_pedido(
            client, headers, aeronave["id"], part_number="PN-EMG",
            tipo_pedido="EMERGENCIA", numero_emergencia="EMG-1234",
        )
        await client.post(f"{PEDIDOS_URL}{normal['id']}/atender", headers=headers)

        resp_status = await client.get(
            PEDIDOS_URL, params={"aeronave_id": aeronave["id"], "status": "ATENDIDO"}, headers=headers
        )
        assert resp_status.status_code == 200
        ids_status = [p["id"] for p in resp_status.json()]
        assert normal["id"] in ids_status
        assert emergencia["id"] not in ids_status

        resp_tipo = await client.get(
            PEDIDOS_URL, params={"aeronave_id": aeronave["id"], "tipo_pedido": "EMERGENCIA"}, headers=headers
        )
        ids_tipo = [p["id"] for p in resp_tipo.json()]
        assert emergencia["id"] in ids_tipo
        assert normal["id"] not in ids_tipo

        resp_texto = await client.get(
            PEDIDOS_URL, params={"texto": "PN-EMG"}, headers=headers
        )
        ids_texto = [p["id"] for p in resp_texto.json()]
        assert emergencia["id"] in ids_texto

    @pytest.mark.asyncio
    async def test_resumo_contadores(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedidos criados QUANDO consultar /resumo ENTÃO contadores batem com o filtro de aeronave."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)

        p1 = await criar_pedido(client, headers, aeronave["id"], part_number="PN-R1")
        await criar_pedido(
            client, headers, aeronave["id"], part_number="PN-R2",
            tipo_pedido="EMERGENCIA", numero_emergencia="EMG-4321",
        )
        await client.post(f"{PEDIDOS_URL}{p1['id']}/atender", headers=headers)

        resp = await client.get(
            f"{PEDIDOS_URL}resumo", params={"aeronave_id": aeronave["id"]}, headers=headers
        )
        assert resp.status_code == 200, resp.text
        resumo = resp.json()
        assert resumo["total"] == 2
        assert resumo["pendentes"] == 1
        assert resumo["atendidos"] == 1
        assert resumo["emergencias"] == 1

    @pytest.mark.asyncio
    async def test_export_csv_e_xlsx(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        """DADO pedidos existentes QUANDO exportar ENTÃO 200 com anexo CSV/XLSX."""
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        await criar_pedido(client, headers, aeronave["id"])

        resp_csv = await client.get(f"{PEDIDOS_URL}export", params={"format": "csv"}, headers=headers)
        assert resp_csv.status_code == 200
        assert "attachment" in resp_csv.headers.get("content-disposition", "")

        resp_xlsx = await client.get(f"{PEDIDOS_URL}export", params={"format": "xlsx"}, headers=headers)
        assert resp_xlsx.status_code == 200
        assert "attachment" in resp_xlsx.headers.get("content-disposition", "")


# ================================================================== #
#  Regras da etapa 8 das correções (LC-75, LC-93 e LC-94)
# ================================================================== #

class TestRegrasEtapa8:

    @pytest.mark.asyncio
    @pytest.mark.parametrize("campo", ["numero_pedido", "part_number", "nomenclatura", "numero_emergencia"])
    async def test_so_espacos_conta_como_vazio(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict, campo: str
    ):
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        payload = {
            "numero_pedido": f"FAB-{uuid.uuid4().hex[:8]}", "aeronave_id": aeronave["id"], "part_number": "PN-1",
            "nomenclatura": "Rádio", "tipo_pedido": "EMERGENCIA", "numero_emergencia": "EMG-1", campo: "   ",
        }
        resp = await client.post(PEDIDOS_URL, json=payload, headers=headers)
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_espacos_das_pontas_sao_retirados(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"], part_number="  PN-9 ", observacao="   ")
        assert (pedido["part_number"], pedido["observacao"]) == ("PN-9", None)

        resp = await client.post(
            f"{PEDIDOS_URL}{pedido['id']}/cancelar", json={"motivo": "   "}, headers=headers
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_observacao_pode_ser_apagada(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"], observacao="texto")
        url = f"{PEDIDOS_URL}{pedido['id']}"

        # Campo ausente não muda.
        resp = await client.put(url, json={"quantidade": 2}, headers=headers)
        assert resp.json()["observacao"] == "texto"
        resp = await client.put(url, json={"observacao": None}, headers=headers)
        assert resp.status_code == 200 and resp.json()["observacao"] is None

    @pytest.mark.asyncio
    async def test_emergencia_nao_fica_sem_numero_na_edicao(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(
            client, headers, aeronave["id"], tipo_pedido="EMERGENCIA", numero_emergencia="EMG-7"
        )
        resp = await client.put(f"{PEDIDOS_URL}{pedido['id']}", json={"numero_emergencia": " "}, headers=headers)
        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_aeronave_inativa_aceita_pedido(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        (await db.get(Aeronave, uuid.UUID(aeronave["id"]))).status = StatusAeronave.INATIVA
        await db.flush()
        pedido = await criar_pedido(client, headers, aeronave["id"])
        assert pedido["status"] == "PENDENTE"

    @pytest.mark.asyncio
    async def test_exclusao_e_restauracao_guardam_autor_e_data(
        self, client: AsyncClient, usuario_e_token: dict, usuario_encarregado_e_token: dict,
        dados_aeronave_valida: dict,
    ):
        headers = usuario_e_token["headers"]
        outro = usuario_encarregado_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        pedido = await criar_pedido(client, headers, aeronave["id"])
        url = f"{PEDIDOS_URL}{pedido['id']}"

        assert (await client.delete(url, headers=outro)).status_code == 204
        excluido = (await client.get(url, headers=headers)).json()
        restaurado = (await client.post(f"{url}/restaurar", headers=headers)).json()
        encarregado = (await client.get("/auth/me", headers=outro)).json()["trigrama"]
        administrador = (await client.get("/auth/me", headers=headers)).json()["trigrama"]

        assert excluido["excluido_por_trigrama"] == encarregado and excluido["data_exclusao"].endswith("-03:00")
        assert excluido["data_restauracao"] is None
        assert restaurado["restaurado_por_trigrama"] == administrador and restaurado["data_restauracao"]
        assert restaurado["excluido_por_trigrama"] == encarregado

    @pytest.mark.asyncio
    async def test_data_do_pedido_e_o_dia_da_unidade(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict, monkeypatch
    ):
        """23/12 às 22h30 em Brasília já é dia 24 em UTC."""
        monkeypatch.setattr(tempo, "agora_utc", lambda: datetime(2026, 12, 24, 1, 30, tzinfo=timezone.utc))
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        assert (await criar_pedido(client, headers, aeronave["id"]))["data_pedido"] == "2026-12-23"

    @pytest.mark.asyncio
    async def test_busca_ignora_acento_e_maiusculas(
        self, client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict
    ):
        headers = usuario_e_token["headers"]
        aeronave = await criar_aeronave(client, headers, dados_aeronave_valida)
        marca = uuid.uuid4().hex[:8]
        pedido = await criar_pedido(client, headers, aeronave["id"], nomenclatura=f"Válvula HIDRÁULICA {marca}")
        for termo in (f"valvula hidraulica {marca}", f"VÁLVULA HIDRÁULICA {marca.upper()}"):
            resp = await client.get(PEDIDOS_URL, params={"texto": termo}, headers=headers)
            assert [p["id"] for p in resp.json()] == [pedido["id"]]
            assert resp.headers["X-Total-Count"] == "1"
