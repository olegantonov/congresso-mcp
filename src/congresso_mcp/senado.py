"""Ferramentas do Senado Federal (Dados Abertos legislativos e administrativos)."""

from collections import Counter
from datetime import date, timedelta
from typing import Annotated, Literal

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from senado_client import SenadoNotFoundError

from .clientes import ceap_em_cache, em_cache, guardar, senado, senado_adm
from .concorrencia import juntar
from .formatar import (
    coletar,
    como_lista,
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

PAGINA_MATERIA = "https://www25.senado.leg.br/web/atividade/materias/-/materia/{}"
PAGINA_SENADOR = "https://www25.senado.leg.br/web/senadores/senador/-/perfil/{}"

CodigoSenador = Annotated[
    str, Field(pattern=r"^\d{1,10}$", description="Código do senador (devolvido por senado_buscar_senadores).")
]
DataOpcional = Annotated[date | None, Field(description="Data no formato AAAA-MM-DD.")]


def _texto(valor) -> str | None:
    """Alguns campos chegam ora como texto, ora como objeto com `Descricao`."""
    if isinstance(valor, dict):
        return valor.get("Descricao") or valor.get("DescricaoTipoUsoPalavra") or valor.get("Sigla")
    return valor


def _resumo_senador(p: dict) -> dict:
    ident = p.get("IdentificacaoParlamentar") or {}
    return {
        "codigo": ident.get("CodigoParlamentar"),
        "nome": ident.get("NomeParlamentar"),
        "nome_completo": ident.get("NomeCompletoParlamentar"),
        "partido": ident.get("SiglaPartidoParlamentar"),
        "uf": ident.get("UfParlamentar"),
        "email": ident.get("EmailParlamentar"),
        "bloco": pegar(ident, "Bloco", "NomeApelido") or pegar(ident, "Bloco", "NomeBloco"),
        "membro_mesa": ident.get("MembroMesa") == "Sim" or None,
    }


def _materia(m: dict | None) -> str | None:
    if not m:
        return None
    return m.get("DescricaoIdentificacao") or m.get("IdentificacaoProcesso")


# ---------------------------------------------------------------- senadores


@ferramenta("Buscar senadores")
async def senado_buscar_senadores(
    nome: Annotated[
        str | None, Field(max_length=200, description="Parte do nome, sem diferenciar acentos. Ex.: 'Silva'.")
    ] = None,
    uf: Annotated[str | None, Field(max_length=200, description="Sigla da UF. Ex.: 'RS'.")] = None,
    partido: Annotated[
        str | None, Field(max_length=200, description="Sigla do partido, como o Senado publica.")
    ] = None,
    legislatura: Annotated[
        int | None,
        Field(description="Número da legislatura (57 = 2023 a 2027). Sem ele, vêm os senadores em exercício."),
    ] = None,
    limite: Limite = 81,
) -> str:
    """Encontra senadores por nome, UF, partido ou legislatura.

    Devolve o `codigo` usado nas demais ferramentas `senado_*`.
    """
    sigla_uf = validar_uf(uf) if uf else None
    if legislatura:
        lista = await senado().lista_senadores_legislatura(legislatura, somente_exercicio=False)
    else:
        lista = await senado().lista_senadores_atuais()
    senadores = [_resumo_senador(p) for p in lista]
    if nome:
        alvo = normalizar(nome)
        senadores = [s for s in senadores if alvo in normalizar(s["nome"]) or alvo in normalizar(s["nome_completo"])]
    if sigla_uf:
        senadores = [s for s in senadores if (s["uf"] or "").upper() == sigla_uf]
    if partido:
        senadores = [s for s in senadores if (s["partido"] or "").upper() == partido.upper()]
    senadores.sort(key=lambda s: normalizar(s["nome"]))
    return resposta(recorte(senadores, limite, total=len(senadores)))


SecaoSenador = Literal[
    "mandatos",
    "comissoes",
    "cargos",
    "filiacoes",
    "liderancas",
    "licencas",
    "profissao",
    "historico_academico",
    "autorias",
    "relatorias",
    "votacoes",
]


def _formatar_secao(secao: str, itens: list[dict], limite: int):
    if secao == "mandatos":
        return [
            {
                "uf": m.get("UfParlamentar"),
                "participacao": m.get("DescricaoParticipacao"),
                "legislaturas": [
                    pegar(m, "PrimeiraLegislaturaDoMandato", "NumeroLegislatura"),
                    pegar(m, "SegundaLegislaturaDoMandato", "NumeroLegislatura"),
                ],
                "inicio": pegar(m, "PrimeiraLegislaturaDoMandato", "DataInicio"),
                "fim": pegar(m, "SegundaLegislaturaDoMandato", "DataFim"),
                "suplentes": [s.get("NomeParlamentar") for s in como_lista(pegar(m, "Suplentes", "Suplente"))],
            }
            for m in itens
        ]
    if secao in ("comissoes", "cargos"):
        agora = hoje().isoformat()
        atuais = [c for c in itens if not c.get("DataFim") or c["DataFim"][:10] >= agora]
        return [
            {
                "sigla": pegar(c, "IdentificacaoComissao", "SiglaComissao"),
                "nome": pegar(c, "IdentificacaoComissao", "NomeComissao"),
                "casa": pegar(c, "IdentificacaoComissao", "SiglaCasaComissao"),
                "participacao": c.get("DescricaoParticipacao") or c.get("DescricaoCargo"),
                "inicio": c.get("DataInicio"),
            }
            for c in atuais
        ] or "Nenhuma participação vigente."
    if secao == "filiacoes":
        return [
            {
                "partido": pegar(f, "Partido", "SiglaPartido"),
                "filiacao": f.get("DataFiliacao"),
                "desfiliacao": f.get("DataDesfiliacao"),
            }
            for f in itens
        ]
    if secao == "liderancas":
        return [
            {
                "tipo": item.get("DescricaoTipoLideranca"),
                "unidade": item.get("UnidadeLideranca"),
                "partido": pegar(item, "Partido", "SiglaPartido"),
                "casa": item.get("SiglaCasaLideranca"),
                "designacao": item.get("DataDesignacao"),
            }
            for item in itens
        ]
    if secao == "licencas":
        ordenadas = sorted(itens, key=lambda x: x.get("DataInicio") or "", reverse=True)
        return recorte(
            [
                {"tipo": x.get("DescricaoTipoAfastamento"), "inicio": x.get("DataInicio"), "fim": x.get("DataFim")}
                for x in ordenadas
            ],
            limite,
            total=len(ordenadas),
        )
    if secao in ("profissao", "historico_academico"):
        return itens
    if secao in ("autorias", "relatorias"):
        ordenadas = sorted(
            itens, key=lambda x: pegar(x, "Materia", "Data") or x.get("DataDesignacao") or "", reverse=True
        )
        return recorte(
            [
                {
                    "materia": _materia(x.get("Materia")),
                    "codigo_materia": pegar(x, "Materia", "Codigo"),
                    "ementa": encurtar(pegar(x, "Materia", "Ementa"), 300),
                    "data": pegar(x, "Materia", "Data") or x.get("DataDesignacao"),
                    "autor_principal": (x.get("IndicadorAutorPrincipal") == "Sim") if secao == "autorias" else None,
                    "comissao": pegar(x, "Comissao", "Sigla") if secao == "relatorias" else None,
                    "tipo_relator": x.get("DescricaoTipoRelator"),
                }
                for x in ordenadas
            ],
            limite,
            total=len(ordenadas),
        )
    if secao == "votacoes":
        ordenadas = sorted(itens, key=lambda v: pegar(v, "SessaoPlenaria", "DataSessao") or "", reverse=True)
        return recorte(
            [
                {
                    "data": pegar(v, "SessaoPlenaria", "DataSessao"),
                    "materia": _materia(v.get("Materia")),
                    "votacao": encurtar(v.get("DescricaoVotacao"), 300),
                    "resultado": v.get("DescricaoResultado"),
                    "voto": v.get("SiglaDescricaoVoto"),
                }
                for v in ordenadas
            ],
            limite,
            total=len(ordenadas),
        )
    return itens


_BUSCA_SECAO = {
    "mandatos": "get_senador_mandatos",
    "comissoes": "get_senador_comissoes",
    "cargos": "get_senador_cargos",
    "filiacoes": "get_senador_filiacoes",
    "liderancas": "get_senador_liderancas",
    "licencas": "get_senador_licencas",
    "profissao": "get_senador_profissao",
    "historico_academico": "get_senador_historico_academico",
    "autorias": "get_autorias_senador",
    "relatorias": "get_senador_relatorias",
    "votacoes": "get_senador_votacoes",
}


@ferramenta("Perfil de senador", peso=lambda a: 3 if len(a.get("secoes") or []) >= 3 else 1)
async def senado_senador(
    codigo: CodigoSenador,
    secoes: Annotated[
        list[SecaoSenador] | None,
        Field(
            description="Dados extras. 'comissoes' e 'cargos' trazem só o que está vigente; "
            "'autorias', 'relatorias' e 'votacoes' vêm da mais recente para a mais antiga."
        ),
    ] = None,
    limite: Annotated[int, Field(ge=1, le=100, description="Máximo de itens nas seções longas.")] = 20,
) -> str:
    """Perfil de um senador: partido, UF, contatos e, se pedido, mandatos, comissões, autorias e votos."""
    secoes = list(dict.fromkeys(secoes or []))
    cliente = senado()
    detalhe, *extras = await juntar(
        cliente.get_senador_detalhe(codigo),
        *(getattr(cliente, _BUSCA_SECAO[s])(codigo) for s in secoes),
    )
    if not detalhe:
        raise ToolError(f"Senador {codigo} não encontrado. Use senado_buscar_senadores para achar o código.")
    basicos = detalhe.get("DadosBasicosParlamentar") or {}
    dados: dict = {
        **_resumo_senador(detalhe),
        "data_nascimento": basicos.get("DataNascimento"),
        "naturalidade": ", ".join(filter(None, [basicos.get("Naturalidade"), basicos.get("UfNaturalidade")])),
        "gabinete": basicos.get("EnderecoParlamentar"),
        "telefones": [t.get("NumeroTelefone") for t in como_lista(pegar(detalhe, "Telefones", "Telefone"))],
        "pagina": PAGINA_SENADOR.format(codigo),
    }
    for secao, itens in zip(secoes, extras, strict=True):
        dados[secao] = _formatar_secao(secao, itens, limite)
    return resposta(dados)


@ferramenta("Discursos de senador")
async def senado_discursos(
    codigo_senador: CodigoSenador,
    data_inicio: DataOpcional = None,
    data_fim: DataOpcional = None,
    limite: Limite = 15,
) -> str:
    """Pronunciamentos de um senador no período, com resumo e indexação. Padrão: últimos 90 dias.

    Cada item traz o `codigo` do pronunciamento. A íntegra fica em
    `senado_discurso_texto`.
    """
    inicio, fim = periodo(data_inicio, data_fim, dias_padrao=90, max_dias=366)
    itens = await senado().get_discursos_senador(codigo_senador, inicio, fim)
    itens.sort(key=lambda d: d.get("DataPronunciamento") or "", reverse=True)
    dados = [
        {
            "codigo": d.get("CodigoPronunciamento"),
            "data": d.get("DataPronunciamento"),
            "tipo": _texto(d.get("TipoUsoPalavra")),
            "resumo": d.get("TextoResumo"),
            "indexacao": encurtar(d.get("Indexacao"), 400),
            "sessao": pegar(d, "SessaoPlenaria", "NomeCasaSessao") or pegar(d, "SessaoPlenaria", "SiglaCasaSessao"),
            "texto": d.get("UrlTexto"),
        }
        for d in itens
    ]
    return resposta({"periodo": [inicio, fim], **recorte(dados, limite, total=len(dados))})


@ferramenta("Íntegra de discurso do Senado")
async def senado_discurso_texto(
    codigo_pronunciamento: Annotated[
        str, Field(pattern=r"^\d{1,10}$", description="Código do pronunciamento (devolvido por senado_discursos).")
    ],
    max_caracteres: Annotated[
        int, Field(ge=500, le=50_000, description="Tamanho máximo do texto devolvido, em caracteres.")
    ] = 20_000,
) -> str:
    """Texto integral de um pronunciamento no Senado, como publicado no Diário."""
    http = await senado()._get_client()
    r = await http.get(f"/discurso/texto-integral/{codigo_pronunciamento}", headers={"Accept": "text/plain"})
    if r.status_code == 404:
        raise ToolError(f"Pronunciamento {codigo_pronunciamento} não encontrado.")
    r.raise_for_status()
    texto = r.text.strip()
    return resposta(
        {
            "codigo": codigo_pronunciamento,
            "caracteres": len(texto),
            "texto": encurtar(texto, max_caracteres),
        }
    )


# ---------------------------------------------------------------- matérias


def _resumo_processo(p: dict) -> dict:
    return {
        "id": p.get("id"),
        "codigo_materia": p.get("codigoMateria"),
        "identificacao": p.get("identificacao"),
        "apelido": p.get("apelido"),
        "ementa": encurtar(p.get("ementa"), 500),
        "autoria": p.get("autoria"),
        "casa_identificadora": p.get("casaIdentificadora"),
        "apresentacao": p.get("dataApresentacao"),
        "tramitando": p.get("tramitando"),
        "ultima_situacao": p.get("dataSituacaoAtual"),
        "deliberacao": p.get("siglaTipoDeliberacao"),
    }


MAX_ANOS_PESQUISA = 10
CONSULTAS_EM_PARALELO = 3


def _peso_pesquisa(a: dict) -> int:
    """Peso 5 quando a pesquisa precisa de mais de dois períodos de um ano."""
    if a.get("sigla") and not any(
        a.get(c) for c in ("numero", "ano", "termo", "autor", "apresentada_desde", "apresentada_ate")
    ):
        return 5  # só a sigla: o acervo inteiro do tipo
    desde = a.get("apresentada_desde")
    if not desde or any(a.get(c) for c in ("sigla", "numero", "ano", "tramitando")):
        return 1
    try:
        inicio = date.fromisoformat(str(desde))
        fim = date.fromisoformat(str(a["apresentada_ate"])) if a.get("apresentada_ate") else hoje()
    except ValueError:
        return 1
    return 5 if len(_janelas(inicio, fim)) > 2 else 1


def _janelas(inicio: date, fim: date) -> list[tuple[date, date]]:
    """Divide um período em trechos de até um ano, o máximo que a API aceita por consulta."""
    trechos = []
    while inicio <= fim:
        ultimo = min(inicio + timedelta(days=364), fim)
        trechos.append((inicio, ultimo))
        inicio = ultimo + timedelta(days=1)
    return trechos


def _periodos_da_pesquisa(
    desde: date | None, ate: date | None, tramitando: bool | None, filtro_amplo: bool
) -> tuple[list[tuple[date | None, date | None]], str | None]:
    """Consultas necessárias para cobrir o período pedido e o alerta de cobertura, se houver.

    Sem sigla, número, ano ou ``tramitando=S`` (``filtro_amplo``), a API do
    Senado recusa períodos acima de um ano, corta em um ano quando só há uma das
    datas e, sem data nenhuma, devolve só o que está em tramitação.
    """
    if desde and ate and desde > ate:
        raise ToolError("A data inicial é posterior à data final.")
    if filtro_amplo:
        return [(desde, ate)], None
    if not desde and not ate:
        if tramitando is False:
            raise ToolError("Para buscar matérias encerradas, informe também sigla, ano ou data de apresentação.")
        return [(None, None)], (
            "Só matérias em tramitação. Para incluir as encerradas, informe sigla, ano ou data de apresentação."
        )
    cobertura = None
    if not desde:
        desde = ate - timedelta(days=364)
        cobertura = f"Só matérias apresentadas de {desde} a {ate}. Informe 'apresentada_desde' para ir mais longe."
    ate = ate or hoje()
    if desde > ate:
        raise ToolError("A data inicial está no futuro.")
    trechos = _janelas(desde, ate)
    if len(trechos) > MAX_ANOS_PESQUISA:
        raise ToolError(
            f"Período longo demais: use no máximo {MAX_ANOS_PESQUISA} anos por consulta ou informe também a sigla."
        )
    return trechos, cobertura


@ferramenta("Pesquisar matérias no Senado", peso=_peso_pesquisa)
async def senado_pesquisar_materias(
    sigla: Annotated[str | None, Field(max_length=200, description="Tipo: PL, PEC, PLP, MPV, PDL, REQ...")] = None,
    numero: Annotated[int | None, Field(ge=1, le=2_000_000_000, description="Número da matéria.")] = None,
    ano: Annotated[int | None, Field(description="Ano.")] = None,
    termo: Annotated[str | None, Field(max_length=200, description="Palavras na ementa ou na indexação.")] = None,
    autor: Annotated[str | None, Field(max_length=200, description="Nome do autor.")] = None,
    tramitando: Annotated[
        bool | None, Field(description="true = só em tramitação; false = só encerradas; vazio = todas.")
    ] = None,
    apresentada_desde: DataOpcional = None,
    apresentada_ate: DataOpcional = None,
    limite: Limite = 20,
) -> str:
    """Pesquisa projetos e outras matérias no Senado. Exige ao menos um filtro.

    Só com termo ou autor, o Senado devolve apenas o que está em tramitação.
    Com sigla, ano ou data, inclui as encerradas. `cobertura`
    avisa quando o resultado é parcial. Devolve o `id` do processo para
    `senado_materia`.
    """
    if not any([sigla, numero, ano, termo, autor, apresentada_desde, apresentada_ate]):
        raise ToolError("Informe ao menos um filtro: sigla, número, ano, termo, autor ou data de apresentação.")
    periodos, cobertura = _periodos_da_pesquisa(
        apresentada_desde, apresentada_ate, tramitando, filtro_amplo=bool(sigla or numero or ano or tramitando)
    )

    async def consultar(desde: date | None, ate: date | None) -> list[dict]:
        return await senado().pesquisar_processos(
            sigla=sigla.upper() if sigla else None,
            numero=str(numero) if numero else None,
            ano=ano,
            tramitando=tramitando,
            autor=autor,
            assunto=termo,
            # A API exige AAAA-MM-DD. O senado-federal 1.1.0 documenta AAAAMMDD, que dá erro 400.
            data_inicio_apresentacao=desde.isoformat() if desde else None,
            data_fim_apresentacao=ate.isoformat() if ate else None,
        )

    itens: list[dict] = []
    for i in range(0, len(periodos), CONSULTAS_EM_PARALELO):
        grupo = await juntar(*(consultar(d, a) for d, a in periodos[i : i + CONSULTAS_EM_PARALELO]))
        for parte in grupo:
            itens += parte
    itens.sort(key=lambda p: p.get("dataApresentacao") or "", reverse=True)
    return resposta({"cobertura": cobertura, **recorte([_resumo_processo(p) for p in itens], limite, total=len(itens))})


async def _localizar_processo(
    id_processo: int | None, codigo_materia: int | None, sigla: str | None, numero: int | None, ano: int | None
) -> dict:
    cliente = senado()
    if id_processo:
        return await cliente.get_processo(str(id_processo))
    if codigo_materia:
        achados = await cliente._get("/processo", {"codigoMateria": str(codigo_materia)})
    elif sigla and numero and ano:
        achados = await cliente.pesquisar_processos(sigla=sigla.upper(), numero=str(numero), ano=ano, tramitando=None)
        exatos = [
            p
            for p in achados
            if p.get("sigla", sigla).upper() == sigla.upper()
            and str(p.get("numero", numero)).lstrip("0") == str(numero)
        ]
        achados = exatos or achados
    else:
        raise ToolError("Informe id_processo, codigo_materia ou sigla + numero + ano.")
    if not achados:
        raise ToolError(
            "Matéria não encontrada no Senado. Confira sigla, número e ano, ou use senado_pesquisar_materias."
        )
    return await cliente.get_processo(str(achados[0]["id"]))


def _informes(processo: dict) -> list[dict]:
    eventos = []
    for autuacao in como_lista(processo.get("autuacoes")):
        for informe in como_lista(autuacao.get("informesLegislativos")):
            eventos.append(
                {
                    "data": informe.get("data"),
                    "local": pegar(informe, "colegiado", "sigla") or pegar(informe, "enteAdministrativo", "sigla"),
                    "descricao": encurtar(informe.get("descricao"), 600),
                }
            )
    eventos.sort(key=lambda e: e["data"] or "", reverse=True)
    return eventos


def _resumo_detalhe_processo(p: dict) -> dict:
    documento = p.get("documento") or {}
    return {
        "id": p.get("id"),
        "codigo_materia": p.get("codigoMateria"),
        "identificacao": p.get("identificacao"),
        "apelido": p.get("apelido"),
        "objetivo": p.get("objetivo"),
        "ementa": pegar(p, "conteudo", "ementa"),
        "autoria": documento.get("resumoAutoria"),
        "apresentacao": documento.get("dataApresentacao"),
        "casa_iniciadora": p.get("siglaCasaIniciadora"),
        "casa_identificadora": p.get("casaIdentificadora"),
        "tramitando": p.get("tramitando"),
        "situacao": p.get("situacaoAtual") or p.get("siglaSituacaoAtual"),
        "data_situacao": p.get("dataSituacaoAtual"),
        "deliberacao": p.get("deliberacao"),
        "norma_gerada": p.get("normaGerada"),
        "assuntos": [c.get("descricao") for c in como_lista(p.get("classificacoes"))],
        "outros_numeros": [
            {
                "casa": o.get("casaIdentificadora") or o.get("enteIdentificador"),
                "identificacao": f"{o.get('sigla')} {o.get('numero')}/{o.get('ano')}",
            }
            for o in como_lista(p.get("outrosNumeros"))
        ],
        "texto": documento.get("url"),
        "pagina": PAGINA_MATERIA.format(p.get("codigoMateria")) if p.get("codigoMateria") else None,
    }


@ferramenta("Detalhe e tramitação de matéria do Senado")
async def senado_materia(
    id_processo: Annotated[
        int | None,
        Field(ge=1, le=2_000_000_000, description="ID do processo (devolvido por senado_pesquisar_materias)."),
    ] = None,
    codigo_materia: Annotated[
        int | None, Field(ge=1, le=2_000_000_000, description="Código da matéria, o número da página do Senado.")
    ] = None,
    sigla: Annotated[
        str | None, Field(max_length=200, description="Tipo, se for buscar por identificação. Ex.: 'PL'.")
    ] = None,
    numero: Annotated[int | None, Field(ge=1, le=2_000_000_000, description="Número, junto com sigla e ano.")] = None,
    ano: Annotated[int | None, Field(description="Ano, junto com sigla e número.")] = None,
    max_eventos: Annotated[int, Field(ge=1, le=100, description="Quantos passos recentes da tramitação listar.")] = 15,
) -> str:
    """Situação, ementa, autoria, outros números (como o da Câmara) e últimos passos de uma matéria no Senado."""
    processo = await _localizar_processo(id_processo, codigo_materia, sigla, numero, ano)
    dados = _resumo_detalhe_processo(processo)
    eventos = _informes(processo)
    dados["tramitacao"] = recorte(eventos, max_eventos, total=len(eventos))
    return resposta(dados)


# ---------------------------------------------------------------- votações e agenda


_RESULTADOS = {"A": "Aprovado", "R": "Rejeitado"}


@ferramenta("Votações do Plenário do Senado")
async def senado_votacoes(
    data_inicio: DataOpcional = None,
    data_fim: DataOpcional = None,
    incluir_votos: Annotated[bool, Field(description="Lista o voto de cada senador em cada votação.")] = False,
    limite: Limite = 30,
) -> str:
    """Votações do Plenário do Senado no período, com placar. Padrão: últimos 7 dias."""
    inicio, fim = periodo(data_inicio, data_fim, dias_padrao=7, max_dias=90)
    itens = await senado().get_votacoes_periodo(inicio, fim)
    itens.sort(key=lambda v: (v.get("DataSessao") or "", v.get("HoraInicio") or ""), reverse=True)
    dados = []
    for v in itens:
        votos = como_lista(pegar(v, "Votos", "VotoParlamentar"))
        votacao = {
            "codigo_sessao": v.get("CodigoSessao"),
            "data": v.get("DataSessao"),
            "hora": v.get("HoraInicio"),
            "materia": v.get("DescricaoIdentificacaoMateria")
            or " ".join(filter(None, [v.get("SiglaMateria"), v.get("NumeroMateria")])),
            "codigo_materia": v.get("CodigoMateria"),
            "descricao": encurtar(v.get("DescricaoVotacao"), 400),
            "resultado": _RESULTADOS.get(v.get("Resultado"), v.get("Resultado")),
            "secreta": v.get("Secreta") == "S" or None,
            "placar": dict(Counter(x.get("Voto") for x in votos).most_common()) if votos else None,
        }
        if incluir_votos and votos:
            votacao["votos"] = [
                {
                    "nome": x.get("NomeParlamentar"),
                    "partido": x.get("SiglaPartido"),
                    "uf": x.get("SiglaUF"),
                    "voto": x.get("Voto"),
                }
                for x in votos
            ]
        dados.append(votacao)
    return resposta({"periodo": [inicio, fim], **recorte(dados, limite, total=len(dados))})


async def _agenda_plenario(inicio: date, fim: date) -> list[dict]:
    meses = sorted({(d.year, d.month) for d in (inicio + timedelta(days=i) for i in range((fim - inicio).days + 1))})
    respostas = await juntar(*(senado()._get(f"/plenario/agenda/mes/{a}{m:02d}01.json") for a, m in meses))
    sessoes = []
    for bruto in respostas:
        for s in como_lista(pegar(bruto, "AgendaPlenario", "Sessoes", "Sessao")):
            dia = (s.get("Data") or "")[:10]
            if inicio.isoformat() <= dia <= fim.isoformat():
                sessoes.append(
                    {
                        "data": dia,
                        "hora": s.get("Hora"),
                        "tipo": s.get("TipoSessao"),
                        "situacao": s.get("SituacaoSessao"),
                        "codigo_sessao": s.get("CodigoSessao"),
                        "comunicado": encurtar(s.get("Comunicado"), 300),
                        "materias": [
                            {
                                "materia": m.get("DescricaoIdentificacaoMateria"),
                                "codigo_materia": m.get("CodigoMateria"),
                                "ementa": encurtar(m.get("Ementa"), 250),
                            }
                            for m in como_lista(pegar(s, "Materias", "Materia"))
                        ],
                    }
                )
    sessoes.sort(key=lambda s: (s["data"], s["hora"] or ""))
    return sessoes


async def _agenda_comissoes(inicio: date, fim: date) -> list[dict]:
    bruto = await senado().get_agenda_comissao_periodo(inicio, fim)
    reunioes = []
    for r in como_lista(pegar(bruto, "AgendaReuniao", "reunioes", "reuniao")):
        reunioes.append(
            {
                "codigo": r.get("codigo"),
                "inicio": r.get("dataInicio"),
                "comissao": pegar(r, "colegiadoCriador", "sigla"),
                "titulo": r.get("titulo"),
                "tipo": pegar(r, "tipo", "descricao"),
                "situacao": r.get("situacao"),
                "local": pegar(r, "localReuniao", "descricao"),
                "descricao": encurtar(r.get("descricao"), 300),
            }
        )
    reunioes.sort(key=lambda r: r["inicio"] or "")
    return reunioes


@ferramenta("Agenda do Senado")
async def senado_agenda(
    data_inicio: DataOpcional = None,
    data_fim: DataOpcional = None,
    tipo: Annotated[
        Literal["plenario", "comissoes", "ambos"],
        Field(description="Sessões do Plenário, reuniões de comissão ou ambos."),
    ] = "ambos",
    limite: Limite = 60,
) -> str:
    """Sessões do Plenário (com as matérias em pauta) e reuniões de comissão. Padrão: hoje e os próximos 6 dias."""
    inicio, fim = periodo(data_inicio, data_fim, dias_padrao=6, max_dias=31, para_frente=True)
    dados: dict = {"periodo": [inicio, fim]}
    tarefas = {}
    if tipo in ("plenario", "ambos"):
        tarefas["plenario"] = _agenda_plenario(inicio, fim)
    if tipo in ("comissoes", "ambos"):
        tarefas["comissoes"] = _agenda_comissoes(inicio, fim)
    resultados = await juntar(*tarefas.values())
    for chave, itens in zip(tarefas, resultados, strict=True):
        dados[chave] = recorte(itens, limite, total=len(itens))
    return resposta(dados)


# ---------------------------------------------------------------- comissões


async def _comissoes(tipo: str) -> list[dict]:
    chave = ("comissoes", tipo)
    if (salvo := em_cache(chave)) is not None:
        return salvo
    bruto = await senado()._get(f"/comissao/lista/{tipo}.json")
    lista = [
        {
            "codigo": c.get("CodigoColegiado"),
            "sigla": c.get("SiglaColegiado"),
            "nome": c.get("NomeColegiado"),
            "tipo": pegar(c, "tipocolegiado", "DescricaoTipoColegiado") or tipo,
        }
        for c in coletar(bruto, "CodigoColegiado")
    ]
    return guardar(chave, lista)


@ferramenta("Comissões do Senado")
async def senado_comissoes(
    tipo: Annotated[
        Literal["permanente", "temporaria", "cpi"], Field(description="Permanentes, temporárias ou CPIs.")
    ] = "permanente",
    termo: Annotated[str | None, Field(max_length=200, description="Filtra por parte do nome ou da sigla.")] = None,
) -> str:
    """Lista comissões do Senado com o `codigo` usado em `senado_comissao`."""
    lista = await _comissoes(tipo)
    if termo:
        alvo = normalizar(termo)
        lista = [c for c in lista if alvo in normalizar(c["nome"]) or alvo in normalizar(c["sigla"])]
    return resposta({"tipo": tipo, "total": len(lista), "itens": lista})


@ferramenta("Detalhe e membros de comissão do Senado")
async def senado_comissao(
    codigo: Annotated[
        int | None, Field(ge=1, le=2_000_000_000, description="Código da comissão (devolvido por senado_comissoes).")
    ] = None,
    sigla: Annotated[
        str | None, Field(max_length=200, description="Sigla, se não souber o código. Ex.: 'CAE'.")
    ] = None,
    incluir_membros: Annotated[bool, Field(description="Inclui titulares e suplentes da comissão.")] = True,
) -> str:
    """Detalhe de uma comissão do Senado, cargos (presidente, vice) e membros titulares e suplentes."""
    if not codigo:
        if not sigla:
            raise ToolError("Informe o código ou a sigla da comissão.")
        listas = await juntar(*(_comissoes(t) for t in ("permanente", "temporaria", "cpi")))
        achadas = [c for lista in listas for c in lista if (c["sigla"] or "").upper() == sigla.upper()]
        if not achadas:
            raise ToolError(f"Comissão '{sigla}' não encontrada. Use senado_comissoes para ver as siglas.")
        codigo = int(achadas[0]["codigo"])
    bruto = await senado().get_comissao_detalhe(str(codigo))
    colegiados = como_lista(pegar(bruto, "ComissoesCongressoNacional", "Colegiados", "Colegiado")) or coletar(
        bruto, "SiglaColegiado"
    )
    if not colegiados:
        raise ToolError(f"Comissão {codigo} não encontrada.")
    c = colegiados[0]
    dados: dict = {
        "codigo": codigo,
        "sigla": c.get("SiglaColegiado"),
        "nome": c.get("NomeColegiado"),
        "tipo": pegar(c, "TipoColegiado", "TipoColegiado"),
        "inicio": c.get("DataInicio"),
        "cargos": [
            {"cargo": x.get("TipoCargo"), "nome": x.get("NomeParlamentar"), "bancada": x.get("Bancada")}
            for x in coletar(c.get("Cargos"), "NomeParlamentar")
        ],
    }
    if incluir_membros:
        dados["membros"] = [
            {
                "codigo": m.get("CodigoParlamentar"),
                "nome": m.get("NomeParlamentar"),
                "partido": m.get("Partido"),
                "bloco": m.get("ProprietarioVaga"),
                "uf": m.get("SiglaUf"),
                "vaga": m.get("TipoVaga"),
            }
            for m in coletar(c.get("MembrosBlocoSF"), "NomeParlamentar")
        ]
    return resposta(dados)


# ---------------------------------------------------------------- transparência


async def _ceap(ano: int) -> list[dict]:
    return await ceap_em_cache(ano, lambda: senado_adm().get_ceap(ano))


@ferramenta("Despesas de senadores (CEAP)", peso=5)
async def senado_ceap(
    nome_senador: Annotated[
        str | None,
        Field(max_length=200, description="Parte do nome do senador. Sem ele, devolve o total de cada senador no ano."),
    ] = None,
    ano: Annotated[int | None, Field(ge=2008, le=2100, description="Ano. Padrão: ano atual.")] = None,
    maiores: Annotated[int, Field(ge=0, le=50, description="Quantas despesas individuais mais altas listar.")] = 10,
) -> str:
    """Gastos da cota parlamentar (CEAP) no Senado: de um senador ou o total de cada um no ano.

    Valores reembolsados em reais. CPF de fornecedor pessoa física e o detalhamento
    (que pode citar servidores) são omitidos.
    """
    ano = ano or hoje().year
    if ano > hoje().year:
        raise ToolError(f"O ano {ano} ainda não tem despesas.")
    todos = await _ceap(ano)
    if not nome_senador:
        ranking = somar_por(todos, "nomeSenador", "valorReembolsado")
        return resposta(
            {
                "ano": ano,
                "total_geral": round(sum(numero(d.get("valorReembolsado")) for d in todos), 2),
                "senadores": len(ranking),
                "ranking": ranking,
                "fonte": "Senado Federal, Dados Abertos administrativos",
            }
        )
    alvo = normalizar(nome_senador)
    itens = [d for d in todos if alvo in normalizar(d.get("nomeSenador"))]
    nomes = sorted({d.get("nomeSenador") for d in itens})
    if not itens:
        raise ToolError(f"Nenhuma despesa de '{nome_senador}' em {ano}. Confira o nome ou o ano.")
    if len(nomes) > 1:
        raise ToolError(
            f"O nome '{nome_senador}' corresponde a mais de um senador: {', '.join(nomes)}. Seja mais específico."
        )
    mais_altas = sorted(itens, key=lambda d: numero(d.get("valorReembolsado")), reverse=True)[:maiores]
    return resposta(
        {
            "senador": nomes[0],
            "ano": ano,
            "documentos": len(itens),
            "total_reembolsado": round(sum(numero(d.get("valorReembolsado")) for d in itens), 2),
            "por_tipo": somar_por(itens, "tipoDespesa", "valorReembolsado"),
            "por_mes": {
                str(m).zfill(2): round(sum(numero(d.get("valorReembolsado")) for d in itens if d.get("mes") == m), 2)
                for m in sorted({d.get("mes") for d in itens if d.get("mes")})
            },
            "principais_fornecedores": somar_por(itens, "fornecedor", "valorReembolsado", limite=10),
            "maiores_despesas": [
                {
                    "data": d.get("data"),
                    "tipo": d.get("tipoDespesa"),
                    "fornecedor": d.get("fornecedor"),
                    "cnpj": documento_empresa(d.get("cpfCnpj")),
                    "valor": numero(d.get("valorReembolsado")),
                }
                for d in mais_altas
            ],
            "fonte": "Senado Federal, Dados Abertos administrativos",
        }
    )


@ferramenta("Contratos do Senado", peso=5)
async def senado_contratos(
    fornecedor: Annotated[str | None, Field(max_length=200, description="Parte do nome da empresa.")] = None,
    cnpj: Annotated[
        str | None, Field(max_length=200, description="CNPJ com pontuação. Ex.: '00.000.000/0001-00'.")
    ] = None,
    ano: Annotated[int | None, Field(description="Ano do contrato.")] = None,
    objeto: Annotated[
        str | None, Field(max_length=200, description="Palavra no objeto do contrato. Ex.: 'limpeza'.")
    ] = None,
    limite: Limite = 20,
) -> str:
    """Contratos, convênios e atas do Senado Federal, do mais recente ao mais antigo."""
    if not any([fornecedor, cnpj, ano, objeto]):
        raise ToolError("Informe ao menos um filtro: fornecedor, cnpj, ano ou objeto.")
    try:
        itens = await senado_adm().get_contratos(fornecedor=fornecedor, cnpj=cnpj, ano=ano, objeto=objeto)
    except SenadoNotFoundError:
        itens = []  # a API administrativa responde 404 quando nada casa com o filtro
    itens.sort(key=lambda c: c.get("data_assinatura") or "", reverse=True)
    dados = [
        {
            "numero": c.get("numero_formatado") or c.get("numero"),
            "especie": pegar(c, "sub_especie", "nome"),
            "objeto": encurtar(c.get("objeto"), 400),
            "empresa": pegar(c, "empresa", "nome"),
            "cnpj": documento_empresa(pegar(c, "empresa", "cpf_cnpj")),
            "modalidade": pegar(c, "licitacao", "modalidade"),
            "assinatura": c.get("data_assinatura"),
            "vigencia": [c.get("data_inicio_vigencia"), c.get("data_fim_vigencia")],
            "processo": c.get("processo_principal"),
        }
        for c in itens
    ]
    return resposta(recorte(dados, limite, total=len(dados)))
