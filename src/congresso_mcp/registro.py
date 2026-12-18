"""Registro das ferramentas e tradução dos erros das APIs para mensagens úteis."""

import functools
from collections.abc import Awaitable, Callable
from typing import Annotated

import httpx
from camara_client import CamaraAPIError, CamaraNotFoundError, CamaraValidationError
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from senado_client import SenadoAPIError, SenadoNotFoundError, SenadoValidationError

Ferramenta = Callable[..., Awaitable[str]]

FERRAMENTAS: list[tuple[Ferramenta, str]] = []
"""Pares (função, título) na ordem de registro."""

Limite = Annotated[int, Field(ge=1, le=200, description="Máximo de itens na resposta.")]


def _protegida(funcao: Ferramenta) -> Ferramenta:
    @functools.wraps(funcao)
    async def envolvida(*args, **kwargs) -> str:
        try:
            return await funcao(*args, **kwargs)
        except ToolError:
            raise
        except (CamaraNotFoundError, SenadoNotFoundError) as exc:
            raise ToolError(
                f"Registro não encontrado na API oficial. Confira o identificador informado. ({exc})"
            ) from exc
        except (CamaraValidationError, SenadoValidationError) as exc:
            raise ToolError(f"Parâmetros recusados: {exc}") from exc
        except (CamaraAPIError, SenadoAPIError, httpx.HTTPError) as exc:
            raise ToolError(
                f"A API oficial não respondeu como esperado ({exc}). "
                "Tente de novo em instantes ou reduza o período consultado."
            ) from exc

    return envolvida


def ferramenta(titulo: str) -> Callable[[Ferramenta], Ferramenta]:
    """Marca uma função assíncrona como ferramenta MCP somente leitura."""

    def decorar(funcao: Ferramenta) -> Ferramenta:
        FERRAMENTAS.append((_protegida(funcao), titulo))
        return funcao

    return decorar
