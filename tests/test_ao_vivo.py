"""Chamadas reais às APIs oficiais. Rode com: CONGRESSO_MCP_LIVE=1 uv run pytest -m live"""

import json
import os

import pytest

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.live,
    pytest.mark.skipif(os.environ.get("CONGRESSO_MCP_LIVE") != "1", reason="defina CONGRESSO_MCP_LIVE=1"),
]


async def test_camara_busca_deputados(cliente):
    resultado = await cliente.call_tool("camara_buscar_deputados", {"uf": "DF", "limite": 3})
    assert not resultado.is_error
    assert json.loads(resultado.content[0].text)["itens"]


async def test_senado_busca_senadores(cliente):
    resultado = await cliente.call_tool("senado_buscar_senadores", {"uf": "DF"})
    assert not resultado.is_error


async def test_senado_pesquisa_por_termo_e_periodo_longo(cliente):
    filtros = {"termo": "comenda", "apresentada_desde": "2023-01-01", "apresentada_ate": "2024-12-31"}
    resultado = await cliente.call_tool("senado_pesquisar_materias", filtros)
    assert not resultado.is_error, resultado.content[0].text
    assert json.loads(resultado.content[0].text)["total"] > 0


async def test_acompanhar_proposicao(cliente):
    resultado = await cliente.call_tool("congresso_acompanhar_proposicao", {"sigla": "PL", "numero": 2338, "ano": 2023})
    assert not resultado.is_error
    dados = json.loads(resultado.content[0].text)
    assert dados["camara"] and dados["senado"]
