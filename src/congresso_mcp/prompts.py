"""Prompts prontos para tarefas comuns."""

from collections.abc import Callable

PROMPTS: list[tuple[Callable[..., str], str, str]] = []


def _prompt(titulo: str, descricao: str):
    def registrar(fn):
        PROMPTS.append((fn, titulo, descricao))
        return fn

    return registrar


@_prompt("Resumo da semana no Congresso", "O que foi votado e o que está na pauta da Câmara e do Senado.")
def resumo_semana() -> str:
    return (
        "Monte um resumo da semana no Congresso Nacional.\n\n"
        "1. Use camara_votacoes e senado_votacoes (últimos 7 dias) para listar o que foi votado no Plenário "
        "de cada Casa, com resultado e placar.\n"
        "2. Use camara_agenda e senado_agenda (próximos 7 dias) para listar o que está previsto.\n"
        "3. Destaque até três votações, diga o critério usado e explique em uma frase o que cada uma muda.\n\n"
        "Cite datas e identificações (ex.: PL 1234/2025). Não invente números: se uma consulta falhar, diga isso."
    )


@_prompt("Perfil de parlamentar", "Quem é, em que comissões está, o que propôs, como votou e quanto gastou.")
def perfil_parlamentar(nome: str) -> str:
    return (
        f"Monte o perfil do parlamentar '{nome}'.\n\n"
        "1. Descubra se é deputado (camara_buscar_deputados) ou senador (senado_buscar_senadores). "
        "Se houver mais de um resultado, pergunte qual.\n"
        "2. Deputado: camara_deputado com as seções orgaos e frentes, camara_discursos_deputado e "
        "camara_despesas_deputado do ano atual.\n"
        "3. Senador: senado_senador com as seções comissoes, autorias e votacoes, senado_discursos e senado_ceap.\n"
        "4. Organize em: dados básicos, atuação em comissões, proposições recentes, votos recentes, discursos e "
        "gastos da cota.\n\n"
        "Use só os dados retornados pelas ferramentas e informe o período de cada consulta."
    )


@_prompt("Acompanhar proposição", "Situação de uma proposição nas duas Casas e próximos passos.")
def acompanhar_proposicao(sigla: str, numero: str, ano: str) -> str:
    return (
        f"Acompanhe a proposição {sigla} {numero}/{ano}.\n\n"
        "1. Use congresso_acompanhar_proposicao para ver a situação na Câmara e no Senado.\n"
        "2. Para a Casa onde ela está agora, aprofunde: camara_proposicao (seções tramitacao e votacoes) ou "
        "senado_materia.\n"
        "3. Explique em linguagem simples o que a proposição faz, onde está, o que já aconteceu e qual é o "
        "próximo passo previsto pelo rito.\n\n"
        "Inclua os links das páginas oficiais retornados pelas ferramentas."
    )
