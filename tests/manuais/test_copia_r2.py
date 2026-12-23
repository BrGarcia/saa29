"""Cópia do acervo no R2, com um balde de mentira: o R2 de verdade só entra na etapa 11."""

import shutil

import fabrica_pdf as f
import pytest

from app.modules.manuais import atualizacao, copia_r2
from app.modules.manuais.atualizacao import Lugar


class BaldeDeTeste:
    def __init__(self):
        self.objetos, self.enviados, self.falhar_em = {}, [], None

    def ler_json(self, chave):
        return self.objetos.get(chave)

    def gravar_json(self, chave, dados):
        self.objetos[chave] = dados

    def enviar(self, arquivo, chave):
        if self.falhar_em and self.falhar_em in chave:
            raise OSError("sem rede")
        self.objetos[chave] = arquivo.read_bytes()
        self.enviados.append(chave.removeprefix(copia_r2.PREFIXO))

    def baixar(self, chave, arquivo):
        arquivo.write_bytes(self.objetos[chave])


@pytest.fixture()
def lugar(acervo, tmp_path):
    shutil.copytree(acervo, tmp_path / "acervo", copy_function=shutil.copy2)
    return Lugar.de(tmp_path / "acervo", tmp_path / "indice")


def nada(*_):
    pass


def arquivos(data):
    # pastas vazias e arquivos ocultos não fazem parte da cópia
    return {
        p.relative_to(data).as_posix(): p.read_bytes()
        for p in data.rglob("*") if p.is_file() and not p.name.startswith(".")
    }  # fmt: skip


def test_envia_tudo_e_depois_so_o_que_mudou(lugar):
    balde = BaldeDeTeste()
    assert len(copia_r2.pendentes(lugar)) == 6
    copia_r2.enviar(lugar, balde, nada)
    assert sorted(balde.enviados) == sorted(
        f"{n}.tar" for n in ("MAN_A_0001", "MAN_B_0002", f.CMM, f.BOLETINS, f.SEM_TIPO, "_raiz")
    )
    assert copia_r2.pendentes(lugar) == []
    balde.enviados.clear()
    assert copia_r2.enviar(lugar, balde, nada) == [] and balde.enviados == []
    f.criar_pdf(lugar.data / "MAN_A_0001" / "NOVO.PDF", 1, "x")
    assert copia_r2.pendentes(lugar) == ["MAN_A_0001"]
    assert copia_r2.enviar(lugar, balde, nada) == ["MAN_A_0001"]
    assert balde.enviados == ["MAN_A_0001.tar"]


def test_servidor_novo_recebe_o_acervo_identico(lugar, tmp_path):
    balde = BaldeDeTeste()
    copia_r2.enviar(lugar, balde, nada)
    outro = Lugar.de(tmp_path / "vps" / "acervo", tmp_path / "vps" / "indice")
    assert len(copia_r2.baixar(outro, balde, nada)) == 6
    assert arquivos(outro.data) == arquivos(lugar.data)
    assert copia_r2.baixar(outro, balde, nada) == []  # o que já existe não é tocado


def test_rede_que_cai_no_meio_continua_de_onde_parou(lugar):
    balde = BaldeDeTeste()
    balde.falhar_em = "MAN_B"
    with pytest.raises(OSError):
        copia_r2.enviar(lugar, balde, nada)
    feitos = set(balde.enviados)
    balde.falhar_em = None
    balde.enviados.clear()
    copia_r2.enviar(lugar, balde, nada)
    assert feitos and not feitos & set(balde.enviados)


def test_manual_retirado_sai_do_conteudo_mas_nao_e_apagado(lugar, tmp_path):
    balde = BaldeDeTeste()
    copia_r2.enviar(lugar, balde, nada)
    shutil.rmtree(lugar.data / f.CMM)
    assert copia_r2.enviar(lugar, balde, nada) == []
    assert f.CMM not in balde.objetos[copia_r2.CONTEUDO]["pacotes"]
    assert f"{copia_r2.PREFIXO}{f.CMM}.tar" in balde.objetos


def test_copia_alterada_no_r2_nao_entra(lugar, tmp_path):
    balde = BaldeDeTeste()
    copia_r2.enviar(lugar, balde, nada)
    balde.objetos[f"{copia_r2.PREFIXO}MAN_A_0001.tar"] = balde.objetos[
        f"{copia_r2.PREFIXO}{f.CMM}.tar"
    ]
    outro = Lugar.de(tmp_path / "vps" / "acervo", tmp_path / "vps" / "indice")
    with pytest.raises(copia_r2.CopiaInvalida):
        copia_r2.baixar(outro, balde, nada)
    assert not (outro.data / "MAN_A_0001").exists()


def test_falha_no_r2_nao_desfaz_a_atualizacao(lugar):
    balde = BaldeDeTeste()
    balde.falhar_em = "tar"
    eu = {"id": "1", "nome": "ENC"}
    reg = atualizacao.pedir(lugar, "retirar", eu, nada, pasta=f.CMM)
    reg = atualizacao.executar(lugar, reg["id"], copia_r2.copiar(balde))
    assert reg["estado"] == "concluida" and reg["retirados"] == [f.CMM]
    assert any("R2 não terminou" in a for a in reg["avisos"])
    reg = atualizacao.pedir(lugar, "copiar", eu, nada)
    assert atualizacao.executar(lugar, reg["id"], copia_r2.copiar(balde))["estado"] == "erro"
    balde.falhar_em = None
    reg = atualizacao.pedir(lugar, "copiar", eu, nada)
    reg = atualizacao.executar(lugar, reg["id"], copia_r2.copiar(balde))
    assert reg["estado"] == "concluida" and reg["r2"] == "enviada"


def test_sem_configuracao_nao_ha_copia():
    assert copia_r2.balde_das_configuracoes() is None
