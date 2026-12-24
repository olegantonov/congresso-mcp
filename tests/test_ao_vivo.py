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


async def test_todas_as_ferramentas_com_o_minimo_de_argumentos(cliente):
    """Uso padrão de cada ferramenta: só os argumentos obrigatórios (ou o menor filtro aceito)."""
    chamadas: set[str] = set()

    async def chamar(nome, **argumentos):
        chamadas.add(nome)
        resultado = await cliente.call_tool(nome, argumentos)
        assert not resultado.is_error, f"{nome}: {resultado.content[0].text}"
        return json.loads(resultado.content[0].text)

    deputado = (await chamar("camara_buscar_deputados"))["itens"][0]["id"]
    for nome in ("camara_deputado", "camara_despesas_deputado", "camara_discursos_deputado"):
        await chamar(nome, id_deputado=deputado)
    await chamar("camara_pesquisar_proposicoes")
    await chamar("camara_proposicao", id_proposicao=2463712)
    await chamar("camara_votacoes")
    await chamar("camara_votacao", id_votacao="2463712-40")
    await chamar("camara_agenda")
    evento = (await chamar("camara_agenda", data_inicio="2026-12-09", data_fim="2026-12-09"))["itens"][0]["id"]
    await chamar("camara_evento", id_evento=evento)
    await chamar("camara_orgaos")
    await chamar("camara_orgao", id_orgao=2003)
    await chamar("camara_referencias", tabela="temas")

    senadores = [str(s["codigo"]) for s in (await chamar("senado_buscar_senadores"))["itens"]]
    await chamar("senado_senador", codigo=senadores[0])
    for codigo in senadores[:10]:  # o primeiro que tenha discurso no período
        periodo = {"data_inicio": "2025-03-01", "data_fim": "2025-11-30"}
        if discursos := (await chamar("senado_discursos", codigo_senador=codigo, **periodo))["itens"]:
            await chamar("senado_discurso_texto", codigo_pronunciamento=str(discursos[0]["codigo"]))
            break
    await chamar("senado_pesquisar_materias", termo="reciclagem")
    await chamar("senado_materia", sigla="PLP", numero=167, ano=2024)
    await chamar("senado_votacoes")
    await chamar("senado_agenda")
    await chamar("senado_comissoes")
    await chamar("senado_comissao", sigla="CAE")
    await chamar("senado_ceap")
    await chamar("senado_contratos", ano=2025)
    await chamar("congresso_acompanhar_proposicao", sigla="PLP", numero=167, ano=2024)

    assert chamadas == {f.name for f in (await cliente.list_tools()).tools}
