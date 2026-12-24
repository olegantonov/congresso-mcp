"""Transporte das APIs oficiais: só HTTPS, só os três hosts, teto de bytes."""

import gzip

import httpx
import pytest
from camara_client import CamaraAPIError

from congresso_mcp import clientes
from congresso_mcp.transporte import DestinoBloqueado, RespostaGrande, TransporteOficial

pytestmark = pytest.mark.anyio


def _cliente(handler, maximo=1_000_000) -> httpx.AsyncClient:
    transporte = TransporteOficial(maximo, 4, 1000, dentro=httpx.MockTransport(handler))
    return httpx.AsyncClient(transport=transporte, follow_redirects=True)


@pytest.mark.parametrize(
    "url",
    [
        "http://dadosabertos.camara.leg.br/api/v2/x",
        "https://127.0.0.1/x",
        "https://dadosabertos.camara.leg.br.evil.example/x",
        "https://evil.example/legis.senado.leg.br",
        "https://legis.senado.leg.br:8443/x",
        "https://usuario@legis.senado.leg.br/x",
        "file:///etc/passwd",
    ],
)
async def test_destino_estranho_e_recusado(url):
    chamadas = []

    def handler(req):
        chamadas.append(req)
        return httpx.Response(200, json={})

    async with _cliente(handler) as c:
        with pytest.raises(DestinoBloqueado):
            await c.get(url)
    assert not chamadas


@pytest.mark.parametrize("hosts", [["dadosabertos.camara.leg.br", "legis.senado.leg.br", "adm.senado.gov.br"]])
async def test_hosts_oficiais_passam(hosts):
    async with _cliente(lambda req: httpx.Response(200, json={"ok": True})) as c:
        for h in hosts:
            assert (await c.get(f"https://{h}/x")).json() == {"ok": True}


async def test_redirecionamento_para_fora_e_recusado():
    def handler(req):
        return httpx.Response(302, headers={"location": "http://127.0.0.1:9/interno"})

    async with _cliente(handler) as c:
        with pytest.raises(DestinoBloqueado):
            await c.get("https://legis.senado.leg.br/x")


async def test_redirecionamento_para_http_do_mesmo_host_e_recusado():
    def handler(req):
        return httpx.Response(302, headers={"location": "http://legis.senado.leg.br/x"})

    async with _cliente(handler) as c:
        with pytest.raises(DestinoBloqueado):
            await c.get("https://legis.senado.leg.br/x")


async def test_link_next_para_host_estranho_vira_erro_da_biblioteca():
    def handler(req):
        return httpx.Response(
            200, json={"dados": [{"id": 1}], "links": [{"rel": "next", "href": "http://127.0.0.1:9/interno"}]}
        )

    cliente = clientes._CamaraLimitada()
    cliente.client = _cliente(handler)
    with pytest.raises(CamaraAPIError):
        await cliente._get_list("/deputados", max_pages=3)
    await cliente.close()


async def test_resposta_grande_e_cortada():
    async with _cliente(lambda req: httpx.Response(200, content=b"x" * 5000), maximo=1000) as c:
        with pytest.raises(RespostaGrande):
            await c.get("https://legis.senado.leg.br/x")


async def test_resposta_compactada_conta_depois_de_descompactar():
    corpo = gzip.compress(b"x" * 200_000)
    assert len(corpo) < 1000

    def handler(req):
        return httpx.Response(200, content=corpo, headers={"content-encoding": "gzip"})

    async with _cliente(handler, maximo=10_000) as c:
        with pytest.raises(RespostaGrande):
            await c.get("https://legis.senado.leg.br/x")
    async with _cliente(handler, maximo=1_000_000) as c:
        assert len((await c.get("https://legis.senado.leg.br/x")).content) == 200_000


async def test_codificacao_encadeada_e_recusada():
    def handler(req):
        return httpx.Response(200, content=b"x", headers={"content-encoding": "gzip, gzip"})

    async with _cliente(handler) as c:
        with pytest.raises(DestinoBloqueado):
            await c.get("https://legis.senado.leg.br/x")
