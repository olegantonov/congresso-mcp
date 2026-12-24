"""Execução em paralelo em que a falha de uma consulta cancela as irmãs."""

import asyncio
from collections.abc import Awaitable
from typing import Any


async def juntar(*itens: Awaitable[Any]) -> list[Any]:
    """Como ``asyncio.gather``, mas na primeira falha cancela as outras e espera o cancelamento.

    Sem isso, os pedidos restantes seguem ocupando a fila de ritmo das APIs depois que a ferramenta já respondeu.
    Também cancela tudo se quem chamou for cancelado (prazo da chamada).
    """
    tarefas = [asyncio.ensure_future(i) for i in itens]
    if not tarefas:  # asyncio.wait recusa conjunto vazio; gather aceita
        return []
    try:
        await asyncio.wait(tarefas, return_when=asyncio.FIRST_EXCEPTION)
    finally:
        pendentes = [t for t in tarefas if not t.done()]
        for t in pendentes:
            t.cancel()
        if pendentes:
            await asyncio.gather(*pendentes, return_exceptions=True)
    for t in tarefas:
        if not t.cancelled() and t.exception() is not None:
            raise t.exception()
    return [t.result() for t in tarefas]
