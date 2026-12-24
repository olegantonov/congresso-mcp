"""Nenhuma pesquisa, argumento, URL com parâmetro ou IP pode aparecer em log, no sucesso e no erro."""

import logging

import httpx
import pytest
from camara_client import BASE_URL as CAMARA_URL
from senado_client import BASE_URL as SENADO_URL

from congresso_mcp import clientes
from congresso_mcp.transporte import TransporteOficial

pytestmark = pytest.mark.anyio

MARCA = "MARCADORSECRETO7731"


def _http(base, handler):
    transporte = TransporteOficial(1_000_000, 4, 1000, dentro=httpx.MockTransport(handler))
    return httpx.AsyncClient(base_url=base, transport=transporte, follow_redirects=True)


@pytest.fixture
def apis_reais_com_dubles():
    """Clientes reais das bibliotecas (os que gravam a URL em log), com a rede trocada por um dublê."""
    modo = {"status": 200}

    def handler(req):
        if modo["status"] != 200:
            return httpx.Response(modo["status"], text="erro")
        return httpx.Response(200, json={"dados": [], "links": []} if "camara" in req.url.host else [])

    camara = clientes._CamaraLimitada()
    camara.client = _http(CAMARA_URL, handler)
    senado = clientes._SenadoLimitado()
    senado.client = _http(SENADO_URL, handler)
    clientes._estado.camara, clientes._estado.senado = camara, senado
    yield modo
    clientes._estado.camara = clientes._estado.senado = None


CHAMADAS = [
    ("camara_buscar_deputados", {"nome": MARCA}),
    ("senado_pesquisar_materias", {"termo": MARCA, "ano": 2024}),
    ("senado_pesquisar_materias", {"autor": MARCA, "sigla": "PL", "numero": 1}),
]


@pytest.mark.parametrize("status", [200, 400, 500])
@pytest.mark.parametrize(("ferramenta", "argumentos"), CHAMADAS)
async def test_pesquisa_nao_vai_para_log(
    cliente, apis_reais_com_dubles, caplog, capsys, monkeypatch, ferramenta, argumentos, status
):
    monkeypatch.setattr("asyncio.sleep", _sem_espera)
    apis_reais_com_dubles["status"] = status
    with caplog.at_level(logging.DEBUG):
        resultado = await cliente.call_tool(ferramenta, argumentos)
    saida = capsys.readouterr()
    textos = [caplog.text, saida.out, saida.err, resultado.content[0].text if status != 200 else ""]
    for texto in textos:
        assert MARCA not in texto
        assert "https://" not in texto
    assert resultado.is_error == (status != 200)


async def _sem_espera(*_):
    return None


async def test_erro_ao_usuario_continua_util_e_sem_url(cliente, apis_reais_com_dubles, monkeypatch):
    monkeypatch.setattr("asyncio.sleep", _sem_espera)
    apis_reais_com_dubles["status"] = 400
    resultado = await cliente.call_tool("camara_buscar_deputados", {"nome": MARCA})
    texto = resultado.content[0].text
    assert resultado.is_error
    assert "API oficial" in texto and "HTTP 400" in texto
    assert "http" not in texto.replace("HTTP", "")
    assert MARCA not in texto


async def test_excecao_inesperada_nao_vaza_argumento(cliente, camara_falsa, caplog):
    camara_falsa.erro = RuntimeError(f"falha com {MARCA} em https://x.example/?q={MARCA}")
    with caplog.at_level(logging.DEBUG):
        resultado = await cliente.call_tool("camara_buscar_deputados", {"nome": MARCA})
    assert resultado.is_error
    assert MARCA not in resultado.content[0].text
    assert MARCA not in caplog.text
