"""Consulta que cruza as duas Casas."""

import asyncio
from typing import Annotated

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from .clientes import camara, camara_lista, senado
from .formatar import como_lista, encurtar, pegar, resposta
from .registro import ferramenta
from .senado import PAGINA_MATERIA

FICHA_CAMARA = "https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao={}"


async def _na_camara(sigla: str, numero: int, ano: int) -> dict | None:
    achados = await camara_lista("/proposicoes", {"siglaTipo": sigla, "numero": numero, "ano": ano}, limite=5)
    if not achados:
        return None
    detalhe = await camara().get_proposicao_detalhe(achados[0]["id"])
    status = detalhe.get("statusProposicao") or {}
    return {
        "id": detalhe.get("id"),
        "ementa": detalhe.get("ementa"),
        "apresentacao": detalhe.get("dataApresentacao"),
        "situacao": status.get("descricaoSituacao"),
        "orgao_atual": status.get("siglaOrgao"),
        "ultima_acao": status.get("descricaoTramitacao"),
        "data_ultima_acao": status.get("dataHora"),
        "despacho": encurtar(status.get("despacho"), 400),
        "pagina": FICHA_CAMARA.format(detalhe.get("id")),
    }


async def _no_senado(sigla: str, numero: int, ano: int) -> dict | None:
    achados = await senado().pesquisar_processos(sigla=sigla, numero=str(numero), ano=ano, tramitando=None)
    exatos = [p for p in achados if str(p.get("numero", "")).lstrip("0") == str(numero)]
    if not (exatos or achados):
        return None
    processo = await senado().get_processo(str((exatos or achados)[0]["id"]))
    informes = [i for a in como_lista(processo.get("autuacoes")) for i in como_lista(a.get("informesLegislativos"))]
    ultimo = max(informes, key=lambda i: i.get("data") or "", default={})
    return {
        "id_processo": processo.get("id"),
        "codigo_materia": processo.get("codigoMateria"),
        "identificacao": processo.get("identificacao"),
        "ementa": pegar(processo, "conteudo", "ementa"),
        "casa_iniciadora": processo.get("siglaCasaIniciadora"),
        "casa_identificadora": processo.get("casaIdentificadora"),
        "tramitando": processo.get("tramitando"),
        "situacao": processo.get("situacaoAtual") or processo.get("siglaSituacaoAtual"),
        "data_situacao": processo.get("dataSituacaoAtual"),
        "ultima_acao": encurtar(ultimo.get("descricao"), 400),
        "data_ultima_acao": ultimo.get("data"),
        "norma_gerada": processo.get("normaGerada"),
        "_outros_numeros": como_lista(processo.get("outrosNumeros")),
        "pagina": PAGINA_MATERIA.format(processo.get("codigoMateria")) if processo.get("codigoMateria") else None,
    }


def _vinculo(sigla: str, numero: int, ano: int, senado_dados: dict) -> bool:
    """O Senado registra o número da Câmara em `outrosNumeros` ou indica a Câmara como casa de origem."""
    if senado_dados.get("casa_iniciadora") == "CD" or senado_dados.get("casa_identificadora") == "CD":
        return True
    for outro in senado_dados.get("_outros_numeros", []):
        casa = outro.get("casaIdentificadora") or outro.get("enteIdentificador")
        if (
            casa in ("CD", "Câmara dos Deputados")
            and str(outro.get("numero", "")).lstrip("0") == str(numero)
            and str(outro.get("ano")) == str(ano)
        ):
            return True
    return False


@ferramenta("Acompanhar proposição nas duas Casas")
async def congresso_acompanhar_proposicao(
    sigla: Annotated[str, Field(max_length=20, description="Tipo da proposição. Ex.: 'PL', 'PEC', 'PLP', 'MPV'.")],
    numero: Annotated[int, Field(ge=1, le=2_000_000_000, description="Número. Ex.: 167.")],
    ano: Annotated[int, Field(ge=1, le=2_000_000_000, description="Ano. Ex.: 2024.")],
) -> str:
    """Mostra onde uma proposição está na Câmara e no Senado, lado a lado.

    Desde 2019 as duas Casas usam o mesmo número para a mesma proposição.
    Para proposições anteriores, o Senado pode usar outra sigla (PLC, PLS);
    nesse caso, pesquise com `senado_pesquisar_materias`.
    """
    sigla = sigla.strip().upper()
    camara_dados, senado_dados = await asyncio.gather(
        _na_camara(sigla, numero, ano), _no_senado(sigla, numero, ano), return_exceptions=True
    )
    erros = {}
    for casa, valor in (("camara", camara_dados), ("senado", senado_dados)):
        if isinstance(valor, BaseException):
            erros[casa] = f"Consulta falhou: {type(valor).__name__}. Tente de novo."
    if len(erros) == 2:
        raise ToolError("As APIs da Câmara e do Senado não responderam. Tente de novo em instantes.")
    camara_dados = None if "camara" in erros else camara_dados
    senado_dados = None if "senado" in erros else senado_dados

    identificacao = f"{sigla} {numero}/{ano}"
    dados: dict = {"proposicao": identificacao}
    dados["camara"] = erros.get("camara") or camara_dados or "Não encontrada na Câmara."
    if senado_dados:
        dados["vinculo_confirmado"] = _vinculo(sigla, numero, ano, senado_dados) if camara_dados else None
        senado_dados.pop("_outros_numeros", None)
    dados["senado"] = erros.get("senado") or senado_dados or "Não encontrada no Senado."

    notas = []
    if ano < 2019:
        notas.append(
            "Antes de 2019 cada Casa numerava as proposições de forma própria. "
            "No Senado, projetos vindos da Câmara usavam a sigla PLC. Confira com senado_pesquisar_materias."
        )
    if camara_dados and senado_dados and not dados.get("vinculo_confirmado"):
        notas.append(
            "As duas Casas têm uma proposição com esse número, mas o Senado não registra o vínculo. "
            "Compare as ementas antes de tratá-las como a mesma proposição."
        )
    if notas:
        dados["notas"] = notas
    return resposta(dados)
