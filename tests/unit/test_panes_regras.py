"""Regras de Panes corrigidas na etapa 6 (LC-32, LC-34, LC-36, LC-37, LC-39, LC-40).

Um pedido recusado desfaz a transação, que no teste guarda também o usuário. Por
isso cada teste tem no máximo uma recusa, sempre no fim.
"""

import uuid
from datetime import date, datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Usuario
from app.modules.panes import service
from app.modules.panes.models import Pane, SistemaAta
from app.modules.panes.schemas import FiltroPane
from tests.apoio import ELT
from tests.unit.test_panes import PANES_URL, criar_aeronave, criar_pane


async def _sistema(db: AsyncSession, descricao: str = "ELÉTRICO", ativo: bool = True) -> SistemaAta:
    sistema = SistemaAta(codigo=uuid.uuid4().hex[:4], descricao=descricao, ativo=ativo)
    db.add(sistema)
    await db.flush()
    return sistema


async def _abrir_em(db: AsyncSession, pane: dict, instante_utc: datetime) -> None:
    await db.execute(update(Pane).where(Pane.id == uuid.UUID(pane["id"])).values(data_abertura=instante_utc))
    await db.flush()


@pytest.fixture
async def aeronave(client: AsyncClient, usuario_e_token: dict, dados_aeronave_valida: dict) -> dict:
    return await criar_aeronave(client, usuario_e_token["headers"], dados_aeronave_valida)


class TestSistemaAta:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("existe", [True, False])
    @pytest.mark.parametrize("editando", [True, False])
    async def test_sistema_inexistente_ou_inativo_responde_404(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict, aeronave: dict, existe: bool, editando: bool
    ):
        h = usuario_e_token["headers"]
        corpo = {"sistema_ata_id": str((await _sistema(db, ativo=False)).id if existe else uuid.uuid4())}
        if editando:
            pane = await criar_pane(client, h, aeronave["id"])
            r = await client.put(f"{PANES_URL}{pane['id']}", json=corpo, headers=h)
        else:
            r = await client.post(PANES_URL, json={"aeronave_id": aeronave["id"], **corpo}, headers=h)
        assert r.status_code == 404
        assert r.json()["detail"] == "Sistema ATA não encontrado."

    @pytest.mark.asyncio
    async def test_troca_retira_e_preserva_o_sistema(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict, aeronave: dict
    ):
        h = usuario_e_token["headers"]
        a, b = await _sistema(db, "A"), await _sistema(db, "B")
        url = f"{PANES_URL}{(await criar_pane(client, h, aeronave['id']))['id']}"

        for sistema in (a, b):
            corpo = (await client.put(url, json={"sistema_ata_id": str(sistema.id)}, headers=h)).json()
            assert corpo["sistema_ata"]["descricao"] == sistema.descricao

        # Campo ausente não muda nada.
        corpo = (await client.put(url, json={"descricao": "Só o texto"}, headers=h)).json()
        assert corpo["sistema_ata_id"] == str(b.id)

        # Sistema desativado depois continua na pane quando ela é salva de novo.
        b.ativo = False
        await db.flush()
        r = await client.put(url, json={"descricao": "x", "sistema_ata_id": str(b.id)}, headers=h)
        assert r.status_code == 200

        corpo = (await client.put(url, json={"sistema_ata_id": None}, headers=h)).json()
        assert corpo["sistema_ata_id"] is None and corpo["sistema_ata"] is None

    @pytest.mark.asyncio
    async def test_mantenedor_nao_retira_como_nao_edita(
        self, client: AsyncClient, usuario_mantenedor_e_token: dict, aeronave: dict
    ):
        h = usuario_mantenedor_e_token["headers"]
        pane = await criar_pane(client, h, aeronave["id"])
        r = await client.put(f"{PANES_URL}{pane['id']}", json={"sistema_ata_id": None}, headers=h)
        assert r.status_code == 403

    @pytest.mark.asyncio
    async def test_pane_resolvida_nao_perde_o_sistema(
        self, client: AsyncClient, usuario_e_token: dict, aeronave: dict
    ):
        h = usuario_e_token["headers"]
        url = f"{PANES_URL}{(await criar_pane(client, h, aeronave['id']))['id']}"
        await client.post(f"{url}/concluir", json={"observacao_conclusao": "ok"}, headers=h)
        assert (await client.put(url, json={"sistema_ata_id": None}, headers=h)).status_code == 409


class TestResponsavel:
    @pytest.mark.asyncio
    async def test_mantenedor_atribui_a_outro_militar_nos_dois_casos(
        self, client: AsyncClient, usuario_e_token: dict, usuario_mantenedor_e_token: dict,
        usuario_encarregado_e_token: dict, aeronave: dict,
    ):
        h = usuario_mantenedor_e_token["headers"]
        outro = str(usuario_encarregado_e_token["usuario"].id)
        criada = await client.post(
            PANES_URL, json={"aeronave_id": aeronave["id"], "mantenedor_responsavel_id": outro}, headers=h
        )
        assert criada.status_code == 201
        assert [r["usuario_id"] for r in criada.json()["responsaveis"]] == [outro]

        pane = await criar_pane(client, h, aeronave["id"])
        depois = await client.post(f"{PANES_URL}{pane['id']}/responsaveis", json={"usuario_id": outro}, headers=h)
        assert depois.status_code == 201
        # O papel vem do cadastro, e o que a tela antiga mandar é ignorado (LC-40).
        assert depois.json()["papel"] == "ENCARREGADO"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("ao_criar", [True, False])
    async def test_militar_inativo_e_recusado_nos_dois_casos(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict,
        usuario_encarregado_e_token: dict, aeronave: dict, ao_criar: bool,
    ):
        h = usuario_e_token["headers"]
        inativo: Usuario = usuario_encarregado_e_token["usuario"]
        inativo.ativo = False
        await db.flush()
        if ao_criar:
            corpo = {"aeronave_id": aeronave["id"], "mantenedor_responsavel_id": str(inativo.id)}
            r = await client.post(PANES_URL, json=corpo, headers=h)
        else:
            pane = await criar_pane(client, h, aeronave["id"])
            url = f"{PANES_URL}{pane['id']}/responsaveis"
            r = await client.post(url, json={"usuario_id": str(inativo.id)}, headers=h)
        assert r.status_code == 409
        assert r.json()["detail"] == "Militar inativo. Escolha outro responsável."


class TestLista:
    @pytest.mark.asyncio
    async def test_paginas_nao_repetem_e_informam_o_total(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict, aeronave: dict
    ):
        h = usuario_e_token["headers"]
        # Mesmo instante em todas: a ordem não pode variar entre as páginas.
        for _ in range(7):
            await _abrir_em(db, await criar_pane(client, h, aeronave["id"]), datetime(2026, 5, 4, 12))
        params = {"aeronave_id": aeronave["id"], "limit": 3}
        vistos = []
        for skip, esperado in ((0, 3), (3, 3), (6, 1), (9, 0)):
            r = await client.get(PANES_URL, params={**params, "skip": skip}, headers=h)
            assert r.headers["x-total-count"] == "7"
            assert len(r.json()) == esperado
            vistos += [p["id"] for p in r.json()]
        assert len(set(vistos)) == 7

    @pytest.mark.asyncio
    async def test_total_segue_os_filtros(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict, aeronave: dict
    ):
        h = usuario_e_token["headers"]
        sistema = await _sistema(db, "HIDRÁULICO")
        await criar_pane(client, h, aeronave["id"], descricao="Pressão baixa")
        await client.post(
            PANES_URL,
            json={"aeronave_id": aeronave["id"], "descricao": "Vazamento", "sistema_ata_id": str(sistema.id)},
            headers=h,
        )
        for texto, total in (("PRESSAO", 1), ("hidraulico", 1), (aeronave["matricula"], 2), ("nada%", 0)):
            r = await client.get(PANES_URL, params={"texto": texto, "aeronave_id": aeronave["id"]}, headers=h)
            assert (r.headers["x-total-count"], len(r.json())) == (str(total), total), texto


class TestHorarioDaUnidade:
    @pytest.mark.asyncio
    async def test_exportacao_e_tela_usam_a_hora_local(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict, aeronave: dict
    ):
        h = usuario_e_token["headers"]
        pane = await criar_pane(client, h, aeronave["id"])
        await _abrir_em(db, pane, datetime(2026, 5, 5, 1, 30))
        db.expire_all()

        csv = (await client.get(f"{PANES_URL}export", headers=h)).content.decode("utf-8-sig")
        assert "04/05/2026 22:30" in csv
        lido = (await client.get(f"{PANES_URL}{pane['id']}", headers=h)).json()["data_abertura"]
        assert lido == "2026-05-04T22:30:00-03:00"

    @pytest.mark.asyncio
    async def test_periodo_usa_os_dias_da_unidade(
        self, client: AsyncClient, db: AsyncSession, usuario_e_token: dict, aeronave: dict
    ):
        h = usuario_e_token["headers"]
        await _abrir_em(db, await criar_pane(client, h, aeronave["id"]), datetime(2026, 5, 5, 1, 30))
        for dia, total in ((date(2026, 5, 3), 0), (date(2026, 5, 4), 1), (date(2026, 5, 5), 0)):
            filtros = FiltroPane(aeronave_id=uuid.UUID(aeronave["id"]), data_inicio=dia, data_fim=dia)
            assert await service.contar_panes(db, filtros, ELT) == total, dia

    @pytest.mark.asyncio
    async def test_codigo_usa_o_ano_da_unidade(
        self, client: AsyncClient, usuario_e_token: dict, aeronave: dict, monkeypatch: pytest.MonkeyPatch
    ):
        """31/12 às 22h já é 01/01 em UTC, mas a pane é do ano que está acabando."""
        monkeypatch.setattr(service, "agora_utc", lambda: datetime(2031, 1, 1, 1, 0, tzinfo=timezone.utc))
        pane = await criar_pane(client, usuario_e_token["headers"], aeronave["id"])
        assert pane["codigo"] == "001/ELT/30"
