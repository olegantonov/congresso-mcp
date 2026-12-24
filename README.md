<p align="center">
  <img src="https://raw.githubusercontent.com/olegantonov/congresso-mcp/main/src/congresso_mcp/site/icone.svg" width="96" height="96" alt="Símbolo do Congresso Aberto">
</p>

# Congresso Aberto

[![CI](https://github.com/olegantonov/congresso-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/olegantonov/congresso-mcp/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](https://github.com/olegantonov/congresso-mcp/blob/main/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/congresso-mcp)](https://pypi.org/project/congresso-mcp/)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
[![congresso-mcp no Glama](https://glama.ai/mcp/servers/olegantonov/congresso-mcp/badges/score.svg)](https://glama.ai/mcp/servers/olegantonov/congresso-mcp)

<!-- mcp-name: io.github.olegantonov/congresso-mcp -->

Dados abertos da Câmara e do Senado no seu assistente de IA.

> **Projeto independente, sem vínculo com a Câmara ou o Senado.** Projeto pessoal do mantenedor, que trabalha no Senado.
> O Senado não participa nem responde por ele.

Veja em 40 segundos: [vídeo de apresentação](https://github.com/olegantonov/congresso-mcp/releases/download/v0.1.3/congresso-aberto-1920x1080.mp4), sem áudio.

Pergunte onde está um projeto e veja a situação nas duas Casas, lado a lado. O Congresso Aberto é um servidor
[MCP](https://modelcontextprotocol.io) para o Claude, o ChatGPT, o Cursor, o VS Code, o Codex e outros clientes
compatíveis. O pacote e o repositório se chamam `congresso-mcp`.

- Acompanha a mesma proposição na Câmara e no Senado e diz se o vínculo entre os registros foi confirmado.
- Soma a cota parlamentar por tipo e fornecedor e corrige o sinal dos valores publicados pela Câmara.
- Tem 26 ferramentas, todas somente leitura, e 3 prompts prontos.
- Consulta só as APIs públicas das duas Casas, sem chave e sem cadastro.

[Documentação](https://congresso-mcp.danielmarques.org) · [Privacidade](https://congresso-mcp.danielmarques.org/privacidade) · [Termos](https://congresso-mcp.danielmarques.org/termos) · [Suporte](https://congresso-mcp.danielmarques.org/suporte) ·
[English](#english)

## Exemplos de perguntas

- "O que aconteceu com o PLP 167/2024 na Câmara e no Senado?"
- "Como cada partido votou no PLP 167/2024 no Plenário da Câmara?"
- "Quais projetos de lei apresentados em 2026 tratam de reciclagem, na Câmara e no Senado?"
- "Quanto o Senado reembolsou pela cota parlamentar em 2025? Só o total."
- "Quais reuniões a Câmara e o Senado marcaram para a semana de 7 a 11 de dezembro de 2026?"
- "Quanto [nome do deputado] gastou da cota em 2026, por tipo de despesa?"

## Usar pelo endereço público

Não precisa instalar nada. O endereço é:

```text
https://congresso-mcp.danielmarques.org/mcp
```

| Programa | Como conectar |
| --- | --- |
| Claude | Em [Conectores](https://claude.ai/customize/connectors), **Add → Add custom connector**, cole o endereço e escolha **No sign-in**. |
| ChatGPT (navegador; planos Business, Enterprise e Edu) | Em [Plugins](https://chatgpt.com/plugins), botão de mais, **Add custom MCP server**, cole o endereço e escolha a opção sem autenticação. |
| Claude Code | `claude mcp add --transport http --scope user congresso-aberto https://congresso-mcp.danielmarques.org/mcp` |
| Codex | `codex mcp add congresso-aberto --url https://congresso-mcp.danielmarques.org/mcp` |

No Cursor, em `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "congresso-aberto": {
      "url": "https://congresso-mcp.danielmarques.org/mcp"
    }
  }
}
```

No VS Code, em `.vscode/mcp.json`:

```json
{
  "servers": {
    "congresso-aberto": {
      "type": "http",
      "url": "https://congresso-mcp.danielmarques.org/mcp"
    }
  }
}
```

O endereço público tem um limite de uso somado entre todas as pessoas. O passo a passo completo está na
[documentação](https://congresso-mcp.danielmarques.org/#conectar).

## Instalar no seu computador

Você precisa do [uv](https://docs.astral.sh/uv/getting-started/installation/). O comando abaixo baixa e executa o
servidor sem instalar nada de forma permanente:

```bash
uvx congresso-mcp
```

### Claude Code

```bash
claude mcp add congresso -- uvx congresso-mcp
```

### Claude Desktop

Em **Configurações → Desenvolvedor → Editar configuração**, acrescente ao `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "congresso": {
      "command": "uvx",
      "args": ["congresso-mcp"]
    }
  }
}
```

### Cursor

Em `~/.cursor/mcp.json` (ou `.cursor/mcp.json` no projeto), use o mesmo bloco `mcpServers` do Claude Desktop.

### VS Code

Em `.vscode/mcp.json`:

```json
{
  "servers": {
    "congresso": {
      "type": "stdio",
      "command": "uvx",
      "args": ["congresso-mcp"]
    }
  }
}
```

### Codex

Em `~/.codex/config.toml`:

```toml
[mcp_servers.congresso]
command = "uvx"
args = ["congresso-mcp"]
```

## Ferramentas

### Câmara dos Deputados

| Ferramenta | O que faz |
| --- | --- |
| `camara_buscar_deputados` | Busca deputados por nome, UF, partido ou legislatura. |
| `camara_deputado` | Perfil do deputado; opcionalmente comissões, frentes, ocupações e profissões. |
| `camara_despesas_deputado` | Cota parlamentar (CEAP) somada por tipo e fornecedor, com as maiores despesas. |
| `camara_discursos_deputado` | Discursos no período, com a transcrição encurtada. |
| `camara_pesquisar_proposicoes` | Pesquisa projetos, PECs, MPs e requerimentos. |
| `camara_proposicao` | Situação, autores, tramitação e votações de uma proposição. |
| `camara_votacoes` | Votações do período, no Plenário ou nas comissões. |
| `camara_votacao` | Placar, placar por partido, orientação das bancadas e votos nominais. |
| `camara_agenda` | Sessões, reuniões e audiências do período. |
| `camara_evento` | Detalhe de uma sessão ou reunião e os itens da pauta. |
| `camara_orgaos` | Encontra comissões e outros órgãos. |
| `camara_orgao` | Detalhe e composição atual de um órgão. |
| `camara_referencias` | Códigos usados nos filtros (tipos, situações, temas, UFs). |

### Senado Federal

| Ferramenta | O que faz |
| --- | --- |
| `senado_buscar_senadores` | Busca senadores por nome, UF, partido ou legislatura. |
| `senado_senador` | Perfil do senador; opcionalmente mandatos, comissões, cargos, autorias, relatorias e votos. |
| `senado_discursos` | Pronunciamentos no período, com resumo e indexação. |
| `senado_discurso_texto` | Texto de um pronunciamento, com até 50.000 caracteres. |
| `senado_pesquisar_materias` | Pesquisa matérias por sigla, número, ano, autor, assunto ou data. |
| `senado_materia` | Situação, autoria, número na Câmara e últimos passos da tramitação. |
| `senado_votacoes` | Votações do Plenário no período, com placar. |
| `senado_agenda` | Sessões do Plenário e reuniões de comissão. |
| `senado_comissoes` | Lista as comissões com o código de cada uma. |
| `senado_comissao` | Detalhe, cargos e membros de uma comissão. |
| `senado_ceap` | Cota parlamentar por senador ou total de todos no ano. |
| `senado_contratos` | Contratos, convênios e atas do Senado. |

### As duas Casas

| Ferramenta | O que faz |
| --- | --- |
| `congresso_acompanhar_proposicao` | Mostra a mesma proposição na Câmara e no Senado, lado a lado, e confirma o vínculo entre os registros. |

### Prompts

| Prompt | Uso |
| --- | --- |
| `resumo_semana` | Resumo do que as duas Casas votaram e vão discutir. |
| `perfil_parlamentar` | Perfil de um deputado ou senador: atuação, comissões, proposições e gastos. |
| `acompanhar_proposicao` | Situação de uma proposição nas duas Casas e próximos passos. |

## Privacidade

As respostas trazem dados que as Casas publicam, inclusive nomes de parlamentares e de fornecedores. O servidor omite o
CPF de fornecedores pessoa física e o detalhamento livre da cota do Senado, que pode citar servidores. CNPJ de empresas
aparece normalmente. Discursos e ementas saem como a Casa publicou.

**No seu computador.** As consultas vão direto para as APIs da Câmara e do Senado, que recebem o IP da sua conexão. O
servidor não envia telemetria nem guarda histórico.

**No endereço público.** Os parâmetros da consulta passam pela rede da Cloudflare e pelo servidor do projeto, que os
repassa às APIs das duas Casas. Desde a versão 0.1.2, o servidor não grava em log as consultas, as respostas nem o IP.
Leia a [política de privacidade](https://congresso-mcp.danielmarques.org/privacidade).

Nos dois casos, o assistente de IA tem política própria. As comissões e a cota do Senado ficam em memória por até uma
hora para poupar as APIs.

## Fontes

- Câmara: <https://dadosabertos.camara.leg.br>
- Senado (legislativo): <https://legis.senado.leg.br/dadosabertos>
- Senado (administrativo): <https://adm.senado.gov.br/adm-dadosabertos>

## Limites conhecidos

- As APIs das Casas às vezes ficam lentas ou fora do ar. Nesses casos a ferramenta devolve um aviso para tentar de
  novo. Cada chamada tem prazo de 45 segundos.
- Sem datas, a pesquisa de proposições da Câmara cobre só os últimos 30 dias. Para projetos antigos, informe o ano.
- Desde 2019 um projeto mantém o mesmo número nas duas Casas. Projetos anteriores mudavam de número (por exemplo, PL
  na Câmara virava PLC no Senado), e a busca cruzada pode não encontrar o par.
- Só com termo ou autor, a pesquisa de matérias do Senado traz apenas o que está em tramitação. Informe sigla, ano ou
  data para incluir as encerradas. O campo `cobertura` avisa quando o resultado é parcial.
- A Câmara publica o valor líquido da cota com sinal trocado na maioria das despesas. O servidor corrige o sinal e
  desconta só os estornos, como faz a página do deputado no portal da Câmara.
- A cota da Câmara é consultada por deputado. Acima de 3.000 documentos no período, a ferramenta pede um mês por vez,
  porque a soma sairia parcial.
- Para manter as respostas pequenas, cada consulta aceita um intervalo máximo: 90 dias para votações, 31 para agenda e
  um ano para discursos.
- O assistente redige a resposta e pode errar. Confira na página da Casa antes de publicar. O conteúdo é informativo e
  não substitui orientação jurídica.

## Hospedar o servidor

```bash
uvx congresso-mcp --transport streamable-http --port 8000
```

O endpoint fica em `http://127.0.0.1:8000/mcp` e só aceita conexões da própria máquina. Para receber conexões de fora,
informe também o nome pelo qual o servidor será chamado:

```bash
uvx congresso-mcp --transport streamable-http --host 0.0.0.0 --allowed-host mcp.exemplo.org
```

**Mudou na 0.1.2:** com `--host 0.0.0.0`, o `--allowed-host` passou a ser necessário. Sem ele, o servidor recusa com
erro 421 todo pedido que não chegue por `localhost`.

| Opção | Uso |
| --- | --- |
| `--transport` | `stdio` (padrão) ou `streamable-http`. |
| `--host` | Endereço de escuta. Padrão: `127.0.0.1`. |
| `--port` | Porta. Padrão: `8000`. |
| `--allowed-host` | Nome aceito no cabeçalho `Host`. Repita para vários. |
| `--site` | Serve também as páginas públicas (`/`, `/privacidade`, `/termos`, `/suporte`). |

As páginas do `--site` descrevem o endereço público deste projeto. Se você hospeda para outras pessoas, publique a sua
própria política de privacidade.

`GET /saude` responde `ok` sem consultar as APIs das Casas. O modo HTTP não tem login: qualquer pessoa que alcance o
endereço usa as ferramentas.

As variáveis de ambiente abaixo mudam os limites. Eles são globais, somados entre todos os clientes, e o excesso volta
como erro da ferramenta, nunca como HTTP 403 ou 429.

| Variável | Padrão | O que controla |
| --- | --- | --- |
| `CONGRESSO_MCP_HOSTS_PERMITIDOS` | vazio | O mesmo que `--allowed-host`, separado por vírgulas. |
| `CONGRESSO_MCP_CHAMADAS_POR_MINUTO` | `120` | Chamadas por minuto. Consultas pesadas contam como 3 ou 5. Só HTTP. |
| `CONGRESSO_MCP_RAJADA` | `40` | Chamadas seguidas antes de o limite valer. Mínimo 5. Só HTTP. |
| `CONGRESSO_MCP_SIMULTANEAS` | `8` | Ferramentas em execução ao mesmo tempo. Só HTTP. |
| `CONGRESSO_MCP_PESADAS` | `2` | Consultas pesadas ao mesmo tempo. Só HTTP. |
| `CONGRESSO_MCP_FILA_SEGUNDOS` | `5` | Espera máxima por vaga. Só HTTP. |
| `CONGRESSO_MCP_CORPO_HTTP` | `131072` | Maior pedido aceito, em bytes. Só HTTP. |
| `CONGRESSO_MCP_PRAZO_SEGUNDOS` | `45` | Prazo de cada chamada. |
| `CONGRESSO_MCP_CONEXOES_API` | `4` | Conexões simultâneas com cada API das Casas. |
| `CONGRESSO_MCP_PEDIDOS_POR_SEGUNDO` | `5` | Pedidos por segundo a cada API das Casas. |
| `CONGRESSO_MCP_RESPOSTA_API` | `26214400` | Maior resposta aceita de uma API, em bytes. |
| `CONGRESSO_MCP_ANOS_CEAP` | `3` | Anos da cota do Senado mantidos em memória. |

## Desenvolvimento

```bash
git clone https://github.com/olegantonov/congresso-mcp
cd congresso-mcp
uv sync
uv run pytest                              # testes sem rede
CONGRESSO_MCP_LIVE=1 uv run pytest -m live # testes contra as APIs reais
uv run ruff check . && uv run ruff format --check .
```

Para inspecionar as ferramentas num navegador, use o
[MCP Inspector](https://github.com/modelcontextprotocol/inspector):

```bash
npx @modelcontextprotocol/inspector uv run congresso-mcp
```

Contribuições são bem-vindas. Veja [CONTRIBUTING.md](https://github.com/olegantonov/congresso-mcp/blob/main/CONTRIBUTING.md).

## Projetos relacionados

Os clientes Python e as skills para agentes que este servidor usa:

- [camara-deputados](https://github.com/olegantonov/camara-deputados)
- [senado-federal](https://github.com/olegantonov/senado-federal)

## Suporte e segurança

Erros e dúvidas: [abra uma Issue](https://github.com/olegantonov/congresso-mcp/issues). Falha de segurança: siga o
[SECURITY.md](https://github.com/olegantonov/congresso-mcp/blob/main/SECURITY.md) e não abra Issue pública.

## Licença

[MIT](https://github.com/olegantonov/congresso-mcp/blob/main/LICENSE).

---

## English

**Congresso Aberto** ("Open Congress") is an independent project, not affiliated with Brazil's Chamber of Deputies or
Federal Senate. It is a personal project of its maintainer, who works at the Senate. The Senate takes no part in it and
is not responsible for it.

It is an MCP server that gives AI assistants read-only access to the open data both houses publish:
legislators, bills, roll-call votes, agendas, committees, speeches and parliamentary expense quotas (CEAP). The package
and repository are named `congresso-mcp`.

- 26 read-only tools and 3 prompts. Tool descriptions and outputs are in Portuguese.
- `congresso_acompanhar_proposicao` finds the same bill in both houses and reports whether the link is confirmed.
- Corrects the sign of the Chamber's expense values, sums by type and supplier, and flags partial results.
- Uses only the public APIs of both houses. No API key, no sign-up.

Connect to the public endpoint (Streamable HTTP, no sign-in):

```bash
# Claude Code
claude mcp add --transport http --scope user congresso-aberto https://congresso-mcp.danielmarques.org/mcp
```

Or run it on your own computer with [uv](https://docs.astral.sh/uv/):

```bash
claude mcp add congresso -- uvx congresso-mcp
```

For Claude, ChatGPT, Cursor, VS Code and Codex, see the snippets above. To host it yourself, use
`--transport streamable-http`. Since 0.1.2, `--host 0.0.0.0` also requires `--allowed-host your.domain`.

Privacy: since 0.1.2, the server does not log queries, answers or IP addresses. Traffic to the public endpoint goes
through Cloudflare, and search terms are sent to the public APIs of both houses. Read the
[privacy policy](https://congresso-mcp.danielmarques.org/privacidade#english), the [terms](https://congresso-mcp.danielmarques.org/termos#english) and
the [support page](https://congresso-mcp.danielmarques.org/suporte#english).

Issues and pull requests in English are welcome. Report vulnerabilities privately, as described in
[SECURITY.md](https://github.com/olegantonov/congresso-mcp/blob/main/SECURITY.md).
