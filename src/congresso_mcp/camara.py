"""Ferramentas da Câmara dos Deputados (API Dados Abertos v2)."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Annotated, Literal

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from .clientes import camara, camara_lista, camara_subrecurso
from .concorrencia import juntar
from .formatar import (
    documento_empresa,
    encurtar,
    hoje,
    normalizar,
    numero,
    pegar,
    periodo,
    recorte,
    resposta,
    somar_por,
    validar_uf,
)
from .registro import Limite, ferramenta

PLENARIO = 180
MAX_ID = 2_000_000_000
PAGINAS_DESPESAS = 30
MAX_DESPESAS = PAGINAS_DESPESAS * 100
"""Documentos lidos de um ano de CEAP. O maior caso conhecido tem 2.149."""

FICHA_PROPOSICAO = "https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao={}"

IdDeputado = Annotated[
    int, Field(ge=1, le=MAX_ID, description="ID do deputado na API da Câmara (devolvido por camara_buscar_deputados).")
]
DataOpcional = Annotated[date | None, Field(description="Data no formato AAAA-MM-DD.")]


def _sigla_proposicao(item: dict) -> str | None:
    tipo, num, ano = item.get("siglaTipo"), item.get("numero"), item.get("ano")
    if not (tipo and num and ano):
        return None
    return f"{tipo} {num}/{ano}"


def _aprovada(valor) -> bool | None:
    if valor in (None, ""):
        return None
    return bool(int(valor))


# ---------------------------------------------------------------- deputados


@ferramenta("Buscar deputados")
async def camara_buscar_deputados(
    nome: Annotated[str | None, Field(max_length=200, description="Parte do nome parlamentar. Ex.: 'Silva'.")] = None,
    uf: Annotated[str | None, Field(max_length=200, description="Sigla da UF. Ex.: 'SP'.")] = None,
    partido: Annotated[
        str | None, Field(max_length=200, description="Sigla do partido, como a Câmara publica.")
    ] = None,
    legislatura: Annotated[
        int | None,
        Field(description="Número da legislatura (57 = 2023 a 2027). Sem ele, vêm só os deputados em exercício."),
    ] = None,
    limite: Limite = 50,
) -> str:
    """Encontra deputados federais por nome, UF, partido ou legislatura.

    Devolve o `id` usado nas demais ferramentas `camara_*`.
    """
    params: dict = {"ordem": "ASC", "ordenarPor": "nome"}
    if nome:
        params["nome"] = nome
    if uf:
        params["siglaUf"] = validar_uf(uf)
    if partido:
        params["siglaPartido"] = partido.upper()
    if legislatura:
        params["idLegislatura"] = legislatura
    itens = await camara_lista("/deputados", params, limite=limite + 1)
    dados = [
        {
            "id": d.get("id"),
            "nome": d.get("nome"),
            "partido": d.get("siglaPartido"),
            "uf": d.get("siglaUf"),
            "legislatura": d.get("idLegislatura"),
            "email": d.get("email"),
        }
        for d in itens
    ]
    return resposta(recorte(dados, limite))


SecaoDeputado = Literal["orgaos", "frentes", "ocupacoes", "profissoes"]


@ferramenta("Perfil de deputado")
async def camara_deputado(
    id_deputado: IdDeputado,
    secoes: Annotated[
        list[SecaoDeputado] | None,
        Field(description="Dados extras: órgãos e comissões, frentes parlamentares, ocupações, profissões."),
    ] = None,
) -> str:
    """Perfil de um deputado: partido, UF, situação, gabinete, contatos e, se pedido, comissões e frentes."""
    detalhe = await camara().get_deputado_detalhe(id_deputado)
    status = detalhe.get("ultimoStatus") or {}
    perfil = {
        "id": detalhe.get("id"),
        "nome": status.get("nomeEleitoral") or status.get("nome"),
        "nome_civil": detalhe.get("nomeCivil"),
        "partido": status.get("siglaPartido"),
        "uf": status.get("siglaUf"),
        "legislatura": status.get("idLegislatura"),
        "situacao": status.get("situacao"),
        "condicao_eleitoral": status.get("condicaoEleitoral"),
        "email": status.get("email"),
        "gabinete": status.get("gabinete"),
        "sexo": detalhe.get("sexo"),
        "data_nascimento": detalhe.get("dataNascimento"),
        "naturalidade": ", ".join(filter(None, [detalhe.get("municipioNascimento"), detalhe.get("ufNascimento")])),
        "escolaridade": detalhe.get("escolaridade"),
        "redes_sociais": detalhe.get("redeSocial"),
        "site": detalhe.get("urlWebsite"),
        "pagina": f"https://www.camara.leg.br/deputados/{id_deputado}",
    }

    secoes = list(dict.fromkeys(secoes or []))
    buscas = {
        "orgaos": lambda: camara_lista(f"/deputados/{id_deputado}/orgaos", limite=200),
        "frentes": lambda: camara_subrecurso(f"/deputados/{id_deputado}/frentes"),
        "ocupacoes": lambda: camara_subrecurso(f"/deputados/{id_deputado}/ocupacoes"),
        "profissoes": lambda: camara_subrecurso(f"/deputados/{id_deputado}/profissoes"),
    }
    resultados = await juntar(*(buscas[s]() for s in secoes))
    for secao, itens in zip(secoes, resultados, strict=True):
        if secao == "orgaos":
            itens = sorted(itens, key=lambda o: o.get("dataInicio") or "", reverse=True)
            perfil["orgaos"] = [
                {
                    "sigla": o.get("siglaOrgao"),
                    "nome": o.get("nomeOrgao"),
                    "cargo": o.get("titulo"),
                    "inicio": o.get("dataInicio"),
                    "fim": o.get("dataFim"),
                }
                for o in itens[:40]
            ]
        elif secao == "frentes":
            perfil["frentes"] = [{"id": f.get("id"), "titulo": f.get("titulo")} for f in itens]
        else:
            perfil[secao] = itens
    return resposta(perfil)


def _valor_cota(despesa: dict) -> float:
    """Valor líquido de uma despesa da cota, com o sinal corrigido.

    A Câmara publica ``valorLiquido`` negativo na maioria das despesas comuns,
    na API e nos arquivos anuais. Quem indica estorno é o ``valorDocumento``
    negativo (em geral, passagem cancelada). Com essa regra, a soma confere com
    o total mostrado na página do deputado no portal da Câmara.
    """
    valor = abs(numero(despesa.get("valorLiquido")))
    return -valor if numero(despesa.get("valorDocumento")) < 0 else valor


@ferramenta("Despesas de deputado (CEAP)", peso=5)
async def camara_despesas_deputado(
    id_deputado: IdDeputado,
    ano: Annotated[int | None, Field(ge=2008, le=2100, description="Ano das despesas. Padrão: ano atual.")] = None,
    mes: Annotated[int | None, Field(ge=1, le=12, description="Mês (1 a 12). Sem ele, soma o ano todo.")] = None,
    maiores: Annotated[int, Field(ge=0, le=50, description="Quantas despesas individuais mais altas listar.")] = 10,
) -> str:
    """Gastos da cota parlamentar (CEAP) de um deputado, somados por tipo e por fornecedor.

    Valores líquidos em reais, já descontados os estornos (valores negativos,
    em geral passagens canceladas). CPF de fornecedor pessoa física é omitido.
    """
    ano = ano or hoje().year
    if ano > hoje().year:
        raise ToolError(f"O ano {ano} ainda não tem despesas.")
    params: dict = {"ano": ano}
    if mes:
        params["mes"] = mes
    itens = await camara_lista(f"/deputados/{id_deputado}/despesas", params, limite=MAX_DESPESAS + 1)
    if len(itens) > MAX_DESPESAS:
        raise ToolError(
            f"Há mais de {MAX_DESPESAS} documentos de despesa nesse período; um total parcial enganaria. "
            "Informe o parâmetro 'mes' para consultar um mês por vez."
        )
    itens = [{**i, "valorLiquido": _valor_cota(i)} for i in itens]
    total = round(sum(i["valorLiquido"] for i in itens), 2)
    mais_altas = sorted(itens, key=lambda i: i["valorLiquido"], reverse=True)[:maiores]
    return resposta(
        {
            "id_deputado": id_deputado,
            "ano": ano,
            "mes": mes,
            "documentos": len(itens),
            "total_liquido": total,
            "por_tipo": somar_por(itens, "tipoDespesa", "valorLiquido"),
            "principais_fornecedores": somar_por(itens, "nomeFornecedor", "valorLiquido", limite=10),
            "maiores_despesas": [
                {
                    "data": i.get("dataDocumento"),
                    "tipo": i.get("tipoDespesa"),
                    "fornecedor": i.get("nomeFornecedor"),
                    "cnpj": documento_empresa(i.get("cnpjCpfFornecedor")),
                    "valor": i["valorLiquido"],
                    "documento": i.get("urlDocumento"),
                }
                for i in mais_altas
            ],
            "fonte": "Câmara dos Deputados, Cota para o Exercício da Atividade Parlamentar",
        }
    )


@ferramenta("Discursos de deputado")
async def camara_discursos_deputado(
    id_deputado: IdDeputado,
    data_inicio: DataOpcional = None,
    data_fim: DataOpcional = None,
    incluir_transcricao: Annotated[
        bool, Field(description="Inclui a transcrição (até 3.000 caracteres por discurso).")
    ] = False,
    limite: Limite = 10,
) -> str:
    """Discursos de um deputado no período, do mais recente ao mais antigo. Padrão: últimos 90 dias."""
    inicio, fim = periodo(data_inicio, data_fim, dias_padrao=90, max_dias=366)
    params = {
        "dataInicio": inicio.isoformat(),
        "dataFim": fim.isoformat(),
        "ordenarPor": "dataHoraInicio",
        "ordem": "DESC",
    }
    itens = await camara_lista(f"/deputados/{id_deputado}/discursos", params, limite=limite + 1)
    dados = []
    for d in itens:
        discurso = {
            "data": d.get("dataHoraInicio"),
            "tipo": d.get("tipoDiscurso"),
            "fase": pegar(d, "faseEvento", "titulo"),
            "sumario": d.get("sumario"),
            "palavras_chave": d.get("keywords"),
            "texto": d.get("urlTexto"),
        }
        if incluir_transcricao:
            discurso["transcricao"] = encurtar(d.get("transcricao"), 3000)
        dados.append(discurso)
    return resposta({"periodo": [inicio, fim], **recorte(dados, limite)})


# ---------------------------------------------------------------- proposições


@ferramenta("Pesquisar proposições na Câmara")
async def camara_pesquisar_proposicoes(
    termos: Annotated[str | None, Field(max_length=200, description="Palavras-chave na ementa e na indexação.")] = None,
    sigla_tipo: Annotated[str | None, Field(max_length=200, description="Tipo: PL, PEC, PLP, MPV, PDL, REQ...")] = None,
    numero: Annotated[int | None, Field(ge=1, le=2_000_000_000, description="Número da proposição.")] = None,
    ano: Annotated[int | None, Field(description="Ano de apresentação.")] = None,
    autor: Annotated[str | None, Field(max_length=200, description="Nome do autor.")] = None,
    cod_tema: Annotated[
        int | None, Field(ge=1, le=100_000, description="Código de tema (lista em camara_referencias).")
    ] = None,
    apresentada_desde: DataOpcional = None,
    apresentada_ate: DataOpcional = None,
    limite: Limite = 20,
) -> str:
    """Pesquisa proposições (projetos, PECs, MPs, requerimentos) na Câmara.

    Sem `ano` nem datas, a API só considera proposições apresentadas nos
    últimos 30 dias. O filtro `ano` alcança as mais antigas.
    """
    if apresentada_desde and apresentada_ate and (apresentada_ate - apresentada_desde).days > 92:
        raise ToolError(
            "A Câmara aceita no máximo 3 meses entre 'apresentada_desde' e 'apresentada_ate'. "
            "Para um ano inteiro, use o parâmetro 'ano'; ou divida a consulta em períodos menores."
        )
    params: dict = {"ordem": "DESC", "ordenarPor": "id"}
    for chave, valor in (
        ("keywords", termos),
        ("siglaTipo", sigla_tipo.upper() if sigla_tipo else None),
        ("numero", numero),
        ("ano", ano),
        ("autor", autor),
        ("codTema", cod_tema),
        ("dataApresentacaoInicio", apresentada_desde.isoformat() if apresentada_desde else None),
        ("dataApresentacaoFim", apresentada_ate.isoformat() if apresentada_ate else None),
    ):
        if valor not in (None, ""):
            params[chave] = valor
    itens = await camara_lista("/proposicoes", params, limite=limite + 1)
    dados = [{"id": p.get("id"), "sigla": _sigla_proposicao(p), "ementa": p.get("ementa")} for p in itens]
    return resposta(recorte(dados, limite))


SecaoProposicao = Literal["autores", "tramitacao", "votacoes", "temas", "relacionadas"]


@ferramenta("Detalhe de proposição da Câmara", peso=lambda a: 3 if len(a.get("secoes") or []) >= 3 else 1)
async def camara_proposicao(
    id_proposicao: Annotated[int, Field(ge=1, le=MAX_ID, description="ID da proposição na API da Câmara.")],
    secoes: Annotated[
        list[SecaoProposicao] | None,
        Field(description="Dados extras. Padrão: autores e tramitação."),
    ] = None,
    limite: Annotated[int, Field(ge=1, le=100, description="Máximo de itens por seção.")] = 15,
) -> str:
    """Situação atual, ementa, autores, últimos passos da tramitação e votações de uma proposição."""
    secoes = list(dict.fromkeys(secoes if secoes is not None else ["autores", "tramitacao"]))
    detalhe, *extras = await juntar(
        camara().get_proposicao_detalhe(id_proposicao),
        *(camara_subrecurso(f"/proposicoes/{id_proposicao}/{s.replace('tramitacao', 'tramitacoes')}") for s in secoes),
    )
    status = detalhe.get("statusProposicao") or {}
    dados: dict = {
        "id": detalhe.get("id"),
        "sigla": _sigla_proposicao(detalhe),
        "tipo": detalhe.get("descricaoTipo"),
        "ementa": detalhe.get("ementa"),
        "ementa_detalhada": detalhe.get("ementaDetalhada"),
        "palavras_chave": detalhe.get("keywords"),
        "apresentacao": detalhe.get("dataApresentacao"),
        "situacao": {
            "data": status.get("dataHora"),
            "orgao": status.get("siglaOrgao"),
            "situacao": status.get("descricaoSituacao"),
            "ultima_acao": status.get("descricaoTramitacao"),
            "despacho": status.get("despacho"),
            "regime": status.get("regime"),
            "apreciacao": status.get("apreciacao"),
        },
        "inteiro_teor": detalhe.get("urlInteiroTeor"),
        "pagina": FICHA_PROPOSICAO.format(id_proposicao),
    }
    for secao, itens in zip(secoes, extras, strict=True):
        if secao == "autores":
            dados["autores"] = [
                {"nome": a.get("nome"), "tipo": a.get("tipo"), "proponente": a.get("proponente") == 1}
                for a in itens[:limite]
            ]
        elif secao == "tramitacao":
            ordenados = sorted(itens, key=lambda t: int(t.get("sequencia") or 0), reverse=True)
            dados["tramitacao"] = recorte(
                [
                    {
                        "data": t.get("dataHora"),
                        "orgao": t.get("siglaOrgao"),
                        "acao": t.get("descricaoTramitacao"),
                        "situacao": t.get("descricaoSituacao"),
                        "despacho": encurtar(t.get("despacho"), 600),
                    }
                    for t in ordenados
                ],
                limite,
                total=len(ordenados),
            )
        elif secao == "votacoes":
            ordenadas = sorted(itens, key=lambda v: v.get("dataHoraRegistro") or v.get("data") or "", reverse=True)
            dados["votacoes"] = recorte(
                [
                    {
                        "id": v.get("id"),
                        "data": v.get("dataHoraRegistro") or v.get("data"),
                        "orgao": v.get("siglaOrgao"),
                        "descricao": encurtar(v.get("descricao"), 400),
                        "aprovada": _aprovada(v.get("aprovacao")),
                    }
                    for v in ordenadas
                ],
                limite,
                total=len(ordenadas),
            )
        elif secao == "temas":
            dados["temas"] = [t.get("tema") for t in itens]
        elif secao == "relacionadas":
            dados["relacionadas"] = recorte(
                [{"id": r.get("id"), "sigla": _sigla_proposicao(r), "ementa": r.get("ementa")} for r in itens],
                limite,
                total=len(itens),
            )
    return resposta(dados)


# ---------------------------------------------------------------- votações


@ferramenta("Votações da Câmara")
async def camara_votacoes(
    data_inicio: DataOpcional = None,
    data_fim: DataOpcional = None,
    somente_plenario: Annotated[
        bool, Field(description="Só votações do Plenário. Com false, inclui as comissões.")
    ] = True,
    id_orgao: Annotated[
        int | None, Field(ge=1, le=MAX_ID, description="ID de um órgão específico (sobrepõe somente_plenario).")
    ] = None,
    limite: Limite = 30,
) -> str:
    """Votações registradas no período, da mais recente para a mais antiga. Padrão: últimos 7 dias.

    Cada item traz o `id` da votação. Placar, orientações e votos nominais
    fazem parte do detalhe, em `camara_votacao`.
    """
    inicio, fim = periodo(data_inicio, data_fim, dias_padrao=7, max_dias=90)
    params: dict = {
        "dataInicio": inicio.isoformat(),
        # Na rota /votacoes a Câmara trata dataFim como limite exclusivo: um dia só
        # (inicio == fim) volta vazio. Pedimos um dia a mais para o fim ser inclusivo.
        "dataFim": (fim + timedelta(days=1)).isoformat(),
        "ordem": "DESC",
        "ordenarPor": "dataHoraRegistro",
    }
    orgao = id_orgao or (PLENARIO if somente_plenario else None)
    if orgao:
        params["idOrgao"] = orgao
    itens = await camara_lista("/votacoes", params, limite=limite + 1)
    dados = [
        {
            "id": v.get("id"),
            "data": v.get("dataHoraRegistro") or v.get("data"),
            "orgao": v.get("siglaOrgao"),
            "proposicao": v.get("proposicaoObjeto"),
            "descricao": encurtar(v.get("descricao"), 400),
            "aprovada": _aprovada(v.get("aprovacao")),
        }
        for v in itens
    ]
    return resposta({"periodo": [inicio, fim], **recorte(dados, limite)})


@ferramenta("Placar e votos de uma votação da Câmara")
async def camara_votacao(
    id_votacao: Annotated[str, Field(pattern=r"^\d{1,12}-\d{1,6}$", description="ID da votação, como '2487262-70'.")],
    listar_votos: Annotated[bool, Field(description="Lista o voto de cada deputado.")] = False,
    partido: Annotated[str | None, Field(max_length=200, description="Filtra a lista de votos por partido.")] = None,
    uf: Annotated[str | None, Field(max_length=200, description="Filtra a lista de votos por UF.")] = None,
) -> str:
    """Resultado de uma votação: descrição, placar, placar por partido, orientação das bancadas e votos nominais."""
    sigla_uf = validar_uf(uf) if uf else None
    detalhe, orientacoes, votos = await juntar(
        camara().get_votacao_detalhe(id_votacao),
        camara_subrecurso(f"/votacoes/{id_votacao}/orientacoes"),
        camara_subrecurso(f"/votacoes/{id_votacao}/votos"),
    )
    dados: dict = {
        "id": detalhe.get("id"),
        "data": detalhe.get("dataHoraRegistro") or detalhe.get("data"),
        "orgao": detalhe.get("siglaOrgao"),
        "descricao": detalhe.get("descricao"),
        "aprovada": _aprovada(detalhe.get("aprovacao")),
        "proposicoes_afetadas": [
            {"id": p.get("id"), "sigla": _sigla_proposicao(p), "ementa": encurtar(p.get("ementa"), 300)}
            for p in detalhe.get("proposicoesAfetadas") or []
        ],
        "orientacoes": [
            {"bancada": o.get("siglaPartidoBloco"), "orientacao": o.get("orientacaoVoto")} for o in orientacoes
        ],
    }
    if not votos:
        dados["votos"] = "Sem votos nominais registrados (votação simbólica ou não nominal)."
        return resposta(dados)

    compactos = [
        {
            "nome": pegar(v, "deputado_", "nome"),
            "partido": pegar(v, "deputado_", "siglaPartido"),
            "uf": pegar(v, "deputado_", "siglaUf"),
            "voto": v.get("tipoVoto"),
        }
        for v in votos
    ]
    dados["placar"] = dict(Counter(v["voto"] for v in compactos).most_common())
    por_partido: dict[str, Counter] = defaultdict(Counter)
    for v in compactos:
        por_partido[v["partido"] or "?"][v["voto"]] += 1
    dados["placar_por_partido"] = {p: dict(c) for p, c in sorted(por_partido.items())}
    if listar_votos or partido or uf:
        filtrados = [
            v
            for v in compactos
            if (not partido or (v["partido"] or "").upper() == partido.upper())
            and (not sigla_uf or (v["uf"] or "").upper() == sigla_uf)
        ]
        dados["votos"] = sorted(filtrados, key=lambda v: v["nome"] or "")
    return resposta(dados)


# ---------------------------------------------------------------- agenda, órgãos e referências


@ferramenta("Agenda da Câmara")
async def camara_agenda(
    data_inicio: DataOpcional = None,
    data_fim: DataOpcional = None,
    id_orgao: Annotated[
        int | None, Field(ge=1, le=MAX_ID, description="Só eventos de um órgão (180 = Plenário).")
    ] = None,
    limite: Limite = 50,
) -> str:
    """Sessões, reuniões de comissão e audiências no período. Padrão: hoje e os próximos 6 dias."""
    inicio, fim = periodo(data_inicio, data_fim, dias_padrao=6, max_dias=31, para_frente=True)
    params: dict = {
        "dataInicio": inicio.isoformat(),
        "dataFim": fim.isoformat(),
        "ordem": "ASC",
        "ordenarPor": "dataHoraInicio",
    }
    if id_orgao:
        params["idOrgao"] = id_orgao
    # A Câmara devolve uma linha por evento e órgão e agrupa por evento depois: um pedido de
    # N itens volta com menos de N eventos (itens=51 trouxe 50 e itens=100, 91). Com limite + 1
    # o excedente sumia e o corte passava sem aviso. Pede-se uma folga para detectá-lo.
    itens = await camara_lista("/eventos", params, limite=limite * 3 // 2 + 1)
    dados = [
        {
            "id": e.get("id"),
            "inicio": e.get("dataHoraInicio"),
            "situacao": e.get("situacao"),
            "tipo": e.get("descricaoTipo"),
            "descricao": encurtar(e.get("descricao"), 400),
            "orgaos": [o.get("sigla") for o in e.get("orgaos") or []],
            "local": pegar(e, "localCamara", "nome") or e.get("localExterno"),
        }
        for e in itens
    ]
    return resposta({"periodo": [inicio, fim], **recorte(dados, limite)})


@ferramenta("Detalhe e pauta de evento da Câmara")
async def camara_evento(
    id_evento: Annotated[int, Field(ge=1, le=MAX_ID, description="ID do evento (devolvido por camara_agenda).")],
    incluir_pauta: Annotated[bool, Field(description="Inclui os itens da pauta do evento.")] = True,
) -> str:
    """Detalhe de uma sessão ou reunião e os itens da pauta, com proposição e relator."""
    tarefas = [camara().get_evento_detalhe(id_evento)]
    if incluir_pauta:
        tarefas.append(camara_subrecurso(f"/eventos/{id_evento}/pauta"))
    detalhe, *resto = await juntar(*tarefas)
    dados: dict = {
        "id": detalhe.get("id"),
        "inicio": detalhe.get("dataHoraInicio"),
        "fim": detalhe.get("dataHoraFim"),
        "situacao": detalhe.get("situacao"),
        "tipo": detalhe.get("descricaoTipo"),
        "descricao": detalhe.get("descricao"),
        "orgaos": [{"sigla": o.get("sigla"), "nome": o.get("nome")} for o in detalhe.get("orgaos") or []],
        "local": pegar(detalhe, "localCamara", "nome") or detalhe.get("localExterno"),
        "requerimentos": [r.get("titulo") for r in detalhe.get("requerimentos") or []],
        "video": detalhe.get("urlRegistro"),
    }
    if incluir_pauta:
        pauta = resto[0]
        dados["pauta"] = [
            {
                "ordem": item.get("ordem"),
                "topico": item.get("topico"),
                "proposicao": _sigla_proposicao(item.get("proposicao_") or {}),
                "id_proposicao": pegar(item, "proposicao_", "id"),
                "ementa": encurtar(pegar(item, "proposicao_", "ementa"), 300),
                "relator": pegar(item, "relator", "nome"),
                "regime": item.get("regime"),
                "situacao": item.get("situacaoItem"),
            }
            for item in pauta
        ] or "Pauta não publicada na API."
    return resposta(dados)


@ferramenta("Órgãos e comissões da Câmara", peso=lambda a: 5 if a.get("nome") else 1)
async def camara_orgaos(
    sigla: Annotated[str | None, Field(max_length=200, description="Sigla exata. Ex.: 'CCJC'.")] = None,
    nome: Annotated[str | None, Field(max_length=200, description="Parte do nome. Ex.: 'educação'.")] = None,
    cod_tipo: Annotated[
        int | None, Field(description="Tipo de órgão (2 = comissão permanente; lista em camara_referencias).")
    ] = None,
    limite: Limite = 50,
) -> str:
    """Encontra comissões e outros órgãos da Câmara e devolve o `id` para `camara_orgao`."""
    params: dict = {"ordem": "ASC", "ordenarPor": "sigla"}
    if sigla:
        params["sigla"] = sigla.upper()
    if cod_tipo:
        params["codTipoOrgao"] = cod_tipo
    itens = await camara_lista("/orgaos", params, limite=2000 if nome else limite + 1)
    if nome:
        alvo = normalizar(nome)
        itens = [o for o in itens if alvo in normalizar(o.get("nome")) or alvo in normalizar(o.get("apelido"))]
    dados = [
        {"id": o.get("id"), "sigla": o.get("sigla"), "nome": o.get("nome"), "tipo": o.get("tipoOrgao")} for o in itens
    ]
    return resposta(recorte(dados, limite, total=len(dados) if nome else None))


@ferramenta("Detalhe e membros de órgão da Câmara")
async def camara_orgao(
    id_orgao: Annotated[
        int, Field(ge=1, le=MAX_ID, description="ID do órgão (devolvido por camara_orgaos). 180 = Plenário.")
    ],
    incluir_membros: Annotated[bool, Field(description="Inclui os membros atuais do órgão.")] = True,
) -> str:
    """Detalhe de uma comissão ou órgão e a composição atual (titulares, suplentes, presidência)."""
    tarefas = [camara().get_orgao_detalhe(id_orgao)]
    if incluir_membros:
        tarefas.append(camara_lista(f"/orgaos/{id_orgao}/membros", limite=600))
    detalhe, *resto = await juntar(*tarefas)
    dados: dict = {
        "id": detalhe.get("id"),
        "sigla": detalhe.get("sigla"),
        "nome": detalhe.get("nome"),
        "tipo": detalhe.get("tipoOrgao"),
        "instalacao": detalhe.get("dataInstalacao"),
        "sala": detalhe.get("sala"),
        "site": detalhe.get("urlWebsite"),
    }
    if incluir_membros:
        agora = hoje().isoformat()
        atuais = [m for m in resto[0] if not m.get("dataFim") or m["dataFim"][:10] >= agora]
        dados["membros"] = [
            {
                "id": m.get("id"),
                "nome": m.get("nome"),
                "partido": m.get("siglaPartido"),
                "uf": m.get("siglaUf"),
                "cargo": m.get("titulo"),
            }
            for m in atuais
        ]
    return resposta(dados)


_REFERENCIAS = {
    "tipos_proposicao": "/referencias/proposicoes/siglaTipo",
    "situacoes_proposicao": "/referencias/proposicoes/codSituacao",
    "temas": "/referencias/proposicoes/codTema",
    "tipos_evento": "/referencias/eventos/codTipoEvento",
    "tipos_orgao": "/referencias/orgaos/codTipoOrgao",
    "uf": "/referencias/uf",
}


@ferramenta("Tabelas de referência da Câmara")
async def camara_referencias(
    tabela: Annotated[
        Literal["tipos_proposicao", "situacoes_proposicao", "temas", "tipos_evento", "tipos_orgao", "uf"],
        Field(description="Qual tabela de códigos consultar."),
    ],
) -> str:
    """Códigos usados nos filtros: tipos e situações de proposição, temas, tipos de evento e de órgão, UFs."""
    itens = await camara()._get(_REFERENCIAS[tabela])
    dados = [
        {"cod": i.get("cod"), "sigla": i.get("sigla"), "nome": i.get("nome"), "descricao": i.get("descricao")}
        for i in itens
    ]
    return resposta({"tabela": tabela, "itens": dados})
