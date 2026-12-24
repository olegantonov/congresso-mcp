"""Modo HTTP: páginas, saúde, Host, corpo, identidade no protocolo e validação de entrada."""

import re

import pytest
from starlette.testclient import TestClient

from congresso_mcp import limites
from congresso_mcp.paginas import CABECALHOS, PAGINAS
from congresso_mcp.server import INSTRUCOES, criar_app, criar_servidor

HOST = "congresso-mcp.danielmarques.org"
INICIAR = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
}
H = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@pytest.fixture
def web():
    app = criar_app("127.0.0.1", [HOST], site=True)
    with TestClient(app, base_url=f"https://{HOST}") as c:
        yield c
    limites.configurar()


def test_saude_sem_chamar_as_apis(web):
    r = web.get("/saude")
    assert r.status_code == 200 and r.text == "ok"
    assert r.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("caminho", ["/", "/privacidade", "/termos", "/suporte", "/estilo.css"])
def test_paginas_com_tipo_cache_e_cabecalhos(web, caminho):
    r = web.get(caminho)
    assert r.status_code == 200
    assert r.headers["content-type"] == PAGINAS[caminho][1]
    assert "max-age" in r.headers["cache-control"]
    for nome, valor in CABECALHOS.items():
        assert r.headers[nome] == valor
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["referrer-policy"]


@pytest.mark.parametrize("caminho", [c for c, (_, tipo, _) in PAGINAS.items() if tipo.startswith("image/")])
def test_imagens_abrem_em_outros_sites(web, caminho):
    """O diretório do Claude mostra o ícone a partir de claude.ai: ``same-origin`` faria o navegador bloquear."""
    r = web.get(caminho)
    assert r.status_code == 200
    assert r.headers["cross-origin-resource-policy"] == "cross-origin"
    assert r.headers["access-control-allow-origin"] == "*"
    assert r.headers["x-content-type-options"] == "nosniff"


def test_lista_fechada_e_sem_travessia(web):
    for caminho in ["/nada", "/index.html", "/../pyproject.toml", "/%2e%2e/pyproject.toml", "/site/"]:
        assert web.get(caminho).status_code in (404, 405, 307)
    assert "pyproject" not in web.get("/%2e%2e/pyproject.toml").text


def test_desafio_da_openai(web, monkeypatch):
    monkeypatch.delenv("CONGRESSO_MCP_OPENAI_CHALLENGE", raising=False)
    assert web.get("/.well-known/openai-apps-challenge").status_code == 404
    monkeypatch.setenv("CONGRESSO_MCP_OPENAI_CHALLENGE", "valor-de-teste")
    r = web.get("/.well-known/openai-apps-challenge")
    assert r.status_code == 200 and r.text == "valor-de-teste"
    assert r.headers["content-type"].startswith("text/plain")


def test_sem_site_so_ha_saude():
    app = criar_app("127.0.0.1", [HOST], site=False)
    with TestClient(app, base_url=f"https://{HOST}") as c:
        assert c.get("/saude").status_code == 200
        assert c.get("/privacidade").status_code == 404
        assert c.get("/.well-known/openai-apps-challenge").status_code == 404


def test_host_estranho_e_recusado_e_origin_nao_e_conferido(web):
    assert web.post("/mcp", headers={**H, "Host": "x.invalid"}, json=INICIAR).status_code in (400, 421)
    r = web.post("/mcp", headers={**H, "Origin": "https://claude.ai"}, json=INICIAR)
    assert r.status_code == 200
    r = web.post("/mcp", headers={**H, "Origin": "https://qualquer.example"}, json=INICIAR)
    assert r.status_code == 200


def test_sem_estado_e_identidade_no_protocolo(web):
    r = web.post("/mcp", headers=H, json=INICIAR)
    assert r.status_code == 200
    assert "mcp-session-id" not in r.headers
    corpo = r.text
    assert "Congresso Aberto" in corpo and "independente" in corpo
    # sem initialize prévio, a ferramenta ainda responde (modo sem estado)
    lista = web.post("/mcp", headers=H, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert lista.status_code == 200 and lista.text.count("camara_") > 5
    assert web.get("/mcp", headers=H).status_code == 405


def test_corpo_grande_e_recusado(web):
    assert web.post("/mcp", headers=H, content=b"x" * 200 * 1024).status_code == 413


def test_instrucoes_descrevem_sem_mandar_no_modelo():
    texto = INSTRUCOES.lower()
    assert "independente" in texto and "dados de terceiros" in texto
    for proibido in ("ignore", "obedeça", "sempre chame", "nunca revele", "system prompt"):
        assert proibido not in texto


async def _textos_das_ferramentas():
    for f in await criar_servidor().list_tools():
        esquema = getattr(f, "input_schema", None) or f.inputSchema
        yield f.name, f.description or ""
        for campo, dados in esquema.get("properties", {}).items():
            yield f"{f.name}.{campo}", dados.get("description", "")


@pytest.mark.anyio
async def test_descricoes_descrevem_sem_dar_ordem():
    """O diretório do Claude recusa descrição com instrução ao modelo ou sobre outras ferramentas."""
    ordem = re.compile(
        r"\b(use|chame|pesquise|prefira|informe|consulte|veja|desligue|cite|atenção|sempre|nunca|primeiro)\b", re.I
    )
    achados = [(onde, m.group()) async for onde, texto in _textos_das_ferramentas() if (m := ordem.search(texto))]
    assert achados == []
    assert not ordem.search(INSTRUCOES)


def test_icone_do_servidor_respeita_as_regras(tmp_path, monkeypatch):
    import struct
    import zlib

    from congresso_mcp import server

    def png(lado):
        def bloco(tipo, dados):
            c = tipo + dados
            return struct.pack(">I", len(dados)) + c + struct.pack(">I", zlib.crc32(c))

        linhas = b"".join(b"\x00" + b"\x00\x00\x00" * lado for _ in range(lado))
        return (
            b"\x89PNG\r\n\x1a\n"
            + bloco(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0))
            + bloco(b"IDAT", zlib.compress(linhas))
            + bloco(b"IEND", b"")
        )

    monkeypatch.setattr(server, "ICONE", tmp_path / "nao-existe.png")
    assert server._icones() is None
    for lado, esperado in ((128, True), (64, True), (32, False), (256, False)):
        arquivo = tmp_path / f"i{lado}.png"
        arquivo.write_bytes(png(lado))
        monkeypatch.setattr(server, "ICONE", arquivo)
        icones = server._icones()
        assert bool(icones) is esperado
        if esperado:
            assert icones[0].src.startswith("data:image/png;base64,") and icones[0].sizes == [f"{lado}x{lado}"]
