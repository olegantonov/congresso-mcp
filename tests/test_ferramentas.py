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


async def test_despesas_deputado_corrigem_o_sinal_da_camara(cliente, camara_falsa):
    def despesa(tipo, documento, liquido):
        return {"tipoDespesa": tipo, "valorDocumento": documento, "valorLiquido": liquido, "nomeFornecedor": tipo}

    camara_falsa.respostas["/deputados/1/despesas"] = [
        despesa("DIVULGAÇÃO", 1000.0, -1000.0),  # gasto comum publicado com sinal trocado
        despesa("TELEFONIA", 100.0, -80.0),  # idem, com reembolso parcial
        despesa("PASSAGEM", 500.0, 500.0),
        despesa("PASSAGEM", -200.0, -200.0),  # estorno de verdade
    ]
    dados = _json(await cliente.call_tool("camara_despesas_deputado", {"id_deputado": 1, "ano": 2026}))
    assert dados["total_liquido"] == 1380.0
    assert {g["nome"]: g["total"] for g in dados["por_tipo"]} == {
        "DIVULGAÇÃO": 1000.0,
        "PASSAGEM": 300.0,
        "TELEFONIA": 80.0,
    }
    assert [d["valor"] for d in dados["maiores_despesas"]] == [1000.0, 500.0, 80.0, -200.0]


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


async def test_pesquisa_de_materias_divide_periodo_longo(cliente, senado_falso):
    senado_falso.processos = [
        {"id": n, "dataApresentacao": d} for n, d in enumerate(["2023-01-01", "2023-12-31", "2024-01-01", "2025-06-30"])
    ]
    filtros = {"termo": "fictício", "apresentada_desde": "2023-01-01", "apresentada_ate": "2025-06-30"}
    dados = _json(await cliente.call_tool("senado_pesquisar_materias", filtros))
    assert len(senado_falso.pesquisas) == 3
    assert [i["id"] for i in dados["itens"]] == [3, 2, 1, 0]
    assert "cobertura" not in dados


async def test_pesquisa_de_materias_com_sigla_usa_uma_consulta(cliente, senado_falso):
    filtros = {"sigla": "prs", "apresentada_desde": "2015-01-01", "apresentada_ate": "2025-06-30"}
    _json(await cliente.call_tool("senado_pesquisar_materias", filtros))
    assert len(senado_falso.pesquisas) == 1
    assert senado_falso.pesquisas[0]["sigla"] == "PRS"
    assert senado_falso.pesquisas[0]["data_inicio_apresentacao"] == "2015-01-01"


async def test_pesquisa_de_materias_avisa_cobertura_parcial(cliente, senado_falso):
    dados = _json(await cliente.call_tool("senado_pesquisar_materias", {"termo": "fictício"}))
    assert "em tramitação" in dados["cobertura"]
    dados = _json(
        await cliente.call_tool("senado_pesquisar_materias", {"autor": "Fulano", "apresentada_ate": "2020-06-30"})
    )
    assert "2019-07-02 a 2020-06-30" in dados["cobertura"]


@pytest.mark.parametrize(
    ("filtros", "mensagem"),
    [
        ({"termo": "x", "tramitando": False}, "encerradas"),
        ({"termo": "x", "apresentada_desde": "2000-01-01", "apresentada_ate": "2020-01-01"}, "10 anos"),
        ({"sigla": "PL", "apresentada_desde": "2020-02-01", "apresentada_ate": "2020-01-01"}, "posterior"),
    ],
)
async def test_pesquisa_de_materias_explica_o_que_nao_da(cliente, senado_falso, filtros, mensagem):
    resultado = await cliente.call_tool("senado_pesquisar_materias", filtros)
    assert resultado.is_error
    assert mensagem in resultado.content[0].text
    assert not senado_falso.pesquisas


async def test_periodo_invalido(cliente, camara_falsa):
    resultado = await cliente.call_tool("camara_votacoes", {"data_inicio": "2026-03-10", "data_fim": "2026-03-01"})
    assert resultado.is_error
