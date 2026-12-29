"""LC-119: foto de até 5 MB é aceita, sempre vira WebP e é comprimida uma por vez."""

import io
import os
import threading
import time
import uuid
from datetime import date

import pytest
from PIL import Image

from app.bootstrap.config import Settings, get_settings
from app.modules.aeronaves.models import Aeronave
from app.modules.panes import service as panes_service
from app.modules.panes.models import Anexo
from app.shared.services.image.pipeline import process_image
from tests.apoio import nova_pane

MB = 1024 * 1024


def _granulada(largura, altura, formato, **opcoes) -> bytes:
    """Ruído puro: o imgdiet não alcança a qualidade pedida e só copia o original."""
    saida = io.BytesIO()
    Image.frombytes("RGB", (largura, altura), os.urandom(largura * altura * 3)).save(saida, formato, **opcoes)
    return saida.getvalue()


def _webp(dados: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(dados))
    assert img.format == "WEBP"
    return img


def test_print_com_muito_detalhe_vira_webp_menor():
    original = _granulada(700, 700, "PNG")
    comprimida = process_image(original, filename_hint="print.png")
    assert _webp(comprimida).size == (700, 700) and len(comprimida) < len(original)


def test_foto_em_pe_continua_em_pe():
    exif = Image.Exif()
    exif[0x0112] = 6  # deitada no arquivo, com a marca de girar
    img = _webp(process_image(_granulada(600, 400, "JPEG", quality=60, exif=exif), filename_hint="foto.jpg"))
    assert img.size == (400, 600) and img.getexif().get(0x0112, 1) == 1


def test_transparencia_e_mantida():
    saida = io.BytesIO()
    Image.frombytes("RGBA", (500, 500), os.urandom(500 * 500 * 4)).save(saida, "PNG")
    assert _webp(process_image(saida.getvalue(), filename_hint="a.png")).mode == "RGBA"


def test_foto_enorme_sai_no_tamanho_da_tela():
    saida = io.BytesIO()
    Image.effect_noise((8000, 6000), 20).convert("RGB").save(saida, "JPEG", quality=40)
    largura, altura = _webp(process_image(saida.getvalue(), filename_hint="48mp.jpg")).size
    assert largura == 1654 and altura in (1240, 1241)


def test_limite_padrao_e_de_5_mb():
    assert Settings.model_fields["max_upload_size_mb"].default == 5


@pytest.fixture()
async def pane(db, usuario_e_token):
    sufixo = uuid.uuid4().hex[:6]
    aeronave = Aeronave(
        serial_number=f"LC-{sufixo}", matricula=f"L{sufixo}", modelo="A-29", data_inicio_operacao=date(2020, 1, 1)
    )
    db.add(aeronave)
    await db.flush()
    pane = nova_pane(aeronave_id=aeronave.id, descricao="Foto", criado_por_id=usuario_e_token["usuario"].id)
    db.add(pane)
    await db.flush()
    return pane


async def test_aceita_perto_do_limite_e_recusa_acima(client, pane, usuario_e_token, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_size_mb", 5)

    async def nada(*_args):
        pass

    monkeypatch.setattr(panes_service, "processar_imagem_background", nada)
    foto = _granulada(200, 200, "JPEG")

    async def enviar(tamanho):
        return await client.post(
            f"/panes/{pane.id}/anexos", headers=usuario_e_token["headers"],
            files={"arquivo": ("foto.jpg", foto.ljust(tamanho, b"\0"), "image/jpeg")},
        )

    assert (await enviar(5 * MB)).status_code == 201
    recusada = await enviar(5 * MB + 1)
    assert recusada.status_code == 413 and "máximo permitido de 5 MB" in recusada.json()["detail"]


async def test_a_foto_guardada_e_entregue_e_a_comprimida(client, pane, db, usuario_e_token, monkeypatch):
    """De ponta a ponta: o WebP era recusado ao gravar e o original ficava no lugar."""
    anexo = Anexo(id=uuid.uuid4(), pane_id=pane.id, caminho_arquivo="processando", tipo="IMAGEM")
    db.add(anexo)
    await db.flush()

    async def atualizar(_anexo_id, caminho, **_):
        anexo.caminho_arquivo = caminho
        await db.flush()

    monkeypatch.setattr(panes_service, "_atualizar_caminho_anexo_se_pendente", atualizar)
    original = _granulada(1800, 1200, "JPEG", quality=90)
    await panes_service.processar_imagem_background(anexo.id, original, "IMG_0001.JPG", "image/jpeg")
    assert anexo.caminho_arquivo.endswith(".webp")

    # No contêiner, a lista de tipos do sistema não conhece WebP.
    monkeypatch.setattr("starlette.responses.guess_type", lambda *_: (None, None))
    r = await client.get(f"/panes/{pane.id}/anexos/{anexo.id}/download", headers=usuario_e_token["headers"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp"
    assert _webp(r.content).width <= 1654 and len(r.content) < len(original)


async def test_comprime_uma_foto_por_vez(monkeypatch):
    import asyncio

    ativas, pico, trava = 0, 0, threading.Lock()

    def lenta(dados, **_):
        nonlocal ativas, pico
        with trava:
            ativas += 1
            pico = max(pico, ativas)
        time.sleep(0.05)
        with trava:
            ativas -= 1
        return dados

    class Guarda:
        async def upload(self, *_):
            return "foto.webp"

    prontas = []

    async def atualizar(anexo_id, caminho, **_):
        prontas.append(caminho)

    monkeypatch.setattr("app.shared.services.image.pipeline.process_image", lenta)
    monkeypatch.setattr(panes_service, "get_storage_service", Guarda)
    monkeypatch.setattr(panes_service, "_atualizar_caminho_anexo_se_pendente", atualizar)
    await asyncio.gather(*(
        panes_service.processar_imagem_background(uuid.uuid4(), b"x", "foto.jpg", "image/jpeg") for _ in range(4)
    ))
    assert pico == 1 and prontas == ["foto.webp"] * 4
