"""
tests/unit/test_vencimentos_regras.py
Regras de vencimento corrigidas na etapa 5: a mesma situação na matriz, no
Dashboard, nos PDFs e no Calendário; prorrogações somadas; data retroativa.
"""
import uuid
from datetime import date, datetime, time, timedelta

import pypdfium2 as pdfium
import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.calendario import service as calendario
from app.modules.dashboard import service as dashboard
from app.modules.encarregado import service as encarregado
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.inspecoes import pdf_service
from app.modules.inspecoes.models import Inspecao, InspecaoOficina
from app.modules.vencimentos import service
from app.modules.vencimentos.models import (
    ControleVencimento, EquipamentoControle, ExecucaoVencimentoHistorico, ProrrogacaoVencimento, TipoControle,
)
from app.modules.vencimentos.schemas import MatrizVencimentosOut, ProrrogacaoVencimentoCreate, TipoControleCreate
from app.shared.core import exceptions as domain_exc
from app.shared.core.tempo import fuso_local, hoje_local
from tests.apoio import BET

HOJE = hoje_local()


def dias(n: int) -> date:
    return HOJE + timedelta(days=n)


class Frota:
    """Uma aeronave com posições e controles de nomes únicos por teste."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.sufixo = uuid.uuid4().hex[:5].upper()

    async def salvar(self, obj):
        self.db.add(obj)
        await self.db.flush()
        return obj

    async def aeronave(self, **extra) -> Aeronave:
        self.anv = await self.salvar(Aeronave(
            id=uuid.uuid4(), serial_number=self.sufixo, matricula=self.sufixo, modelo="A-29", **extra))
        return self.anv

    async def controle(
        self, nome: str, vence: date | None = None, *, meses: int = 12, executado: date | None = None,
        generico: str | None = None, ativo: bool = True, instalado: bool = True,
    ) -> ControleVencimento:
        """Posição, P/N, regra, item e controle; instala o item na aeronave."""
        codigo = f"{nome}{self.sufixo}"
        modelo = await self.salvar(ModeloEquipamento(
            id=uuid.uuid4(), part_number=f"PN-{codigo}", nome_generico=generico or codigo, oficina="BET"))
        slot = await self.salvar(SlotInventario(
            id=uuid.uuid4(), nome_posicao=nome, sistema=self.sufixo, posicao_xlsx=nome,
            modelo_id=modelo.id, ativo=ativo))
        tipo = await self.salvar(TipoControle(id=uuid.uuid4(), nome=codigo[:10]))
        await self.salvar(EquipamentoControle(
            id=uuid.uuid4(), modelo_id=modelo.id, tipo_controle_id=tipo.id, periodicidade_meses=meses))
        item = await self.salvar(ItemEquipamento(
            id=uuid.uuid4(), modelo_id=modelo.id, numero_serie=f"SN-{codigo}", status="ATIVO"))
        controle = await self.salvar(ControleVencimento(
            id=uuid.uuid4(), item_id=item.id, tipo_controle_id=tipo.id,
            # A coluna gravada diz sempre OK: nenhuma tela pode depender dela.
            status="OK", data_vencimento=vence, data_ultima_exec=executado))
        if instalado:
            await self.salvar(Instalacao(
                id=uuid.uuid4(), item_id=item.id, aeronave_id=self.anv.id, slot_id=slot.id,
                data_instalacao=dias(-400)))
        return controle

    async def prorrogar(self, controle: ControleVencimento, dias_a_mais: int, doc: str = "AT-1") -> date:
        prorrogacao = await service.prorrogar_vencimento(self.db, controle.id, ProrrogacaoVencimentoCreate(
            numero_documento=doc, data_concessao=HOJE, dias_adicionais=dias_a_mais), escopo=BET)
        return prorrogacao.data_nova_vencimento

    async def linha_da_matriz(self) -> dict:
        matriz = await service.montar_matriz_vencimentos(self.db, aeronave_id=self.anv.id, escopo=BET)
        return MatrizVencimentosOut.model_validate(matriz).model_dump()["aeronaves"][0]


@pytest.fixture
async def frota(db: AsyncSession) -> Frota:
    f = Frota(db)
    await f.aeronave()
    return f


# ---- LC-02: situação ----

@pytest.mark.parametrize("vence, prorrogado_ate, esperado", [
    (31, None, "OK"), (30, None, "VENCENDO"), (0, None, "VENCENDO"), (-1, None, "VENCIDO"), (None, None, "VENCIDO"),
    (-5, 8, "PRORROGADO"), (-5, 7, "VENCENDO"), (-5, 0, "VENCENDO"), (-40, -1, "VENCIDO"),
    # Prorrogado antes de vencer: não aparece como "a vencer" pela data original.
    (10, 40, "PRORROGADO"),
])
def test_situacao_pela_data_e_pela_prorrogacao(vence, prorrogado_ate, esperado):
    def data(n):
        return None if n is None else dias(n)
    assert service.calcular_status_vencimento(data(vence), HOJE, dias_aviso=30, prorrogado_ate=data(prorrogado_ate)) == esperado


async def _frota_variada(frota: Frota) -> None:
    await frota.controle("OKK", dias(200))
    await frota.controle("PERTO", dias(20))
    await frota.controle("PASSOU", dias(-500))
    await frota.controle("NUNCA", None)
    await frota.prorrogar(await frota.controle("PRORR", dias(-10)), 40)
    await frota.prorrogar(await frota.controle("FIM", dias(-25)), 30)
    # Fora da conta: posição inativa e item na prateleira.
    await frota.controle("INATIVA", dias(-9), ativo=False)
    await frota.controle("ESTOQUE", dias(-9), instalado=False)


@pytest.mark.asyncio
async def test_matriz_dashboard_e_frota_contam_igual(db: AsyncSession, frota: Frota):
    await _frota_variada(frota)

    linha = await frota.linha_da_matriz()
    pela_matriz = {s["nome_posicao"]: s["controles"][0]["status"] for s in linha["slots"] if s["numero_serie"]}
    assert pela_matriz == {
        "OKK": "OK", "PERTO": "VENCENDO", "PASSOU": "VENCIDO", "NUNCA": "VENCIDO",
        "PRORR": "PRORROGADO", "FIM": "VENCENDO",
    }
    assert {s.posicao: s.status for s in await service.listar_situacoes(db, ["BET"])} == pela_matriz

    resumo = await dashboard.get_vencimentos_summary(db, escopo=BET)
    assert (resumo.ok, resumo.vencendo, resumo.vencido, resumo.prorrogado) == (1, 2, 2, 1)
    agregada = next(a for a in await dashboard.get_frota_agregada(db, escopo=BET) if a.matricula == frota.sufixo)
    assert (agregada.vencimentos_vencidos, agregada.vencimentos_vencendo) == (2, 2)


@pytest.mark.asyncio
async def test_aeronave_inativa_fica_fora(db: AsyncSession):
    frota = Frota(db)
    await frota.aeronave(status="INATIVA")
    await frota.controle("PASSOU", dias(-5))
    assert await service.listar_situacoes(db, ["BET"]) == []


@pytest.mark.asyncio
@pytest.mark.parametrize("dias_a_mais, esperado", [(60, "OK"), (15, "VENCENDO"), (5, "VENCIDO")])
async def test_aeronave_so_com_item_prorrogado(frota: Frota, dias_a_mais: int, esperado: str):
    await frota.prorrogar(await frota.controle("ELT", dias(-10)), dias_a_mais)
    assert (await frota.linha_da_matriz())["status_vencimento"] == esperado


@pytest.mark.asyncio
@pytest.mark.parametrize("gerar", [pdf_service.gerar_pdf_ordem_inspecao, pdf_service.gerar_pdf_checklist_inspecao])
async def test_pdfs_mostram_situacao_e_prazo_que_valem_hoje(db: AsyncSession, frota: Frota, gerar):
    await _frota_variada(frota)
    autor = await frota.salvar(Usuario(
        id=uuid.uuid4(), nome="Autor", posto="3S", funcao="INSPETOR",
        username=frota.sufixo.lower(), senha_hash="x", trigrama="AUT"))
    inspecao = await frota.salvar(Inspecao(
        aeronave_id=frota.anv.id, status="ABERTA", aberto_por_id=autor.id, vinculos_oficina=[InspecaoOficina(oficina="BET")]))
    await db.commit()

    pdf = pdfium.PdfDocument((await gerar(db, inspecao.id, BET))[1])
    texto = "".join(p.get_textpage().get_text_range() for p in pdf)
    pdf.close()
    contagem = {s: texto.count(f"({s})") for s in ("OK", "VENCENDO", "VENCIDO", "PRORROGADO")}
    assert contagem == {"OK": 1, "VENCENDO": 2, "VENCIDO": 2, "PRORROGADO": 1}
    assert f"{dias(30):%d/%m/%Y}" in texto, "o prazo impresso é o prorrogado"
    assert "INATIVA" not in texto


# ---- Prorrogações ----

@pytest.mark.asyncio
async def test_segunda_prorrogacao_soma_e_cancelar_volta_a_anterior(db: AsyncSession, frota: Frota):
    controle = await frota.controle("ELT", dias(-10))
    assert await frota.prorrogar(controle, 30, "AT-1") == dias(20)
    assert await frota.prorrogar(controle, 30, "AT-2") == dias(50)
    assert await frota.prorrogar(controle, 15, "AT-3") == dias(65)

    async def ativas() -> list[str]:
        return list(await db.scalars(select(ProrrogacaoVencimento.numero_documento).where(
            ProrrogacaoVencimento.controle_id == controle.id, ProrrogacaoVencimento.ativo.is_(True))))

    assert await ativas() == ["AT-3"]
    assert (await service.cancelar_prorrogacao(db, controle.id, escopo=BET), await ativas()) == (dias(50), ["AT-2"])
    assert (await service.cancelar_prorrogacao(db, controle.id, escopo=BET), await ativas()) == (dias(20), ["AT-1"])
    assert (await service.cancelar_prorrogacao(db, controle.id, escopo=BET), await ativas()) == (None, [])
    with pytest.raises(domain_exc.ConflitoNegocioError):
        await service.cancelar_prorrogacao(db, controle.id, escopo=BET)


@pytest.mark.asyncio
async def test_prorrogacao_anterior_a_execucao_nao_volta(db: AsyncSession, frota: Frota):
    usuario = await frota.salvar(Usuario(
        id=uuid.uuid4(), nome="U", posto="3S", funcao="MANTENEDOR",
        username=frota.sufixo.lower(), senha_hash="x", trigrama="USR"))
    controle = await frota.controle("ELT", dias(-10), executado=dias(-375))
    await frota.prorrogar(controle, 30)
    await service.registrar_execucao(db, controle.id, HOJE, usuario.id, escopo=BET)
    novo = controle.data_vencimento
    assert await frota.prorrogar(controle, 10) == novo + timedelta(days=10)
    assert await service.cancelar_prorrogacao(db, controle.id, escopo=BET) is None


@pytest.mark.parametrize("campos", [
    {"dias_adicionais": 0}, {"dias_adicionais": -30}, {"dias_adicionais": 366},
    {"numero_documento": "  "}, {"motivo": "x" * 501},
])
def test_prorrogacao_invalida_e_recusada(campos: dict):
    with pytest.raises(ValidationError):
        ProrrogacaoVencimentoCreate(
            **{"numero_documento": "AT-1", "data_concessao": HOJE, "dias_adicionais": 30, **campos})


# ---- LC-111: data retroativa ----

@pytest.mark.asyncio
async def test_mantenedor_lanca_data_retroativa_com_motivo(
    client: AsyncClient, db: AsyncSession, frota: Frota, usuario_mantenedor_e_token: dict,
):
    """O caso da bateria do ELT: executado hoje, bateria fabricada em ago/2024."""
    controle = await frota.controle("ELT", dias(1800), meses=60, executado=HOJE)
    await db.commit()
    url, h = f"/vencimentos/{controle.id}/executar", usuario_mantenedor_e_token["headers"]
    corpo = {"data_ultima_exec": "2024-08-31"}

    for incompleto in ({}, {"confirmar_retroativa": True}, {"confirmar_retroativa": True, "observacao": "  "},
                       {"observacao": "sem confirmar"}):
        r = await client.patch(url, headers=h, json={**corpo, **incompleto})
        assert r.status_code == 409 and "31/08/2024" in r.json()["detail"], r.text

    r = await client.patch(url, headers=h, json={
        **corpo, "confirmar_retroativa": True, "observacao": "Bateria de ago/2024"})
    assert r.status_code == 200, r.text
    assert (r.json()["data_ultima_exec"], r.json()["data_vencimento"]) == ("2024-08-31", "2029-08-31")

    registro = await db.scalar(select(ExecucaoVencimentoHistorico).where(
        ExecucaoVencimentoHistorico.controle_id == controle.id))
    assert (registro.observacao, registro.executado_por_id) == (
        "Bateria de ago/2024", usuario_mantenedor_e_token["usuario"].id)
    pendentes = await encarregado.listar_pendentes(db, escopo=BET)
    assert "Executado em 31/08/2024: Bateria de ago/2024" in pendentes.model_dump_json()


# ---- Calendário ----

@pytest.mark.asyncio
async def test_calendario_agrupa_vencimentos_por_aeronave_e_dia(
    db: AsyncSession, frota: Frota, usuario_mantenedor_e_token: dict,
):
    await frota.controle("ELT", dias(3))
    await frota.prorrogar(await frota.controle("VADR", dias(-27)), 30)
    await frota.controle("MDP1", dias(5))
    await frota.controle("LONGE", dias(90))
    await frota.controle("NUNCA", None)
    await frota.controle("INATIVA", dias(3), ativo=False)

    inicio = datetime.combine(HOJE, time.min, tzinfo=fuso_local())
    eventos = [e for e in await calendario.get_events(
        db, inicio, inicio + timedelta(days=7), usuario_mantenedor_e_token["usuario"], escopo=BET) if e.source == "vencimento"]

    assert [(e.start.date(), e.title) for e in eventos] == [
        (dias(3), f"Venc. {frota.sufixo} (2 itens)"),
        (dias(5), f"Venc. {frota.sufixo} MDP1 MDP1{frota.sufixo}"),
    ]
    assert "ELT" in eventos[0].notes and "(prorrogado)" in eventos[0].notes
    assert not any(e.can_edit or e.can_delete for e in eventos)


# ---- Matriz e cadastro ----

@pytest.mark.asyncio
async def test_matriz_sem_posicao_inativa_e_com_nomes_genericos_repetidos(db: AsyncSession, frota: Frota):
    nome = f"RADIO{frota.sufixo}"
    a = await frota.controle("R1", dias(90), generico=nome)
    b = await frota.controle("R2", dias(90), generico=nome)
    await frota.controle("VAZIA", dias(90), ativo=False, instalado=False)

    matriz = await service.montar_matriz_vencimentos(db, aeronave_id=frota.anv.id, escopo=BET)
    tipos = {await db.scalar(select(TipoControle.nome).where(TipoControle.id == c.tipo_controle_id)) for c in (a, b)}
    assert set(matriz["cabecalho"][nome]) == tipos
    assert [s["nome_posicao"] for s in matriz["aeronaves"][0]["slots"]] == ["R1", "R2"]
    assert matriz["aeronaves"][0]["status_vencimento"] == "OK", "posição inativa não deixa a aeronave incompleta"


@pytest.mark.asyncio
async def test_consulta_por_item_considera_a_prorrogacao(
    client: AsyncClient, db: AsyncSession, frota: Frota, usuario_mantenedor_e_token: dict,
):
    controle = await frota.controle("ELT", dias(-10))
    await frota.prorrogar(controle, 40)
    await db.commit()
    r = await client.get(f"/vencimentos/itens/{controle.item_id}", headers=usuario_mantenedor_e_token["headers"])
    dados = r.json()[0]
    assert (dados["status"], dados["prorrogado"], dados["data_nova_vencimento"]) == (
        "PRORROGADO", True, dias(30).isoformat())


@pytest.mark.asyncio
async def test_codigo_do_controle_sem_espacos_nas_pontas(db: AsyncSession):
    nome = uuid.uuid4().hex[:6]
    assert (await service.criar_tipo_controle(db, TipoControleCreate(nome=f"  {nome} "))).nome == nome.upper()
    with pytest.raises(domain_exc.ConflitoNegocioError):
        await service.criar_tipo_controle(db, TipoControleCreate(nome=nome))
    with pytest.raises(ValidationError):
        TipoControleCreate(nome="   ")


def test_carga_de_regras_usa_pn_que_existe():
    """A regra do MDP apontava para um P/N que o cadastro inicial não cria (LC-57)."""
    import ast
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2] / "scripts/seed"
    pns = {n.value for n in ast.walk(ast.parse((raiz / "seed_modelos.py").read_text(encoding="utf-8")))
           if isinstance(n, ast.Constant)}
    regras = next(n.value for n in ast.walk(ast.parse((raiz / "seed_vencimentos.py").read_text(encoding="utf-8")))
                  if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "REGRAS")
    assert {pn for pn, _, _ in ast.literal_eval(regras)} <= pns
