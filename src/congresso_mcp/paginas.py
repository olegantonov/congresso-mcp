"""Páginas públicas do modo HTTP (opção ``--site``) e rota de saúde.

Só atende uma lista fechada de caminhos, lidos de ``congresso_mcp/site/``. Nada é montado a partir
do caminho pedido, então não há como sair da pasta.
"""

import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response

PASTA = Path(__file__).parent / "site"

CURTO = "public, max-age=300"
LONGO = "public, max-age=86400"

# caminho -> (arquivo, tipo de conteúdo, cache)
PAGINAS: dict[str, tuple[str, str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8", CURTO),
    "/privacidade": ("privacidade.html", "text/html; charset=utf-8", CURTO),
    "/termos": ("termos.html", "text/html; charset=utf-8", CURTO),
    "/suporte": ("suporte.html", "text/html; charset=utf-8", CURTO),
    "/estilo.css": ("estilo.css", "text/css; charset=utf-8", LONGO),
    "/icone.svg": ("icone.svg", "image/svg+xml", LONGO),
    "/icone-128.png": ("icone-128.png", "image/png", LONGO),
    "/icone-512.png": ("icone-512.png", "image/png", LONGO),
    "/favicon.ico": ("favicon.ico", "image/x-icon", LONGO),
    "/compartilhar.png": ("compartilhar.png", "image/png", LONGO),
}

CABECALHOS = {
    "Content-Security-Policy": (
        "default-src 'none'; img-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

CABECALHOS_IMAGEM = {
    **CABECALHOS,
    "Cross-Origin-Resource-Policy": "cross-origin",
    "Access-Control-Allow-Origin": "*",
}
"""Ícones e arte aparecem em outros sites, como o diretório do Claude. Com ``same-origin`` o navegador os bloqueia."""

VARIAVEL_DESAFIO = "CONGRESSO_MCP_OPENAI_CHALLENGE"


def _pagina(arquivo: str, tipo: str, cache: str):
    cabecalhos = CABECALHOS_IMAGEM if tipo.startswith("image/") else CABECALHOS

    async def servir(_: Request) -> Response:
        caminho = PASTA / arquivo
        if not caminho.is_file():
            return PlainTextResponse("Não encontrado", status_code=404, headers=CABECALHOS)
        return Response(caminho.read_bytes(), media_type=tipo, headers={**cabecalhos, "Cache-Control": cache})

    return servir


async def _desafio(_: Request) -> Response:
    valor = os.environ.get(VARIAVEL_DESAFIO, "").strip()
    if not valor:
        return PlainTextResponse("Não encontrado", status_code=404, headers=CABECALHOS)
    return PlainTextResponse(valor, headers={**CABECALHOS, "Cache-Control": "no-store"})


async def _saude(_: Request) -> Response:
    return PlainTextResponse("ok", headers={**CABECALHOS, "Cache-Control": "no-store"})


def registrar_saude(servidor: MCPServer) -> None:
    """``/saude`` responde sem consultar as APIs oficiais."""
    servidor.custom_route("/saude", methods=["GET", "HEAD"], name="saude")(_saude)


def registrar_site(servidor: MCPServer) -> None:
    for caminho, (arquivo, tipo, cache) in PAGINAS.items():
        servidor.custom_route(caminho, methods=["GET", "HEAD"], name=f"site{caminho}")(_pagina(arquivo, tipo, cache))
    servidor.custom_route("/.well-known/openai-apps-challenge", methods=["GET", "HEAD"], name="desafio-openai")(
        _desafio
    )
