"""Etapa 3: cadastro e situação da aeronave (LC-03, LC-33, LC-35, LC-41)."""

import uuid

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves import service
from app.modules.aeronaves.models import Aeronave
from app.modules.aeronaves.schemas import AeronaveCreate, AeronaveUpdate
from app.modules.auth.models import Usuario
from app.modules.auth.security import criar_token_de_acesso, hash_senha
from app.modules.inspecoes.models import Inspecao
from app.modules.panes import service as panes
from app.modules.panes.schemas import PaneCreate
from app.shared.core import exceptions as domain_exc
from app.shared.core.enums import StatusAeronave as S
from tests.apoio import BET


@pytest.fixture
async def usuario(db: AsyncSession) -> Usuario:
    u = Usuario(
        nome="Teste", posto="Sgt", funcao="ENCARREGADO", trigrama="TST",
        username=f"u{uuid.uuid4().hex[:8]}", senha_hash=hash_senha("Senha-Teste-1"),
    )
    db.add(u)
    await db.flush()
    return u


@pytest.fixture
async def aeronave(db: AsyncSession) -> Aeronave:
    sufixo = uuid.uuid4().hex[:8]
    return await service.criar_aeronave(
        db, AeronaveCreate(matricula=f"S{sufixo}", serial_number=f"SN-{sufixo}")
    )


async def _abrir_pane(db, aeronave, usuario):
    return await panes.criar_pane(db, PaneCreate(aeronave_id=aeronave.id, descricao="Teste"), usuario.id, BET)


async def _abrir_inspecao(db, aeronave, usuario) -> Inspecao:
    inspecao = Inspecao(aeronave_id=aeronave.id, status="ABERTA", aberto_por_id=usuario.id)
    db.add(inspecao)
    aeronave.status = S.INSPECAO
    await db.flush()
    return inspecao


async def _definir(db, aeronave, status):
    return await service.atualizar_aeronave(db, aeronave.id, AeronaveUpdate(status=status))


# --- LC-03 e LC-41: cadastro ---

@pytest.mark.asyncio
async def test_cadastro_sem_data_de_inicio(client_autenticado: AsyncClient):
    """Mesmo corpo que a tela envia."""
    sufixo = uuid.uuid4().hex[:8]
    r = await client_autenticado.post(
        "/aeronaves/", json={"matricula": f" T{sufixo} ", "serial_number": sufixo, "status": "DISPONIVEL"}
    )
    assert r.status_code == 201, r.text
    assert r.json()["data_inicio_operacao"] is None
    assert r.json()["matricula"] == f"T{sufixo}"


@pytest.mark.parametrize("campo", ["serial_number", "matricula", "modelo", "status", "horas_voo_total"])
def test_campo_obrigatorio_nulo_diz_qual_e(campo: str):
    with pytest.raises(ValidationError) as erro:
        AeronaveUpdate(**{campo: None})
    assert erro.value.errors()[0]["loc"] == (campo,)
    assert "não pode ficar vazio" in str(erro.value)


@pytest.mark.parametrize("campo", ["serial_number", "matricula"])
def test_texto_em_branco_e_recusado(campo: str):
    with pytest.raises(ValidationError):
        AeronaveCreate(**{"serial_number": "1", "matricula": "1", campo: "   "})


# --- LC-33: edição de aeronave parada ---

@pytest.mark.asyncio
@pytest.mark.parametrize("status", [S.ESTOCADA, S.INATIVA, S.INSPECAO])
async def test_editar_dados_mantem_a_situacao(db: AsyncSession, aeronave: Aeronave, status: S):
    aeronave.status = status
    await db.flush()
    for dados in (AeronaveUpdate(serial_number=uuid.uuid4().hex), AeronaveUpdate(status=status)):
        assert (await service.atualizar_aeronave(db, aeronave.id, dados)).status == status


# --- LC-35: situação escolhida à mão ---

@pytest.mark.asyncio
async def test_disponivel_com_pane_aberta_vale_ate_nova_pane(db: AsyncSession, aeronave: Aeronave, usuario: Usuario):
    primeira = await _abrir_pane(db, aeronave, usuario)
    segunda = await _abrir_pane(db, aeronave, usuario)
    assert aeronave.status == S.INDISPONIVEL

    await _definir(db, aeronave, S.DISPONIVEL)
    await panes.concluir_pane(db, primeira.id, usuario.id, "Feito", BET)
    assert aeronave.status == S.DISPONIVEL, "concluir uma pane não desfaz a liberação"

    await panes.excluir_pane(db, segunda.id, BET)
    assert aeronave.status == S.DISPONIVEL
    await panes.restaurar_pane(db, segunda.id, BET)
    assert aeronave.status == S.INDISPONIVEL

    await _definir(db, aeronave, S.DISPONIVEL)
    await _abrir_pane(db, aeronave, usuario)
    assert aeronave.status == S.INDISPONIVEL


@pytest.mark.asyncio
async def test_restaurar_pane_resolvida_nao_indisponibiliza(db: AsyncSession, aeronave: Aeronave, usuario: Usuario):
    resolvida = await _abrir_pane(db, aeronave, usuario)
    await _abrir_pane(db, aeronave, usuario)
    await panes.concluir_pane(db, resolvida.id, usuario.id, "Feito", BET)
    await panes.excluir_pane(db, resolvida.id, BET)
    await _definir(db, aeronave, S.DISPONIVEL)
    await panes.restaurar_pane(db, resolvida.id, BET)
    assert aeronave.status == S.DISPONIVEL


@pytest.mark.asyncio
async def test_inspecao_ativa_trava_a_situacao(db: AsyncSession, aeronave: Aeronave, usuario: Usuario):
    inspecao = await _abrir_inspecao(db, aeronave, usuario)
    for status in (S.DISPONIVEL, S.INDISPONIVEL, S.ESTOCADA):
        with pytest.raises(domain_exc.ConflitoNegocioError):
            await _definir(db, aeronave, status)

    # Inspeção encerrada com a situação presa: dá para corrigir à mão.
    inspecao.status = "CANCELADA"
    await db.flush()
    assert (await _definir(db, aeronave, S.DISPONIVEL)).status == S.DISPONIVEL


@pytest.mark.asyncio
async def test_edicao_nao_inativa_nem_reativa(db: AsyncSession, aeronave: Aeronave):
    with pytest.raises(domain_exc.ConflitoNegocioError):
        await _definir(db, aeronave, S.INATIVA)
    await service.alternar_status_aeronave(db, aeronave.id)
    with pytest.raises(domain_exc.ConflitoNegocioError):
        await _definir(db, aeronave, S.DISPONIVEL)


# --- LC-35: inativar e reativar ---

@pytest.mark.asyncio
async def test_encerrar_inspecao_nao_tira_da_inatividade(db: AsyncSession, aeronave: Aeronave, usuario: Usuario):
    inspecao = await _abrir_inspecao(db, aeronave, usuario)
    await service.alternar_status_aeronave(db, aeronave.id)

    await panes.sincronizar_status_aeronave(db, aeronave.id)
    assert aeronave.status == S.INATIVA, "inspeção ainda aberta"

    inspecao.status = "CONCLUIDA"
    await db.flush()
    await panes.sincronizar_status_aeronave(db, aeronave.id)
    assert aeronave.status == S.INATIVA

    assert (await service.alternar_status_aeronave(db, aeronave.id)).status == S.DISPONIVEL


@pytest.mark.asyncio
@pytest.mark.parametrize("com_pane, anterior, esperado", [
    (False, S.DISPONIVEL, S.DISPONIVEL),
    (True, S.DISPONIVEL, S.INDISPONIVEL),
    (True, S.INDISPONIVEL, S.INDISPONIVEL),
    (False, S.INDISPONIVEL, S.INDISPONIVEL),
    (True, S.ESTOCADA, S.ESTOCADA),
])
async def test_reativar_recalcula(
    db: AsyncSession, aeronave: Aeronave, usuario: Usuario, com_pane: bool, anterior: S, esperado: S
):
    if com_pane:
        await _abrir_pane(db, aeronave, usuario)
    aeronave.status = anterior
    await db.flush()
    await service.alternar_status_aeronave(db, aeronave.id)
    assert (await service.alternar_status_aeronave(db, aeronave.id)).status == esperado


# --- Mudança de situação pelo Encarregado ---

@pytest.mark.asyncio
async def test_alterar_status_inativa_e_reativa(db: AsyncSession, aeronave: Aeronave, usuario: Usuario):
    async def mudar(status: S) -> S:
        return (await service.alterar_status(db, aeronave.id, status)).status

    assert await mudar(S.INATIVA) == S.INATIVA
    assert await mudar(S.INATIVA) == S.INATIVA, "repetir não reativa"
    assert await mudar(S.ESTOCADA) == S.ESTOCADA

    await _abrir_pane(db, aeronave, usuario)
    await mudar(S.INATIVA)
    assert await mudar(S.DISPONIVEL) == S.DISPONIVEL, "a escolha explícita vale"

    await _abrir_inspecao(db, aeronave, usuario)
    with pytest.raises(domain_exc.ConflitoNegocioError):
        await mudar(S.DISPONIVEL)
    assert await mudar(S.INATIVA) == S.INATIVA
    assert await mudar(S.DISPONIVEL) == S.INSPECAO


@pytest.mark.asyncio
@pytest.mark.parametrize("atual", [S.DISPONIVEL, S.INATIVA])
async def test_inspecao_nao_e_escolhida_a_mao(db: AsyncSession, aeronave: Aeronave, atual: S):
    aeronave.status = atual
    await db.flush()
    with pytest.raises(domain_exc.ConflitoNegocioError):
        await service.alterar_status(db, aeronave.id, S.INSPECAO)
    assert aeronave.status == atual


@pytest.mark.asyncio
@pytest.mark.parametrize("funcao, situacao, edicao", [
    ("ADMINISTRADOR", 200, 200), ("ENCARREGADO", 200, 403), ("INSPETOR", 403, 403), ("MANTENEDOR", 403, 403),
])
async def test_quem_muda_a_situacao(
    client: AsyncClient, db: AsyncSession, aeronave: Aeronave, usuario: Usuario,
    funcao: str, situacao: int, edicao: int,
):
    usuario.funcao = funcao
    await db.commit()
    headers = {"Authorization": f"Bearer {criar_token_de_acesso(usuario)}"}
    url = f"/aeronaves/{aeronave.id}"
    r = await client.patch(f"{url}/status", json={"status": "INDISPONIVEL"}, headers=headers)
    assert r.status_code == situacao, r.text
    r = await client.put(url, json={"modelo": "A-29B"}, headers=headers)
    assert r.status_code == edicao, r.text
