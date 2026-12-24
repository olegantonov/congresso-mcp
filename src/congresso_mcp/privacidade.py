"""Privacidade: nenhuma pesquisa, argumento, URL com parâmetro, IP ou sessão vai para log.

Várias bibliotecas gravam a URL completa (com a pesquisa do usuário) ao registrar uma
requisição ou um erro. Em vez de filtrar o texto, o servidor deixa esses registros desligados.
"""

import logging

CALADOS = (
    "mcp",  # o pai: cobre qualquer logger do SDK, inclusive os que não listamos abaixo
    # Gravam a URL completa, com a pesquisa, em INFO ou ERROR.
    "httpx",
    "httpcore",
    "camara_client",
    "senado_client",
    # Gravam o texto do erro da ferramenta, tracebacks, ids de sessão e cabeçalhos recebidos.
    "mcp.server.mcpserver.server",
    "mcp.server.streamable_http_manager",
    "mcp.server.streamable_http",
    "mcp.server.transport_security",
    # Gravam IP do cliente, método e caminho.
    "uvicorn.access",
)


def silenciar_logs() -> None:
    """Deixa os registros que podem conter dado do usuário acima de qualquer nível usado."""
    for nome in CALADOS:
        logging.getLogger(nome).setLevel(logging.CRITICAL + 1)
