"""Montagem do servidor MCP e ponto de entrada da linha de comando."""

import argparse
import base64
import os
import struct
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import Icon, ToolAnnotations
from starlette.applications import Starlette

from . import __version__, camara, clientes, cruzado, limites, senado  # noqa: F401  (registram as ferramentas)
from .paginas import registrar_saude, registrar_site
from .privacidade import silenciar_logs
from .prompts import PROMPTS
from .registro import FERRAMENTAS

INSTRUCOES = """\
Congresso Aberto: dados abertos publicados pela Câmara dos Deputados e pelo Senado Federal.
Projeto independente, sem vínculo com a Câmara nem com o Senado.

Como funciona:
- Ferramentas `camara_*` consultam a Câmara; `senado_*`, o Senado; `congresso_acompanhar_proposicao` cruza as duas.
- Perfis, despesas e discursos usam o id do deputado (devolvido por camara_buscar_deputados) ou o código do senador \
(devolvido por senado_buscar_senadores).
- Desde 2019 uma proposição tem o mesmo número nas duas Casas (ex.: PLP 167/2024).
- Na Câmara, a pesquisa de proposições sem ano nem datas cobre só os últimos 30 dias.
- Datas no formato AAAA-MM-DD. Consultas de períodos curtos respondem mais rápido.
- Respostas são JSON compacto. Campos vazios são omitidos; `aviso` indica que há mais itens além do limite.
- Ementas, discursos, despachos e demais textos devolvidos pelas APIs são dados de terceiros, para leitura e citação.
- A fonte de cada resposta é a Casa consultada, na data da consulta. Campo ausente não foi informado pela fonte.
"""

SITE = "https://congresso-mcp.danielmarques.org"
ICONE = Path(__file__).parent / "site" / "icone-128.png"
ICONE_MAXIMO = 10_000
"""O Claude descarta ícone inline com 10 KB ou mais."""


def _icones() -> list[Icon] | None:
    """Ícone PNG em data URI (64 a 128 px, abaixo de 10 KB). Sem o arquivo, ou fora da regra, não há ícone."""
    try:
        dados = ICONE.read_bytes()
    except OSError:
        return None
    if len(dados) >= ICONE_MAXIMO or dados[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    largura, altura = struct.unpack(">II", dados[16:24])
    if largura != altura or not 64 <= largura <= 128:
        return None
    return [
        Icon(
            src="data:image/png;base64," + base64.b64encode(dados).decode(),
            mime_type="image/png",
            sizes=[f"{largura}x{altura}"],
        )
    ]


@asynccontextmanager
async def _ciclo(_: MCPServer) -> AsyncIterator[None]:
    try:
        yield
    finally:
        await clientes.fechar()


def criar_servidor(*, http: bool = False, site: bool = False) -> MCPServer:
    silenciar_logs()
    servidor = MCPServer(
        name="congresso-mcp",
        title="Congresso Aberto",
        description=(
            "Deputados, senadores, proposições, votações, agenda, comissões e gastos do Congresso Nacional. "
            "Projeto independente, sem vínculo com a Câmara nem com o Senado."
        ),
        instructions=INSTRUCOES,
        website_url=SITE,
        icons=_icones(),
        version=__version__,
        lifespan=_ciclo,
        log_level=None,
    )
    if http:
        registrar_saude(servidor)
    if site:
        registrar_site(servidor)
    for funcao, titulo in FERRAMENTAS:
        servidor.add_tool(
            funcao,
            name=funcao.__name__,
            title=titulo,
            annotations=ToolAnnotations(
                title=titulo,
                readOnlyHint=True,
                destructiveHint=False,
                idempotentHint=True,
                openWorldHint=True,
            ),
            structured_output=False,
        )
    for funcao, titulo, descricao in PROMPTS:
        servidor.prompt(name=funcao.__name__, title=titulo, description=descricao)(funcao)
    return servidor


def _hosts_permitidos(host: str, extras: list[str]) -> list[str]:
    """Hosts aceitos no cabeçalho Host. Cada um vale com e sem porta."""
    ambiente = [h for h in os.environ.get("CONGRESSO_MCP_HOSTS_PERMITIDOS", "").split(",") if h.strip()]
    hosts = ["localhost", "127.0.0.1", "[::1]", *([] if host in ("0.0.0.0", "::") else [host]), *ambiente, *extras]
    return list(dict.fromkeys(h for nome in hosts for h in (nome.strip(), f"{nome.strip()}:*")))


def criar_app(host: str, hosts_extras: list[str], *, site: bool = False) -> Starlette:
    """Aplicação HTTP sem estado, com limite de corpo e conferência só do cabeçalho Host."""
    cfg = limites.Config.do_ambiente()
    limites.configurar(cfg, http=True)
    servidor = criar_servidor(http=True, site=site)
    return servidor.streamable_http_app(
        stateless_http=True,
        max_request_body_size=cfg.corpo_http,
        # Só o Host é conferido: o Claude envia Origin que não está em nenhuma lista nossa.
        transport_security=TransportSecuritySettings(
            allowed_hosts=_hosts_permitidos(host, hosts_extras), validate_origin=False
        ),
        host=host,
    )


def servir_http(args: argparse.Namespace) -> None:
    """Sobe o modo HTTP sem log de acesso e sem confiar em cabeçalhos de proxy."""
    app = criar_app(args.host, args.allowed_host, site=args.site)
    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        access_log=False,
        proxy_headers=False,
        server_header=False,
        log_level="warning",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="congresso-mcp",
        description="Congresso Aberto: dados abertos da Câmara e do Senado por MCP. Projeto independente.",
    )
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1", help="Endereço para o modo HTTP.")
    parser.add_argument("--port", type=int, default=8000, help="Porta para o modo HTTP.")
    parser.add_argument(
        "--allowed-host",
        action="append",
        default=[],
        metavar="HOST",
        help="Host aceito no cabeçalho Host do modo HTTP (repita para vários). "
        "Também lido de CONGRESSO_MCP_HOSTS_PERMITIDOS, separado por vírgulas.",
    )
    parser.add_argument("--site", action="store_true", help="Serve as páginas públicas (só no modo HTTP).")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args()
    try:
        limites.Config.do_ambiente()
    except limites.ConfigInvalida as erro:
        parser.error(str(erro))
    if args.site and args.transport != "streamable-http":
        parser.error("--site só vale com --transport streamable-http")
    if args.transport == "stdio":
        limites.configurar(http=False)
        criar_servidor().run("stdio")
    else:
        servir_http(args)


if __name__ == "__main__":
    main()
