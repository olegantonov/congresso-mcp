"""Contrato do servidor: ferramentas, anotações e prompts."""

import pytest

pytestmark = pytest.mark.anyio

EXPECTED_TOOLS = 26


async def test_lista_de_ferramentas(cliente):
    ferramentas = (await cliente.list_tools()).tools
    assert len(ferramentas) == EXPECTED_TOOLS
    nomes = [f.name for f in ferramentas]
    assert len(set(nomes)) == len(nomes)
    assert all(n.startswith(("camara_", "senado_", "congresso_")) for n in nomes)


async def test_ferramentas_sao_somente_leitura(cliente):
    for f in (await cliente.list_tools()).tools:
        anot = f.annotations
        assert anot is not None, f.name
        assert anot.read_only_hint is True, f.name
        assert anot.destructive_hint is False, f.name
        assert anot.title, f.name
        assert f.description and len(f.description) > 30, f.name


async def test_parametros_documentados(cliente):
    for f in (await cliente.list_tools()).tools:
        for nome, schema in f.input_schema.get("properties", {}).items():
            assert schema.get("description") or nome == "limite", f"{f.name}.{nome} sem descrição"


async def test_prompts(cliente):
    prompts = (await cliente.list_prompts()).prompts
    assert {p.name for p in prompts} == {"resumo_semana", "perfil_parlamentar", "acompanhar_proposicao"}
    resultado = await cliente.get_prompt("perfil_parlamentar", {"nome": "Fulano de Tal"})
    texto = resultado.messages[0].content.text
    assert "Fulano de Tal" in texto
