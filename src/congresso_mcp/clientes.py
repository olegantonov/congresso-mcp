"""Clientes HTTP das duas Casas, criados sob demanda e fechados ao encerrar o servidor."""

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from camara_client import BASE_URL as CAMARA_URL
from camara_client import CamaraClient
from senado_client import ADM_BASE_URL, SenadoAdmClient, SenadoClient
from senado_client import BASE_URL as SENADO_URL

from .limites import config
from .transporte import TransporteOficial

TENTATIVAS = 2
"""Tentativas por pedido (as bibliotecas oficiais usam 3 por padrão)."""

CAMARA_ESPERA = 20.0
SENADO_ADM_ESPERA = 20.0
"""Com duas tentativas e 1 s de pausa, 2 x 20 + 1 = 41 s, dentro do prazo de 45 s por chamada.
Uma consulta real de votações de 90 dias sem filtro de Plenário levou 2,3 s em 2026-12-24."""
PAGINAS_SUBRECURSO = 5
"""Páginas lidas em um sub-recurso da Câmara."""


class _CamaraLimitada(CamaraClient):
    async def _get(self, path, params=None, retries=TENTATIVAS):
        return await super()._get(path, params, retries)

    async def _get_raw(self, path, params=None, retries=TENTATIVAS):
        return await super()._get_raw(path, params, retries)


class _SenadoLimitado(SenadoClient):
    async def _get(self, path, params=None, retries=TENTATIVAS):
        return await super()._get(path, params, retries)


class _SenadoAdmLimitado(SenadoAdmClient):
    async def _get(self, path, params=None, retries=TENTATIVAS):
        return await super()._get(path, params, retries)


def _http(base: str, espera: float) -> httpx.AsyncClient:
    """Cliente HTTP que só fala com as três APIs oficiais, em HTTPS, com teto de bytes e ritmo."""
    c = config()
    transporte = TransporteOficial(c.resposta_api, c.conexoes_api, c.pedidos_por_segundo)
    return httpx.AsyncClient(
        base_url=base,
        timeout=httpx.Timeout(espera),
        follow_redirects=True,
        max_redirects=3,
        transport=transporte,
    )


class _Clientes:
    def __init__(self) -> None:
        self.camara: CamaraClient | None = None
        self.senado: SenadoClient | None = None
        self.senado_adm: SenadoAdmClient | None = None
        self.cache: dict[Any, tuple[float, Any]] = {}
        self.travas: dict[Any, asyncio.Lock] = {}


_estado = _Clientes()

CACHE_SEGUNDOS = 3600

SENADO_ESPERA = 20.0
"""Segundos sem resposta até tentar de novo. O Senado às vezes trava uma consulta que, repetida, leva 0,1 s."""


def camara() -> CamaraClient:
    if _estado.camara is None:
        _estado.camara = _CamaraLimitada(timeout=CAMARA_ESPERA)
        _estado.camara.client = _http(CAMARA_URL, CAMARA_ESPERA)
    return _estado.camara


def senado() -> SenadoClient:
    if _estado.senado is None:
        _estado.senado = _SenadoLimitado(timeout=SENADO_ESPERA)
        _estado.senado.client = _http(SENADO_URL, SENADO_ESPERA)
    return _estado.senado


def senado_adm() -> SenadoAdmClient:
    if _estado.senado_adm is None:
        _estado.senado_adm = _SenadoAdmLimitado(timeout=SENADO_ADM_ESPERA)
        _estado.senado_adm.client = _http(ADM_BASE_URL, SENADO_ADM_ESPERA)
    return _estado.senado_adm


async def fechar() -> None:
    """Fecha as conexões abertas. Chamado no fim do ciclo de vida do servidor."""
    for nome in ("camara", "senado", "senado_adm"):
        cliente = getattr(_estado, nome)
        if cliente is not None:
            await cliente.close()
            setattr(_estado, nome, None)
    _estado.cache.clear()
    _estado.travas.clear()


def em_cache(chave: Any) -> Any:
    registro = _estado.cache.get(chave)
    if registro is None:
        return None
    criado, valor = registro
    if time.monotonic() - criado > CACHE_SEGUNDOS:
        del _estado.cache[chave]
        return None
    return valor


def guardar(chave: Any, valor: Any) -> Any:
    _estado.cache[chave] = (time.monotonic(), valor)
    return valor


async def camara_lista(caminho: str, params: dict | None = None, *, limite: int = 100) -> list[dict]:
    """Coleção paginada da Câmara, sem baixar páginas além do necessário."""
    tamanho = max(1, min(limite, 100))
    paginas = max(1, math.ceil(limite / 100))
    itens = await camara()._get_list(caminho, params, max_pages=paginas, page_size=tamanho)
    return itens[:limite]


async def camara_subrecurso(caminho: str, params: dict | None = None) -> list[dict]:
    """Sub-recurso da Câmara que não aceita o parâmetro ``itens``.

    Rotas como ``/votacoes/{id}/votos`` e ``/proposicoes/{id}/tramitacoes``
    respondem HTTP 400 quando recebem ``itens``. Os métodos públicos do
    camara-deputados 1.1.1 sempre enviam esse parâmetro, por isso chamamos
    ``_get_list`` com ``page_size=None``.
    """
    return await camara()._get_list(caminho, params, max_pages=PAGINAS_SUBRECURSO, page_size=None)


CAMPOS_CEAP = ("nomeSenador", "valorReembolsado", "tipoDespesa", "mes", "fornecedor", "data", "cpfCnpj")
"""Campos da CEAP do Senado que as ferramentas usam. O resto não fica na memória."""


async def ceap_em_cache(ano: int, carregar: Callable[[], Awaitable[list[dict]]]) -> list[dict]:
    """CEAP do Senado de um ano: uma carga por vez, só os campos usados, no máximo ``anos_ceap`` anos."""
    chave = ("ceap", ano)
    if (salvo := em_cache(chave)) is not None:
        return salvo
    async with _estado.travas.setdefault(chave, asyncio.Lock()):
        if (salvo := em_cache(chave)) is not None:
            return salvo
        dados = [{c: d[c] for c in CAMPOS_CEAP if c in d} for d in await carregar()]
        guardar(chave, dados)
    anos = sorted((k for k in _estado.cache if k[0] == "ceap"), key=lambda k: _estado.cache[k][0])
    for antiga in anos[: max(0, len(anos) - config().anos_ceap)]:
        del _estado.cache[antiga]
    return dados
