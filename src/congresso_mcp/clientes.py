"""Clientes HTTP das duas Casas, criados sob demanda e fechados ao encerrar o servidor."""

import math
import time
from typing import Any

from camara_client import CamaraClient
from senado_client import SenadoAdmClient, SenadoClient


class _Clientes:
    def __init__(self) -> None:
        self.camara: CamaraClient | None = None
        self.senado: SenadoClient | None = None
        self.senado_adm: SenadoAdmClient | None = None
        self.cache: dict[Any, tuple[float, Any]] = {}


_estado = _Clientes()

CACHE_SEGUNDOS = 3600

SENADO_ESPERA = 20.0
"""Segundos sem resposta até tentar de novo. O Senado às vezes trava uma consulta que, repetida, leva 0,1 s."""


def camara() -> CamaraClient:
    if _estado.camara is None:
        _estado.camara = CamaraClient()
    return _estado.camara


def senado() -> SenadoClient:
    if _estado.senado is None:
        _estado.senado = SenadoClient(timeout=SENADO_ESPERA)
    return _estado.senado


def senado_adm() -> SenadoAdmClient:
    if _estado.senado_adm is None:
        _estado.senado_adm = SenadoAdmClient()
    return _estado.senado_adm


async def fechar() -> None:
    """Fecha as conexões abertas. Chamado no fim do ciclo de vida do servidor."""
    for nome in ("camara", "senado", "senado_adm"):
        cliente = getattr(_estado, nome)
        if cliente is not None:
            await cliente.close()
            setattr(_estado, nome, None)
    _estado.cache.clear()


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
    return await camara()._get_list(caminho, params, page_size=None)
