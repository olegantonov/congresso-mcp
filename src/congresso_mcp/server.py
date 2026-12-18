"""Montagem do servidor MCP e ponto de entrada da linha de comando."""

import argparse
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from . import __version__, camara, clientes, cruzado, senado  # noqa: F401  (registram as ferramentas)
from .prompts import PROMPTS
from .registro import FERRAMENTAS

INSTRUCOES = """\
Dados abertos oficiais da Câmara dos Deputados e do Senado Federal, consultados em tempo real.

Como usar:
- Ferramentas `camara_*` consultam a Câmara; `senado_*`, o Senado; `congresso_acompanhar_proposicao` cruza as duas.
- Para falar de um parlamentar, primeiro descubra o id (camara_buscar_deputados) ou o código \
(senado_buscar_senadores).
- Desde 2019 uma proposição tem o mesmo número nas duas Casas (ex.: PL 2338/2023).
- Na Câmara, a pesquisa de proposições sem ano nem datas cobre só os últimos 30 dias.
- Datas no formato AAAA-MM-DD. Períodos longos deixam as consultas lentas: prefira recortes curtos.
- Respostas são JSON compacto. Campos vazios são omitidos; `aviso` indica que há mais itens além do limite.
- Cite a fonte (Câmara ou Senado) e a data dos dados. Não complete lacunas com suposições.
"""


@asynccontextmanager
async def _ciclo(_: MCPServer) -> AsyncIterator[None]:
    try:
        yield
    finally:
        await clientes.fechar()


def criar_servidor() -> MCPServer:
    servidor = MCPServer(
        name="congresso-mcp",
        title="Congresso Nacional (Câmara e Senado)",
        description="Deputados, senadores, proposições, votações, agenda, comissões e gastos do Congresso Nacional.",
        instructions=INSTRUCOES,
        website_url="https://github.com/olegantonov/congresso-mcp",
        version=__version__,
        lifespan=_ciclo,
    )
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


def main() -> None:
    parser = argparse.ArgumentParser(prog="congresso-mcp", description="Servidor MCP do Congresso Nacional.")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1", help="Endereço para o modo HTTP.")
    parser.add_argument("--port", type=int, default=8000, help="Porta para o modo HTTP.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args()
    servidor = criar_servidor()
    if args.transport == "stdio":
        servidor.run("stdio")
    else:
        servidor.run("streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
