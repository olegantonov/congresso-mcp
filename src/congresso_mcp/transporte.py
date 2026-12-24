"""Transporte HTTP das três APIs oficiais: só HTTPS, só os hosts conhecidos, com teto e ritmo.

Fica abaixo do ``follow_redirects`` do httpx, então vale também para cada redirecionamento
e para links ``next`` de paginação. A mensagem de erro nunca traz a URL (ela pode ter a pesquisa).
"""

import asyncio
import time
import zlib

import httpx

HOSTS_OFICIAIS = frozenset({"dadosabertos.camara.leg.br", "legis.senado.leg.br", "adm.senado.gov.br"})


class DestinoBloqueado(httpx.TransportError):
    """Destino fora das APIs oficiais, ou fora de HTTPS."""


class RespostaGrande(httpx.TransportError):
    """Resposta acima do teto de bytes."""


def destino_permitido(url: httpx.URL) -> bool:
    return url.scheme == "https" and url.host in HOSTS_OFICIAIS and url.port in (None, 443) and not url.userinfo


class _Ritmo:
    """Conexões simultâneas e pedidos por segundo de uma API."""

    def __init__(self, conexoes: int, por_segundo: float) -> None:
        self.vagas = asyncio.Semaphore(conexoes)
        self.intervalo = 1 / por_segundo
        self.proximo = 0.0

    async def esperar_vez(self) -> None:
        agora = time.monotonic()
        meu = max(agora, self.proximo)
        self.proximo = meu + self.intervalo
        if meu > agora:
            await asyncio.sleep(meu - agora)


class _CorpoLimitado(httpx.AsyncByteStream):
    def __init__(self, origem: httpx.AsyncByteStream, maximo: int, gzip: bool, liberar) -> None:
        self._origem = origem
        self._maximo = maximo
        self._gzip = gzip
        self._liberar = liberar
        self._liberado = False

    async def __aiter__(self):
        descompactador = zlib.decompressobj(zlib.MAX_WBITS | 16) if self._gzip else None
        total = 0
        async for pedaco in self._origem:
            if descompactador is None:
                total += len(pedaco)
                if total > self._maximo:
                    raise RespostaGrande("resposta maior que o limite do servidor")
                yield pedaco
                continue
            dado = pedaco
            while dado:
                try:
                    saida = descompactador.decompress(dado, self._maximo - total + 1)
                except zlib.error:
                    raise httpx.DecodingError("resposta compactada inválida") from None
                total += len(saida)
                if total > self._maximo:
                    raise RespostaGrande("resposta maior que o limite do servidor")
                dado = descompactador.unconsumed_tail
                if saida:
                    yield saida

    async def aclose(self) -> None:
        try:
            await self._origem.aclose()
        finally:
            if not self._liberado:
                self._liberado = True
                self._liberar()


class TransporteOficial(httpx.AsyncBaseTransport):
    def __init__(
        self,
        maximo_bytes: int,
        conexoes: int,
        por_segundo: float,
        dentro: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._dentro = dentro or httpx.AsyncHTTPTransport()
        self._maximo = maximo_bytes
        self._conexoes = conexoes
        self._por_segundo = por_segundo
        self._ritmos: dict[str, _Ritmo] = {}

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if not destino_permitido(request.url):
            raise DestinoBloqueado("destino fora das APIs oficiais")
        ritmo = self._ritmos.setdefault(request.url.host, _Ritmo(self._conexoes, self._por_segundo))
        # Só gzip: assim o servidor conta os bytes depois de descompactar, sem aceitar outra codificação.
        request.headers["Accept-Encoding"] = "gzip"
        await ritmo.vagas.acquire()
        try:
            await ritmo.esperar_vez()
            resposta = await self._dentro.handle_async_request(request)
        except BaseException:
            ritmo.vagas.release()
            raise
        try:
            codificacao = resposta.headers.get("content-encoding", "identity").strip().lower()
            if codificacao not in ("identity", "gzip"):
                raise DestinoBloqueado("codificação de resposta não aceita")
            tamanho = resposta.headers.get("content-length", "")
            if tamanho.isdigit() and int(tamanho) > self._maximo and codificacao == "identity":
                raise RespostaGrande("resposta maior que o limite do servidor")
            cabecalhos = [
                (k, v) for k, v in resposta.headers.raw if k.lower() not in (b"content-encoding", b"content-length")
            ]
            corpo = _CorpoLimitado(resposta.stream, self._maximo, codificacao == "gzip", ritmo.vagas.release)
        except BaseException:
            try:
                await resposta.stream.aclose()
            finally:
                ritmo.vagas.release()
            raise
        return httpx.Response(
            resposta.status_code, headers=cabecalhos, stream=corpo, extensions=resposta.extensions, request=request
        )
