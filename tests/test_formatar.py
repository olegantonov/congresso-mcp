from datetime import date

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from congresso_mcp import formatar


def test_limpar_descarta_vazios_e_campos_sensiveis():
    entrada = {"nome": " Ana ", "cpf": "123", "uri": "x", "uriPartido": "y", "vazio": "", "lista": [], 3: "mês"}
    assert formatar.limpar(entrada) == {"nome": "Ana", 3: "mês"}


def test_documento_empresa_mantem_so_cnpj():
    assert formatar.documento_empresa("00.000.000/0001-91") == "00.000.000/0001-91"
    assert formatar.documento_empresa("000.000.001-91") is None
    assert formatar.documento_empresa(None) is None


def test_somar_por():
    itens = [{"t": "a", "v": 1}, {"t": "b", "v": 5}, {"t": "a", "v": "2.5"}]
    assert formatar.somar_por(itens, "t", "v") == [
        {"nome": "b", "total": 5.0, "documentos": 1},
        {"nome": "a", "total": 3.5, "documentos": 2},
    ]


def test_periodo_rejeita_intervalo_longo():
    with pytest.raises(ToolError):
        formatar.periodo(date(2026, 1, 1), date(2026, 12, 31), dias_padrao=7, max_dias=90)


def test_resposta_respeita_teto():
    texto = formatar.resposta({"itens": ["x" * 1000] * 200})
    assert len(texto) <= formatar.MAX_CARACTERES + 500


def test_normalizar():
    assert formatar.normalizar("  Comissão  de Ética ") == formatar.normalizar("comissao de etica")


def test_documento_empresa_valida_digito_verificador():
    from congresso_mcp.formatar import documento_empresa

    assert documento_empresa("11222333000181") == "11.222.333/0001-81"
    assert documento_empresa("11.222.333/0001-81") == "11.222.333/0001-81"
    # CPF válido completado com zeros até 14 dígitos não pode sair como CNPJ.
    assert documento_empresa("00052998224725") is None
    assert documento_empresa("52998224725") is None
    assert documento_empresa("11222333000182") is None
    assert documento_empresa("00000000000000") is None
    assert documento_empresa(None) is None
