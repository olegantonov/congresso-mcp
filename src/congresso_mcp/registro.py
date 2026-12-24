"""Registro das ferramentas e tradução dos erros das APIs para mensagens úteis."""

import functools
import re
from collections.abc import Awaitable, Callable
from typing import Annotated

import httpx
from camara_client import CamaraAPIError, CamaraNotFoundError, CamaraValidationError
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from senado_client import SenadoAPIError, SenadoNotFoundError, SenadoValidationError

from . import limites
from .transporte import RespostaGrande

Ferramenta = Callable[..., Awaitable[str]]

FERRAMENTAS: list[tuple[Ferramenta, str]] = []
"""Pares (função, título) na ordem de registro."""

Limite = Annotated[int, Field(ge=1, le=200, description="Máximo de itens na resposta.")]


def _status_http(exc: BaseException) -> int | None:
    """Código HTTP do erro. As bibliotecas oficiais só deixam o código no texto ("Erro HTTP 400: ...")."""
    atual: BaseException | None = exc
    while atual is not None:
        if isinstance(atual, httpx.HTTPStatusError):
            return atual.response.status_code
        atual = atual.__cause__ or atual.__context__
    achado = re.search(r"\bHTTP (\d{3})\b", str(exc))
    return int(achado.group(1)) if achado else None


def _causa(exc: BaseException) -> str:
    """Descreve o erro sem o texto original: ele costuma trazer a URL, e a URL traz a pesquisa."""
    status = _status_http(exc)
    return f"HTTP {status}" if status else type(exc).__name__


def _passou_do_limite(exc: BaseException) -> bool:
    atual: BaseException | None = exc
    while atual is not None:
        if isinstance(atual, RespostaGrande):
            return True
        atual = atual.__cause__ or atual.__context__
    return "limite do servidor" in str(exc)


Peso = int | Callable[[dict], int]


def _protegida(funcao: Ferramenta, peso: Peso) -> Ferramenta:
    @functools.wraps(funcao)
    async def envolvida(*args, **kwargs) -> str:
        fichas = peso(kwargs) if callable(peso) else peso
        try:
            async with limites.admitir(fichas), limites.prazo():
                return await funcao(*args, **kwargs)
        except ToolError:
            raise
        except TimeoutError:
            raise ToolError(
                f"A consulta passou de {limites.config().prazo_segundos:g} s e foi interrompida; a API oficial pode "
                "estar lenta. Tente de novo em instantes e, se a ferramenta aceitar período, 'limite' ou seções, "
                "use um recorte menor."
            ) from None
        except (CamaraNotFoundError, SenadoNotFoundError):
            raise ToolError("Registro não encontrado na API oficial. Confira o identificador informado.") from None
        except (CamaraValidationError, SenadoValidationError):
            raise ToolError("Parâmetros recusados pela API oficial. Confira os valores informados.") from None
        except (CamaraAPIError, SenadoAPIError, httpx.HTTPError) as exc:
            if _passou_do_limite(exc):
                raise ToolError(
                    "A resposta da API oficial passou do limite de tamanho do servidor. "
                    "Informe ano, período ou outro filtro para a consulta ficar menor."
                ) from None
            raise ToolError(
                f"A API oficial não respondeu como esperado ({_causa(exc)}). "
                "Tente de novo em instantes ou reduza o período consultado."
            ) from None
        except Exception as exc:
            raise ToolError(f"Erro interno do servidor ({type(exc).__name__}). Tente de novo em instantes.") from None

    return envolvida


def ferramenta(titulo: str, peso: Peso = 1) -> Callable[[Ferramenta], Ferramenta]:
    """Marca uma função assíncrona como ferramenta MCP somente leitura.

    ``peso`` é o custo em fichas do limite de uso: um número ou uma função dos argumentos.
    Peso 5 ou mais também entra na fila das ferramentas pesadas.
    """

    def decorar(funcao: Ferramenta) -> Ferramenta:
        FERRAMENTAS.append((_protegida(funcao, peso), titulo))
        return funcao

    return decorar
