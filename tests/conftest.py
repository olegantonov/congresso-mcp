"""Fixtures comuns. Os clientes HTTP são trocados por dublês com dados fictícios."""

import pytest
from mcp import Client

from congresso_mcp import clientes
from congresso_mcp.server import criar_servidor


class CamaraFalsa:
    """Dublê do CamaraClient. Cada teste preenche ``respostas`` por caminho."""

    def __init__(self) -> None:
        self.respostas: dict[str, list[dict]] = {}
        self.chamadas: list[tuple[str, dict | None]] = []
        self.erro: Exception | None = None

    async def _get_list(self, caminho, params=None, max_pages=None, page_size=None):
        self.chamadas.append((caminho, params))
        if self.erro:
            raise self.erro
        return list(self.respostas.get(caminho, []))

    async def get_deputado_detalhe(self, id_deputado):
        if self.erro:
            raise self.erro
        return {}

    async def close(self) -> None:
        pass


class SenadoAdmFalso:
    def __init__(self) -> None:
        self.ceap: list[dict] = []

    async def get_ceap(self, ano):
        return list(self.ceap)

    async def close(self) -> None:
        pass


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def camara_falsa():
    falsa = CamaraFalsa()
    clientes._estado.camara = falsa
    clientes._estado.cache.clear()
    yield falsa
    clientes._estado.camara = None
    clientes._estado.cache.clear()


@pytest.fixture
def senado_adm_falso():
    falso = SenadoAdmFalso()
    clientes._estado.senado_adm = falso
    clientes._estado.cache.clear()
    yield falso
    clientes._estado.senado_adm = None
    clientes._estado.cache.clear()


@pytest.fixture
async def cliente():
    async with Client(criar_servidor()) as c:
        yield c
