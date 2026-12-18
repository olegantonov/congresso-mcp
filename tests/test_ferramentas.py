"""Comportamento das ferramentas com clientes falsos. Todos os dados são fictícios."""

import json

import pytest
from camara_client import CamaraNotFoundError

pytestmark = pytest.mark.anyio


def _json(resultado):
    assert not resultado.is_error, resultado.content[0].text
    return json.loads(resultado.content[0].text)


async def test_registro_inexistente_vira_mensagem_clara(cliente, camara_falsa):
    camara_falsa.erro = CamaraNotFoundError("404")
    resultado = await cliente.call_tool("camara_deputado", {"id_deputado": 1})
    assert resultado.is_error
    assert "Registro não encontrado" in resultado.content[0].text


async def test_despesas_deputado_omitem_cpf(cliente, camara_falsa):
    camara_falsa.respostas["/deputados/1/despesas"] = [
        {
            "tipoDespesa": "COMBUSTÍVEIS",
            "valorLiquido": 300.5,
            "nomeFornecedor": "Posto Fictício Ltda",
            "cnpjCpfFornecedor": "00.000.000/0001-91",
            "dataDocumento": "2026-01-10",
        },
        {
            "tipoDespesa": "HOSPEDAGEM",
            "valorLiquido": 200,
            "nomeFornecedor": "Pessoa Física Fictícia",
            "cnpjCpfFornecedor": "000.000.001-91",
            "dataDocumento": "2026-01-11",
        },
    ]
    dados = _json(await cliente.call_tool("camara_despesas_deputado", {"id_deputado": 1, "ano": 2026}))
    assert dados["total_liquido"] == 500.5
    assert dados["por_tipo"][0]["nome"] == "COMBUSTÍVEIS"
    texto = json.dumps(dados)
    assert "000.000.001-91" not in texto
    assert "00000000191" not in texto
    assert dados["maiores_despesas"][0]["cnpj"]


async def test_ceap_senado_por_senador(cliente, senado_adm_falso):
    senado_adm_falso.ceap = [
        {
            "nomeSenador": "FULANO FICTÍCIO",
            "mes": 1,
            "tipoDespesa": "Passagens",
            "fornecedor": "Aérea X",
            "cpfCnpj": "00.000.000/0001-91",
            "valorReembolsado": 100.0,
            "data": "2026-01-05",
        },
        {
            "nomeSenador": "FULANO FICTÍCIO",
            "mes": 2,
            "tipoDespesa": "Passagens",
            "fornecedor": "Pessoa Y",
            "cpfCnpj": "000.000.001-91",
            "valorReembolsado": 50.0,
            "data": "2026-02-05",
        },
        {
            "nomeSenador": "BELTRANA FICTÍCIA",
            "mes": 1,
            "tipoDespesa": "Aluguel",
            "fornecedor": "Imóveis Z",
            "cpfCnpj": "00.000.000/0002-72",
            "valorReembolsado": 900.0,
            "data": "2026-01-02",
        },
    ]
    dados = _json(await cliente.call_tool("senado_ceap", {"nome_senador": "fulano ficticio", "ano": 2026}))
    assert dados["senador"] == "FULANO FICTÍCIO"
    assert dados["total_reembolsado"] == 150.0
    assert dados["por_mes"] == {"01": 100.0, "02": 50.0}
    assert "000.000.001-91" not in json.dumps(dados)

    ranking = _json(await cliente.call_tool("senado_ceap", {"ano": 2026}))
    assert ranking["ranking"][0]["nome"] == "BELTRANA FICTÍCIA"


async def test_ceap_senado_nome_ambiguo(cliente, senado_adm_falso):
    senado_adm_falso.ceap = [
        {"nomeSenador": "ANA FICTÍCIA", "valorReembolsado": 1},
        {"nomeSenador": "ANA OUTRA", "valorReembolsado": 1},
    ]
    resultado = await cliente.call_tool("senado_ceap", {"nome_senador": "ana", "ano": 2026})
    assert resultado.is_error
    assert "mais de um senador" in resultado.content[0].text


async def test_pesquisa_de_materias_exige_filtro(cliente):
    resultado = await cliente.call_tool("senado_pesquisar_materias", {})
    assert resultado.is_error


async def test_periodo_invalido(cliente, camara_falsa):
    resultado = await cliente.call_tool("camara_votacoes", {"data_inicio": "2026-03-10", "data_fim": "2026-03-01"})
    assert resultado.is_error
