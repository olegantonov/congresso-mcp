"""Funções que deixam as respostas das APIs curtas e previsíveis para o modelo."""

import json
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError

MAX_CARACTERES = 60_000
"""Teto de tamanho de uma resposta. Acima disso o texto é cortado com aviso."""

_BRASILIA = timezone(timedelta(hours=-3))  # sem horário de verão desde 2019

_CHAVES_DESCARTADAS = {
    "cpf",
    "urlFoto",
    "UrlFotoParlamentar",
    "Foto",
    "noNamespaceSchemaLocation",
    "Metadados",
}


def hoje() -> date:
    """Data atual em Brasília."""
    return datetime.now(_BRASILIA).date()


def periodo(
    inicio: date | None,
    fim: date | None,
    *,
    dias_padrao: int,
    max_dias: int,
    para_frente: bool = False,
) -> tuple[date, date]:
    """Completa e valida um intervalo de datas.

    Sem datas, usa os últimos ``dias_padrao`` dias (ou os próximos, se
    ``para_frente``). Recusa intervalos invertidos ou longos demais.
    """
    if inicio is None and fim is None:
        if para_frente:
            inicio = hoje()
            fim = inicio + timedelta(days=dias_padrao)
        else:
            fim = hoje()
            inicio = fim - timedelta(days=dias_padrao)
    elif inicio is None:
        inicio = fim - timedelta(days=dias_padrao)
    elif fim is None:
        fim = inicio + timedelta(days=dias_padrao)
    if inicio > fim:
        raise ToolError("A data inicial é posterior à data final.")
    if (fim - inicio).days > max_dias:
        raise ToolError(f"Período longo demais: use no máximo {max_dias} dias por consulta.")
    return inicio, fim


UFS = frozenset(
    "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()  # noqa: SIM905
)


def validar_uf(uf: str) -> str:
    """Sigla de UF em maiúsculas; sigla desconhecida vira erro em vez de lista vazia."""
    sigla = uf.strip().upper()
    if sigla not in UFS:
        raise ToolError(f"UF '{uf}' inválida. Use a sigla de duas letras, por exemplo SP, RS ou DF.")
    return sigla


def normalizar(texto: str | None) -> str:
    """Texto em minúsculas e sem acentos, para comparar nomes."""
    if not texto:
        return ""
    decomposto = unicodedata.normalize("NFKD", texto)
    return " ".join("".join(c for c in decomposto if not unicodedata.combining(c)).casefold().split())


def como_lista(valor: Any) -> list:
    """A API do Senado devolve um objeto quando a lista tem um só item."""
    if valor is None:
        return []
    if isinstance(valor, list):
        return valor
    return [valor]


def pegar(obj: Any, *caminho: str, padrao: Any = None) -> Any:
    """Lê um valor aninhado sem quebrar quando falta um nível."""
    atual = obj
    for chave in caminho:
        if not isinstance(atual, dict):
            return padrao
        atual = atual.get(chave)
        if atual is None:
            return padrao
    return atual


def coletar(obj: Any, chave: str) -> list[dict]:
    """Todos os dicionários aninhados que contêm ``chave``, na ordem em que aparecem."""
    encontrados: list[dict] = []

    def visitar(no: Any) -> None:
        if isinstance(no, dict):
            if chave in no:
                encontrados.append(no)
                return
            for valor in no.values():
                visitar(valor)
        elif isinstance(no, list):
            for item in no:
                visitar(item)

    visitar(obj)
    return encontrados


def numero(valor: Any) -> float:
    """Converte valores monetários das APIs (número, texto ou vazio) em float."""
    if valor in (None, ""):
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return 0.0


def _cnpj_valido(digitos: str) -> bool:
    if len(set(digitos)) == 1:
        return False
    for tamanho, pesos in ((12, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)), (13, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))):
        resto = sum(int(d) * p for d, p in zip(digitos[:tamanho], pesos, strict=True)) % 11
        if int(digitos[tamanho]) != (0 if resto < 2 else 11 - resto):
            return False
    return True


def documento_empresa(valor: Any) -> str | None:
    """Mantém CNPJ e omite CPF de fornecedores pessoa física.

    Um CPF completado com zeros até 14 dígitos não passa: o dígito verificador do CNPJ precisa fechar.
    """
    digitos = "".join(c for c in str(valor or "") if c.isdigit())
    if len(digitos) != 14 or not _cnpj_valido(digitos):
        return None
    return f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:]}"


def somar_por(itens: Iterable[dict], chave: str, campo_valor: str, limite: int | None = None) -> list[dict]:
    """Agrupa itens por ``chave`` e soma ``campo_valor``, do maior para o menor."""
    totais: dict[str, float] = defaultdict(float)
    quantidades: dict[str, int] = defaultdict(int)
    for item in itens:
        nome = str(item.get(chave) or "Não informado").strip()
        totais[nome] += numero(item.get(campo_valor))
        quantidades[nome] += 1
    grupos = [
        {"nome": nome, "total": round(total, 2), "documentos": quantidades[nome]}
        for nome, total in sorted(totais.items(), key=lambda par: par[1], reverse=True)
    ]
    return grupos[:limite] if limite else grupos


def encurtar(texto: Any, maximo: int) -> str | None:
    if texto is None:
        return None
    texto = " ".join(str(texto).split())
    if len(texto) <= maximo:
        return texto
    return texto[: maximo - 1].rstrip() + "…"


def limpar(obj: Any) -> Any:
    """Remove valores vazios, links internos da API e campos sem uso para o modelo."""
    if isinstance(obj, dict):
        limpo = {}
        for chave, valor in obj.items():
            if isinstance(chave, str) and (chave in _CHAVES_DESCARTADAS or chave.startswith("uri")):
                continue
            valor = limpar(valor)
            if valor is None or valor == "" or valor == [] or valor == {}:
                continue
            limpo[chave] = valor
        return limpo
    if isinstance(obj, list):
        itens = (limpar(item) for item in obj)
        return [item for item in itens if not (item is None or item == "" or item == [] or item == {})]
    if isinstance(obj, str):
        return obj.strip()
    return obj


def recorte(itens: list, limite: int, total: int | None = None) -> dict:
    """Corta uma lista em ``limite`` itens e informa o que ficou de fora.

    Quando ``total`` não é conhecido, quem chama deve buscar ``limite + 1``
    itens: o item a mais indica que há outros resultados.
    """
    exibidos = itens[:limite]
    resultado: dict[str, Any] = {}
    if total is not None:
        resultado["total"] = total
    resultado["exibindo"] = len(exibidos)
    if total is not None and total > len(exibidos):
        resultado["aviso"] = (
            f"Mostrando {len(exibidos)} de {total}. Aumente 'limite' ou refine os filtros para ver o restante."
        )
    elif total is None and len(itens) > limite:
        resultado["aviso"] = "Há mais resultados. Aumente 'limite' ou refine os filtros."
    resultado["itens"] = exibidos
    return resultado


def resposta(dados: Any) -> str:
    """Serializa a resposta em JSON compacto, com teto de tamanho."""
    texto = json.dumps(limpar(dados), ensure_ascii=False, separators=(",", ":"), default=str)
    if len(texto) > MAX_CARACTERES:
        texto = (
            texto[:MAX_CARACTERES]
            + f"\n[Resposta cortada em {MAX_CARACTERES} caracteres. Use filtros, um período menor ou 'limite' menor.]"
        )
    return texto
