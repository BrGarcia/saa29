"""
tests/unit/test_conferencia_siloms.py
Conferência do inventário com a planilha do SILOMS (somente leitura).
"""
import io
import uuid
import zipfile
from datetime import date

import pytest
from httpx import AsyncClient
from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.equipamentos import conferencia_service, xlsx_service
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.equipamentos.schemas import ResultadoConferencia as R
from app.modules.vencimentos.models import ControleVencimento
from app.shared.core import exceptions as domain_exc
from tests.apoio import BET

URL = "/equipamentos/inventario/conferencia-siloms"
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _planilha(*linhas: tuple) -> bytes:
    """Monta a planilha a partir de tuplas (P/N, posição, S/N)."""
    wb = Workbook()
    wb.active.append(["-", "PN", "-", "-", "POS", "SN"])
    for pn, posicao, sn in linhas:
        wb.active.append([None, pn, None, None, posicao, sn])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class Cenario:
    """Uma aeronave e suas posições, com P/N únicos por teste."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.sufixo = uuid.uuid4().hex[:6].upper()
        self.aeronave = Aeronave(
            id=uuid.uuid4(), serial_number=f"AN-{self.sufixo}", matricula=self.sufixo,
            modelo="A-29", data_inicio_operacao=date(2020, 1, 1),
        )
        db.add(self.aeronave)

    def pn(self, nome: str) -> str:
        return f"{self.sufixo}{nome}"

    async def posicao(self, nome: str, pn: str, posicao_xlsx: str, sn: str | None) -> SlotInventario:
        modelo = (await self.db.execute(
            select(ModeloEquipamento).where(ModeloEquipamento.part_number == pn)
        )).scalar_one_or_none()
        if modelo is None:
            modelo = ModeloEquipamento(id=uuid.uuid4(), part_number=pn, nome_generico="RADIO", oficina="BET")
            self.db.add(modelo)
        slot = SlotInventario(
            id=uuid.uuid4(), nome_posicao=f"{nome}-{self.sufixo}", sistema="CEI",
            modelo_id=modelo.id, posicao_xlsx=posicao_xlsx,
        )
        self.db.add(slot)
        await self.db.flush()
        if sn:
            item = ItemEquipamento(id=uuid.uuid4(), modelo_id=modelo.id, numero_serie=sn, status="ATIVO")
            self.db.add(item)
            await self.db.flush()
            self.db.add(Instalacao(
                id=uuid.uuid4(), item_id=item.id, aeronave_id=self.aeronave.id,
                slot_id=slot.id, data_instalacao=date(2026, 1, 1),
            ))
            await self.db.flush()
        return slot

    async def conferir(self, *linhas: tuple):
        resultado = await conferencia_service.conferir_com_siloms(
            self.db, self.aeronave.id, _planilha(*linhas), conferido_por="ABC", escopo=BET
        )
        por_nome = {i.nome_posicao.removesuffix(f"-{self.sufixo}"): i for i in resultado.itens}
        return resultado, por_nome


@pytest.mark.asyncio
async def test_sn_diferente_reune_numeros_distintos_e_ausentes(db: AsyncSession):
    c = Cenario(db)
    pn = c.pn("A-01")
    await c.posicao("DISTINTO", pn, "P1", "100")
    await c.posicao("SO_SAA29", pn, "P2", "200")
    await c.posicao("SO_SILOMS", pn, "P3", None)
    await c.posicao("IGUAL", pn, "P4", "400")
    await c.posicao("VAZIO", pn, "P5", None)

    resultado, itens = await c.conferir(
        (pn, "P1", "101"), (pn, "P2", None), (pn, "P3", "300"), (pn, "P4", "400"), (pn, "P5", "-"),
    )

    assert itens["DISTINTO"].resultado == R.SN_DIFERENTE
    assert (itens["DISTINTO"].sn_saa29, itens["DISTINTO"].sn_siloms) == ("100", "101")
    assert itens["SO_SAA29"].resultado == R.SN_DIFERENTE
    assert itens["SO_SAA29"].detalhe == "Sem S/N no SILOMS."
    assert itens["SO_SILOMS"].resultado == R.SN_DIFERENTE
    assert itens["SO_SILOMS"].detalhe == "Sem S/N no SAA29."
    assert itens["IGUAL"].resultado == R.IGUAL
    assert itens["VAZIO"].resultado == R.IGUAL
    assert resultado.sn_diferentes == 3
    assert resultado.matricula == c.sufixo


@pytest.mark.asyncio
async def test_comparacao_ignora_caixa_e_espacos(db: AsyncSession):
    c = Cenario(db)
    pn = c.pn("B-01")
    await c.posicao("RADIO", pn, "P1", "0205U")
    _, itens = await c.conferir((f" {pn.lower()} ", " p1 ", " 0205u "))
    assert itens["RADIO"].resultado == R.IGUAL


@pytest.mark.asyncio
async def test_nao_localizado_explica_o_motivo(db: AsyncSession):
    c = Cenario(db)
    await c.posicao("OUTRA_POS", c.pn("C-01"), "TEC", "1")
    await c.posicao("DUAS_VERSOES", c.pn("D-01"), "CAD", "2")
    await c.posicao("AUSENTE", c.pn("E-01"), "FC", "3")
    await c.posicao("PAR_1", c.pn("F-01"), "MF1", "4")
    await c.posicao("PAR_2", c.pn("F-01"), "MF2", "5")

    resultado, itens = await c.conferir(
        (c.pn("C-01"), "CEL", "1"), (c.pn("D-02"), "CAD", "2"), (c.pn("D-03"), "CAD", "2"),
        (c.pn("F-01"), "MF1", "4"),
    )

    for nome in ("OUTRA_POS", "DUAS_VERSOES", "AUSENTE", "PAR_2"):
        assert itens[nome].resultado == R.NAO_LOCALIZADO
        assert itens[nome].sn_siloms is None
    assert "na posição CEL, S/N 1" in itens["OUTRA_POS"].detalhe
    assert "No SAA29 a posição é TEC" in itens["OUTRA_POS"].detalhe
    assert c.pn("D-02") in itens["DUAS_VERSOES"].detalhe and c.pn("D-03") in itens["DUAS_VERSOES"].detalhe
    assert itens["AUSENTE"].detalhe == "O P/N não aparece na planilha."
    # MF1 já casou com outra posição: não é oferecida como pista para MF2.
    assert itens["PAR_2"].detalhe == "O P/N está na planilha, mas não na posição MF2."
    assert resultado.nao_localizados >= 4


@pytest.mark.asyncio
async def test_final_de_pn_diferente_compara_o_sn_e_avisa(db: AsyncSession):
    c = Cenario(db)
    await c.posicao("DVR", c.pn("D-1-01"), "CAD", "2")
    await c.posicao("MDP", c.pn("E-1-01"), "EL1", "5")
    await c.posicao("OUTRO", c.pn("F-1-01"), "FC", "7")

    _, itens = await c.conferir(
        (c.pn("D-1-03"), "CAD", "2"), (c.pn("E-1-02"), "EL1", "6"), (c.pn("F-2-01"), "FC", "7"),
    )

    assert itens["DVR"].resultado == R.IGUAL
    assert itens["DVR"].detalhe == f"P/N no SILOMS: {c.pn('D-1-03')}."
    assert (itens["MDP"].resultado, itens["MDP"].sn_siloms) == (R.SN_DIFERENTE, "6")
    assert c.pn("E-1-02") in itens["MDP"].detalhe
    assert itens["OUTRO"].resultado == R.NAO_LOCALIZADO


@pytest.mark.asyncio
async def test_beacon_nao_e_comparado_e_totais_fecham(db: AsyncSession):
    c = Cenario(db)
    pn = c.pn("G-01")
    await c.posicao("BEACON", xlsx_service.PN_FORA_DA_PLANILHA, f"B{c.sufixo}", f"BC{c.sufixo}")
    await c.posicao("RADIO", pn, "P1", "1")
    resultado, itens = await c.conferir((pn, "P1", "1"))
    assert itens["BEACON"].resultado == R.NAO_COMPARADO
    nao_comparados = sum(i.resultado == R.NAO_COMPARADO for i in resultado.itens)
    assert resultado.sn_diferentes + resultado.nao_localizados + resultado.iguais + nao_comparados == resultado.total


@pytest.mark.asyncio
async def test_conferencia_nao_altera_o_banco(db: AsyncSession):
    c = Cenario(db)
    pn = c.pn("H-01")
    slot = await c.posicao("RADIO", pn, "P1", "1")
    await c.posicao("VAZIO", pn, "P2", None)
    tabelas = (Instalacao, ItemEquipamento, ControleVencimento, SlotInventario)

    async def contagens():
        return [(await db.execute(select(func.count()).select_from(t))).scalar_one() for t in tabelas]

    antes = await contagens()
    await c.conferir((pn, "P1", "999"), (pn, "P2", "888"))

    assert not db.new and not db.dirty and not db.deleted
    assert await contagens() == antes
    sn = (await db.execute(
        select(ItemEquipamento.numero_serie).join(Instalacao, Instalacao.item_id == ItemEquipamento.id)
        .where(Instalacao.slot_id == slot.id, Instalacao.data_remocao.is_(None))
    )).scalar_one()
    assert sn == "1"


@pytest.mark.asyncio
@pytest.mark.parametrize("conteudo", [b"isto nao e uma planilha", b""])
async def test_arquivo_ilegivel_da_422(db: AsyncSession, conteudo: bytes):
    c = Cenario(db)
    await db.flush()
    with pytest.raises(domain_exc.SAA29BaseException) as erro:
        await conferencia_service.conferir_com_siloms(db, c.aeronave.id, conteudo, "ABC", escopo=BET)
    assert erro.value.status_code == 422


@pytest.mark.asyncio
async def test_planilha_sem_equipamentos_da_422(db: AsyncSession):
    c = Cenario(db)
    await db.flush()
    with pytest.raises(domain_exc.SAA29BaseException) as erro:
        await conferencia_service.conferir_com_siloms(db, c.aeronave.id, _planilha(), "ABC", escopo=BET)
    assert erro.value.status_code == 422
    assert "Nenhum equipamento" in erro.value.detail


def test_planilha_que_se_expande_demais_e_recusada(monkeypatch):
    monkeypatch.setattr(xlsx_service, "_MAX_DESCOMPACTADO", 1000)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * 5000)
    with pytest.raises(ValueError):
        xlsx_service.validar_tamanho_descompactado(buf.getvalue())


@pytest.mark.asyncio
async def test_rota_aberta_ao_mantenedor(client: AsyncClient, db: AsyncSession, usuario_mantenedor_e_token: dict):
    c = Cenario(db)
    pn = c.pn("I-01")
    await c.posicao("RADIO", pn, "P1", "1")
    resposta = await client.post(
        URL, headers=usuario_mantenedor_e_token["headers"], data={"aeronave_id": str(c.aeronave.id)},
        files={"file": ("qualquer nome.xlsx", _planilha((pn, "P1", "2")), MIME)},
    )
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert corpo["matricula"] == c.sufixo
    assert corpo["conferido_por"]
    linha = next(i for i in corpo["itens"] if i["part_number"] == pn)
    assert linha["resultado"] == "SN_DIFERENTE"


@pytest.mark.asyncio
async def test_rota_exige_login(client: AsyncClient):
    resposta = await client.post(
        URL, data={"aeronave_id": str(uuid.uuid4())}, files={"file": ("a.xlsx", _planilha(), MIME)},
    )
    assert resposta.status_code in (401, 403)


@pytest.mark.asyncio
@pytest.mark.parametrize("nome, conteudo, esperado", [
    ("a.pdf", b"%PDF", 400),
    ("a.xlsx", b"0" * (6 * 1024 * 1024), 413),
    ("a.xlsx", b"nada", 404),
], ids=["extensao", "tamanho", "aeronave_inexistente"])
async def test_rota_recusa_entradas_invalidas(
    client: AsyncClient, usuario_e_token: dict, nome: str, conteudo: bytes, esperado: int,
):
    """404: a aeronave informada não existe."""
    resposta = await client.post(
        URL, headers=usuario_e_token["headers"], data={"aeronave_id": str(uuid.uuid4())},
        files={"file": (nome, conteudo, MIME)},
    )
    assert resposta.status_code == esperado
