"""Fixtures comuns. Os clientes HTTP são trocados por dublês com dados fictícios."""

from datetime import date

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


class SenadoFalso:
    """Dublê do SenadoClient. Recusa o que a API real recusa na pesquisa de processos."""

    def __init__(self) -> None:
        self.processos: list[dict] = []
        self.pesquisas: list[dict] = []

    async def pesquisar_processos(self, **filtros):
        self.pesquisas.append(filtros)
        inicio, fim = (
            date.fromisoformat(filtros[c]) if filtros[c] else None
            for c in ("data_inicio_apresentacao", "data_fim_apresentacao")
        )
        assert all(not filtros[c] or "-" in filtros[c] for c in ("data_inicio_apresentacao", "data_fim_apresentacao"))
        if not (filtros["sigla"] or filtros["numero"] or filtros["ano"] or filtros["tramitando"]):
            assert filtros["tramitando"] is None or inicio or fim
            assert not (inicio and fim) or (fim - inicio).days <= 365
        return [
            p
            for p in self.processos
            if (not inicio or p["dataApresentacao"] >= inicio.isoformat())
            and (not fim or p["dataApresentacao"] <= fim.isoformat())
        ]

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
def senado_falso():
    falso = SenadoFalso()
    clientes._estado.senado = falso
    clientes._estado.cache.clear()
    yield falso
    clientes._estado.senado = None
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
