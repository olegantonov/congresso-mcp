"""Limites de uso: balde de chamadas, concorrência, fila e prazo."""

import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from congresso_mcp import limites
from congresso_mcp.registro import _protegida

pytestmark = pytest.mark.anyio


@pytest.fixture(autouse=True)
def _restaurar():
    yield
    limites.configurar()


def _ferramenta(demora: float = 0, peso=1):
    async def f(**_):
        await asyncio.sleep(demora)
        return "ok"

    return _protegida(f, peso)


async def test_balde_de_chamadas_no_modo_http():
    limites.configurar(limites.Config(chamadas_por_minuto=60, rajada=3), http=True)
    f = _ferramenta()
    for _ in range(3):
        assert await f() == "ok"
    with pytest.raises(ToolError, match="Limite de uso"):
        await f()


async def test_peso_gasta_mais_fichas():
    limites.configurar(limites.Config(chamadas_por_minuto=60, rajada=6), http=True)
    pesada = _ferramenta(peso=5)
    assert await pesada() == "ok"
    with pytest.raises(ToolError, match="Limite de uso"):
        await pesada()


async def test_peso_vem_dos_argumentos():
    limites.configurar(limites.Config(chamadas_por_minuto=60, rajada=3), http=True)
    f = _ferramenta(peso=lambda a: 3 if a.get("muito") else 1)
    assert await f(muito=True) == "ok"
    with pytest.raises(ToolError):
        await f()


async def test_stdio_nao_limita_chamadas_por_minuto():
    limites.configurar(limites.Config(chamadas_por_minuto=1, rajada=1), http=False)
    f = _ferramenta()
    for _ in range(20):
        assert await f() == "ok"


async def test_fila_cheia_vira_erro_de_ferramenta():
    limites.configurar(limites.Config(rajada=100, simultaneas=1, fila_segundos=0.05), http=True)
    f = _ferramenta(demora=0.3)
    resultados = await asyncio.gather(f(), f(), return_exceptions=True)
    assert "ok" in resultados
    erro = next(r for r in resultados if isinstance(r, ToolError))
    assert "ocupado" in str(erro)


async def test_ferramentas_pesadas_tem_fila_propria():
    limites.configurar(limites.Config(rajada=100, simultaneas=8, pesadas=1, fila_segundos=0.05), http=True)
    pesada, leve = _ferramenta(demora=0.3, peso=5), _ferramenta(demora=0.01)
    resultados = await asyncio.gather(pesada(), pesada(), leve(), return_exceptions=True)
    assert resultados[0] == "ok" and resultados[2] == "ok"
    assert isinstance(resultados[1], ToolError)


@pytest.mark.parametrize("http", [True, False])
async def test_prazo_vale_nos_dois_modos(http):
    limites.configurar(limites.Config(prazo_segundos=0.05), http=http)
    with pytest.raises(ToolError, match="interrompida"):
        await _ferramenta(demora=1)()


async def test_erro_de_limite_nao_e_http(camara_falsa):
    """O limite sai como erro de ferramenta: a chamada devolve resultado com is_error, não exceção de transporte."""
    from mcp import Client

    from congresso_mcp.server import criar_servidor

    limites.configurar(limites.Config(chamadas_por_minuto=60, rajada=1), http=True)
    async with Client(criar_servidor()) as c:
        await c.call_tool("camara_buscar_deputados", {"nome": "x"})
        r = await c.call_tool("camara_buscar_deputados", {"nome": "x"})
    assert r.is_error
    assert "Limite de uso" in r.content[0].text


def test_variaveis_de_ambiente(monkeypatch):
    monkeypatch.setenv("CONGRESSO_MCP_CHAMADAS_POR_MINUTO", "30")
    monkeypatch.setenv("CONGRESSO_MCP_SIMULTANEAS", "3")
    c = limites.Config.do_ambiente()
    assert c.chamadas_por_minuto == 30
    assert c.simultaneas == 3 and isinstance(c.simultaneas, int)
    assert c.rajada == 40 and c.corpo_http == 128 * 1024 and c.resposta_api == 25 * 1024 * 1024


@pytest.mark.parametrize(
    ("variavel", "valor"),
    [
        ("PRAZO_SEGUNDOS", "lixo"),
        ("PRAZO_SEGUNDOS", "inf"),
        ("CHAMADAS_POR_MINUTO", "nan"),
        ("SIMULTANEAS", "0"),
        ("SIMULTANEAS", "2.5"),
        ("RAJADA", "4"),
        ("PEDIDOS_POR_SEGUNDO", "-1"),
    ],
)
def test_variavel_invalida_e_recusada_com_mensagem(monkeypatch, variavel, valor):
    monkeypatch.setenv(f"CONGRESSO_MCP_{variavel}", valor)
    with pytest.raises(limites.ConfigInvalida, match=variavel):
        limites.Config.do_ambiente()
