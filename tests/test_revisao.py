"""Regressões da revisão independente: cada teste falha se a proteção correspondente for retirada."""

import asyncio
import json
from unittest.mock import AsyncMock

import httpx
import pytest
from camara_client import BASE_URL as CAMARA_URL
from senado_client import SenadoNotFoundError

from congresso_mcp import clientes, server
from congresso_mcp.concorrencia import juntar
from congresso_mcp.transporte import DestinoBloqueado, RespostaGrande, TransporteOficial

pytestmark = pytest.mark.anyio


# ---------------------------------------------------------------- padrões de id


@pytest.mark.parametrize(
    ("ferramenta", "argumentos", "metodo"),
    [
        ("camara_votacao", {"id_votacao": "../deputados/1"}, "get_votacao_detalhe"),
        ("camara_votacao", {"id_votacao": "1-2/../x"}, "get_votacao_detalhe"),
        ("senado_senador", {"codigo": "../../x"}, "get_senador_detalhe"),
        ("senado_discursos", {"codigo_senador": "../1"}, "get_discursos_senador"),
        ("senado_discurso_texto", {"codigo_pronunciamento": "../../../outro"}, "_get_client"),
    ],
)
async def test_id_invalido_e_recusado_antes_de_qualquer_chamada(
    cliente, camara_falsa, senado_falso, ferramenta, argumentos, metodo
):
    alvo = camara_falsa if ferramenta.startswith("camara") else senado_falso
    dubles = AsyncMock()
    setattr(alvo, metodo, dubles)
    resultado = await cliente.call_tool(ferramenta, argumentos)
    assert resultado.is_error
    assert "match pattern" in resultado.content[0].text
    dubles.assert_not_called()
    assert not camara_falsa.chamadas


# ---------------------------------------------------------------- transporte


def test_http_usa_o_transporte_oficial():
    assert isinstance(clientes._http(CAMARA_URL, 5)._transport, TransporteOficial)
    assert isinstance(clientes.camara().client._transport, TransporteOficial)
    assert isinstance(clientes.senado().client._transport, TransporteOficial)
    assert isinstance(clientes.senado_adm().client._transport, TransporteOficial)
    clientes._estado.camara = clientes._estado.senado = clientes._estado.senado_adm = None


async def test_cliente_real_recusa_destino_fora_da_lista():
    with pytest.raises(DestinoBloqueado):
        await clientes._http(CAMARA_URL, 5).get("http://127.0.0.1:9/interno")


class _CorpoQueFalha(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b"x"

    async def aclose(self):
        raise RuntimeError("falha ao fechar")


class _Dentro(httpx.AsyncBaseTransport):
    def __init__(self, resposta):
        self.resposta = resposta

    async def handle_async_request(self, request):
        r = self.resposta(request)
        if isinstance(r, Exception):
            raise r
        return r


async def _varias(dentro, n=4, maximo=1000):
    """Faz ``n`` pedidos em série com uma única vaga por API: se uma vaga se perder, o pedido seguinte trava."""
    transporte = TransporteOficial(maximo, 1, 1000, dentro=_Dentro(dentro))
    async with httpx.AsyncClient(transport=transporte) as c:
        for _ in range(n):
            try:
                async with asyncio.timeout(2):
                    await c.get("https://legis.senado.leg.br/x")
            except (httpx.HTTPError, RuntimeError):
                pass


async def test_vaga_volta_apos_sucesso():
    await _varias(lambda req: httpx.Response(200, content=b"ok"))


async def test_vaga_volta_apos_excecao_da_rede():
    await _varias(lambda req: httpx.ConnectError("falhou"))


async def test_vaga_volta_apos_resposta_grande():
    await _varias(lambda req: httpx.Response(200, content=b"x" * 5000), maximo=1000)


async def test_vaga_volta_se_o_fechamento_do_corpo_falha():
    await _varias(lambda req: httpx.Response(200, headers={"content-encoding": "br"}, stream=_CorpoQueFalha()))


async def test_vaga_volta_se_o_cancelamento_cai_no_fechamento():
    class Lento(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"x"

        async def aclose(self):
            raise asyncio.CancelledError

    transporte = TransporteOficial(
        1000, 1, 1000, dentro=_Dentro(lambda r: httpx.Response(200, headers={"content-encoding": "br"}, stream=Lento()))
    )
    with pytest.raises((asyncio.CancelledError, httpx.HTTPError)):
        await transporte.handle_async_request(httpx.Request("GET", "https://legis.senado.leg.br/x"))
    async with asyncio.timeout(1):
        await transporte._ritmos["legis.senado.leg.br"].vagas.acquire()


# ---------------------------------------------------------------- juntar


async def test_juntar_cancela_as_irmas_e_espera_o_cancelamento():
    estado = {"cancelada": False, "terminou": False}

    async def lenta():
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            await asyncio.sleep(0.05)  # limpeza que o chamador precisa esperar
            estado["cancelada"] = True
            raise

    async def falha():
        await asyncio.sleep(0.01)
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        await juntar(lenta(), falha())
    assert estado["cancelada"], "juntar devolveu o erro sem esperar o cancelamento da irmã"


async def test_juntar_devolve_resultados_em_ordem():
    async def v(x):
        await asyncio.sleep(0.01 * (3 - x))
        return x

    assert await juntar(v(1), v(2)) == [1, 2]


async def test_juntar_sem_nada_devolve_lista_vazia():
    assert await juntar() == []


async def test_perfil_de_deputado_sem_secoes(cliente, camara_falsa, monkeypatch):
    async def detalhe(id_deputado):
        return {"id": id_deputado, "ultimoStatus": {"nomeEleitoral": "Fulana de Teste"}}

    monkeypatch.setattr(camara_falsa, "get_deputado_detalhe", detalhe)
    resultado = await cliente.call_tool("camara_deputado", {"id_deputado": 1})
    assert not resultado.is_error, resultado.content[0].text
    assert json.loads(resultado.content[0].text)["nome"] == "Fulana de Teste"


async def test_juntar_cancela_tudo_se_quem_chamou_estourou_o_prazo():
    cancelada = []

    async def lenta():
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelada.append(1)
            raise

    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.05):
            await juntar(lenta(), lenta())
    assert len(cancelada) == 2


def test_ferramentas_nao_usam_gather_cru():
    from pathlib import Path

    pasta = Path(server.__file__).parent
    for arquivo in ("camara.py", "senado.py"):
        assert "asyncio.gather" not in (pasta / arquivo).read_text(), arquivo


# ---------------------------------------------------------------- despesas, contratos, cache


def _despesa(i):
    return {"tipoDespesa": "X", "valorDocumento": 1.0, "valorLiquido": 1.0, "nomeFornecedor": f"F{i % 7}"}


async def test_despesas_acima_do_teto_sao_recusadas_sem_total_parcial(cliente, camara_falsa):
    from congresso_mcp.camara import MAX_DESPESAS

    camara_falsa.respostas["/deputados/1/despesas"] = [_despesa(i) for i in range(MAX_DESPESAS + 1)]
    resultado = await cliente.call_tool("camara_despesas_deputado", {"id_deputado": 1, "ano": 2026})
    assert resultado.is_error
    texto = resultado.content[0].text
    assert "mes" in texto and "total_liquido" not in texto


async def test_despesas_no_teto_exato_saem_inteiras_e_sem_aviso(cliente, camara_falsa):
    from congresso_mcp.camara import MAX_DESPESAS

    camara_falsa.respostas["/deputados/1/despesas"] = [_despesa(i) for i in range(MAX_DESPESAS)]
    resultado = await cliente.call_tool("camara_despesas_deputado", {"id_deputado": 1, "ano": 2026})
    dados = json.loads(resultado.content[0].text)
    assert not resultado.is_error
    assert dados["documentos"] == MAX_DESPESAS and dados["total_liquido"] == MAX_DESPESAS
    assert "aviso" not in dados


async def test_contratos_sem_resultado_devolvem_lista_vazia(cliente, senado_adm_falso):
    senado_adm_falso.get_contratos = AsyncMock(side_effect=SenadoNotFoundError("sem resultado"))
    resultado = await cliente.call_tool("senado_contratos", {"fornecedor": "inexistente"})
    assert not resultado.is_error
    assert json.loads(resultado.content[0].text)["total"] == 0


async def test_cache_da_ceap_tem_teto_de_anos_e_guarda_so_campos_usados():
    clientes._estado.cache.clear()
    cargas = []

    async def carregar(ano):
        cargas.append(ano)
        return [{"nomeSenador": "A", "valorReembolsado": 1, "detalhamento": "x" * 100, "id": ano}]

    for ano in range(2020, 2026):
        dados = await clientes.ceap_em_cache(ano, lambda ano=ano: carregar(ano))
    assert "detalhamento" not in dados[0]
    chaves = [k for k in clientes._estado.cache if k[0] == "ceap"]
    assert len(chaves) == 3
    assert sorted(k[1] for k in chaves) == [2023, 2024, 2025]
    await clientes.ceap_em_cache(2025, lambda: carregar(2025))
    assert cargas.count(2025) == 1
    clientes._estado.cache.clear()


# ---------------------------------------------------------------- servidor HTTP


def test_uvicorn_sobe_sem_log_de_acesso_e_sem_proxy_headers(monkeypatch):
    chamadas = {}
    monkeypatch.setattr(server.uvicorn, "run", lambda app, **kw: chamadas.update(kw))
    server.servir_http(type("A", (), {"host": "127.0.0.1", "port": 1, "allowed_host": [], "site": False})())
    assert chamadas["access_log"] is False
    assert chamadas["proxy_headers"] is False
    assert chamadas["server_header"] is False
    assert chamadas["log_level"] == "warning"


def test_logger_pai_mcp_e_silenciado():
    import logging

    server.criar_servidor()
    assert not logging.getLogger("mcp").isEnabledFor(logging.CRITICAL)


async def test_resposta_grande_pede_recorte_e_nao_expoe_url(cliente, senado_falso):
    senado_falso.pesquisar_processos = AsyncMock(side_effect=RespostaGrande("resposta maior que o limite do servidor"))
    resultado = await cliente.call_tool("senado_pesquisar_materias", {"sigla": "PL"})
    assert resultado.is_error
    texto = resultado.content[0].text
    assert "ano" in texto and "limite de tamanho" in texto and "http" not in texto
