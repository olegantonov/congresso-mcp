"""Limites de uso do servidor: chamadas por minuto, concorrência, fila e prazo por chamada.

Os limites são globais (valem para todos os clientes juntos) e todos os padrões podem ser
trocados por variável de ambiente ``CONGRESSO_MCP_*``. O excesso vira erro de ferramenta
com mensagem em português, nunca resposta HTTP 403 ou 429.
"""

import asyncio
import math
import os
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, fields

from mcp.server.mcpserver.exceptions import ToolError


class ConfigInvalida(ValueError):
    """Variável de ambiente com valor que o servidor não aceita."""


PESO_PESADO = 5


def _numero(nome: str, padrao: float, minimo: float) -> float:
    bruto = os.environ.get(nome, "").strip()
    if not bruto:
        return padrao
    try:
        valor = float(bruto)
    except ValueError:
        raise ConfigInvalida(f"{nome}={bruto!r} não é um número.") from None
    if not math.isfinite(valor):
        raise ConfigInvalida(f"{nome}={bruto!r} precisa ser um número finito.")
    if valor < minimo:
        raise ConfigInvalida(f"{nome}={bruto!r} é menor que o mínimo aceito ({minimo:g}).")
    return valor


@dataclass(frozen=True)
class Config:
    chamadas_por_minuto: float = 120
    """Fichas devolvidas ao balde por minuto (só no modo HTTP)."""
    rajada: float = 40
    """Tamanho do balde de fichas."""
    simultaneas: int = 8
    """Ferramentas executando ao mesmo tempo (só no modo HTTP)."""
    pesadas: int = 2
    """Ferramentas de peso 5 ao mesmo tempo (só no modo HTTP)."""
    fila_segundos: float = 5
    """Espera máxima por vaga antes do erro (só no modo HTTP)."""
    prazo_segundos: float = 45
    """Prazo total de uma chamada de ferramenta, em qualquer transporte."""
    conexoes_api: int = 4
    """Conexões simultâneas por API oficial."""
    pedidos_por_segundo: float = 5
    """Pedidos por segundo a cada API oficial."""
    corpo_http: int = 128 * 1024
    """Maior corpo de pedido aceito no modo HTTP, em bytes."""
    resposta_api: int = 25 * 1024 * 1024
    """Maior resposta de uma API oficial, em bytes já descompactados."""
    anos_ceap: int = 3
    """Anos da CEAP do Senado guardados em cache."""

    @classmethod
    def do_ambiente(cls) -> "Config":
        padroes = cls()
        valores = {}
        for campo in fields(cls):
            padrao = getattr(padroes, campo.name)
            minimo = PESO_PESADO if campo.name == "rajada" else 1 if isinstance(padrao, int) else 0.001
            nome = f"CONGRESSO_MCP_{campo.name.upper()}"
            valor = _numero(nome, padrao, minimo)
            if isinstance(padrao, int) and valor != int(valor):
                raise ConfigInvalida(f"{nome}={valor:g} precisa ser um número inteiro.")
            valores[campo.name] = int(valor) if isinstance(padrao, int) else valor
        return cls(**valores)


class _Estado:
    def __init__(self, config: Config, http: bool) -> None:
        self.config = config
        self.http = http
        self.fichas = config.rajada
        self.ultima = time.monotonic()
        self.geral = asyncio.Semaphore(config.simultaneas)
        self.pesadas = asyncio.Semaphore(config.pesadas)


_estado: _Estado | None = None


def configurar(config: Config | None = None, *, http: bool = False) -> None:
    """Define os limites. Chamado na montagem do servidor; os testes chamam com valores próprios."""
    global _estado
    _estado = _Estado(config or Config.do_ambiente(), http)


def config() -> Config:
    if _estado is None:
        configurar()
    assert _estado is not None
    return _estado.config


def _estado_atual() -> _Estado:
    config()
    assert _estado is not None
    return _estado


def _cobrar(estado: _Estado, peso: int) -> None:
    agora = time.monotonic()
    taxa = estado.config.chamadas_por_minuto / 60
    estado.fichas = min(estado.config.rajada, estado.fichas + (agora - estado.ultima) * taxa)
    estado.ultima = agora
    if estado.fichas < peso:
        espera = max(1, round((peso - estado.fichas) / taxa))
        raise ToolError(
            "Limite de uso do servidor atingido: há muitas consultas ao mesmo tempo. "
            f"Tente de novo em cerca de {espera} s ou peça um recorte menor."
        )
    estado.fichas -= peso


@asynccontextmanager
async def _vaga(semaforo: asyncio.Semaphore, espera: float):
    try:
        async with asyncio.timeout(espera):
            await semaforo.acquire()
    except TimeoutError:
        raise ToolError("O servidor está ocupado com outras consultas. Tente de novo em alguns segundos.") from None
    try:
        yield
    finally:
        semaforo.release()


@asynccontextmanager
async def admitir(peso: int = 1):
    """Controla a entrada de uma chamada: balde, fila de concorrência e prazo total.

    No modo stdio (uso individual) só o prazo vale.
    """
    estado = _estado_atual()
    cfg = estado.config
    if not estado.http:
        yield
        return
    _cobrar(estado, peso)
    # A vaga pesada vem primeiro: quem espera nela não ocupa uma vaga geral.
    if peso >= PESO_PESADO:
        async with _vaga(estado.pesadas, cfg.fila_segundos), _vaga(estado.geral, cfg.fila_segundos):
            yield
    else:
        async with _vaga(estado.geral, cfg.fila_segundos):
            yield


def prazo():
    """Prazo total de uma chamada; ao estourar, ``asyncio.timeout`` levanta ``TimeoutError``."""
    return asyncio.timeout(config().prazo_segundos)
