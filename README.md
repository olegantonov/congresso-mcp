# congresso-mcp

[![CI](https://github.com/olegantonov/congresso-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/olegantonov/congresso-mcp/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)
[![PyPI](https://img.shields.io/pypi/v/congresso-mcp)](https://pypi.org/project/congresso-mcp/)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
[![congresso-mcp no Glama](https://glama.ai/mcp/servers/olegantonov/congresso-mcp/badges/score.svg)](https://glama.ai/mcp/servers/olegantonov/congresso-mcp)

<!-- mcp-name: io.github.olegantonov/congresso-mcp -->

Servidor [MCP](https://modelcontextprotocol.io) com os dados abertos da **Câmara dos Deputados** e do **Senado Federal**.
Ligue-o ao Claude, Cursor, VS Code, Codex ou outro cliente MCP e pergunte sobre deputados, senadores, projetos,
votações, agenda, comissões e gastos com a cota parlamentar.

- 26 ferramentas, todas somente leitura, e 3 prompts prontos.
- Uma ferramenta acompanha a mesma proposição nas duas Casas.
- Usa só as APIs oficiais. Não precisa de chave nem de cadastro.
- Respostas enxutas, pensadas para caber no contexto do modelo.

[English below](#english)

## Exemplos de perguntas

- "O que a Câmara e o Senado votaram nesta semana?"
- "Onde está o PL 2338/2023 nas duas Casas?"
- "Como votou a bancada do PT na última votação nominal do Plenário da Câmara?"
- "Quanto o senador Fulano gastou da cota parlamentar em 2026, por tipo de despesa?"
- "Quem são os membros da Comissão de Assuntos Econômicos do Senado?"
- "Qual é a agenda das comissões da Câmara amanhã?"
- "Resuma os últimos discursos da deputada Fulana sobre educação."

## Instalação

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

### Codex CLI

Em `~/.codex/config.toml`:

```toml
[mcp_servers.congresso]
command = "uvx"
args = ["congresso-mcp"]
```

### Servidor HTTP

Para clientes que se conectam por URL:

```bash
uvx congresso-mcp --transport streamable-http --port 8000
```

O endpoint fica em `http://127.0.0.1:8000/mcp`. Por padrão ele só aceita conexões da própria máquina (`--host 127.0.0.1`).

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
| `senado_discurso_texto` | Texto integral de um pronunciamento. |
| `senado_pesquisar_materias` | Pesquisa matérias por sigla, número, ano, autor, assunto ou data. |
| `senado_materia` | Situação, autoria, número na Câmara e últimos passos da tramitação. |
| `senado_votacoes` | Votações do Plenário no período, com placar. |
| `senado_agenda` | Sessões do Plenário e reuniões de comissão. |
| `senado_comissoes` | Lista as comissões com o código de cada uma. |
| `senado_comissao` | Detalhe, cargos e membros de uma comissão. |
| `senado_ceap` | Cota parlamentar por senador ou ranking do ano. |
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

## Dados e privacidade

As informações vêm das APIs oficiais:

- Câmara: <https://dadosabertos.camara.leg.br>
- Senado (legislativo): <https://legis.senado.leg.br/dadosabertos>
- Senado (administrativo): <https://adm.senado.gov.br/adm-dadosabertos>

O servidor não guarda histórico nem envia telemetria. Algumas listas ficam em memória por até uma hora para poupar
as APIs. O CPF de fornecedores pessoa física é omitido das despesas, assim como o detalhamento livre da CEAP do
Senado, que pode citar servidores. CNPJ de empresas aparece normalmente.

## Limites conhecidos

- As APIs das Casas às vezes ficam lentas ou fora do ar. Nesses casos a ferramenta devolve um aviso para tentar de
  novo.
- Sem datas, a pesquisa de proposições da Câmara cobre só os últimos 30 dias. Para projetos antigos, informe o ano.
- Desde 2019 um projeto mantém o mesmo número nas duas Casas. Projetos anteriores mudavam de número (por exemplo, PL
  na Câmara virava PLC no Senado), e a busca cruzada pode não encontrar o par.
- Só com termo ou autor, a pesquisa de matérias do Senado traz apenas o que está em tramitação. Informe sigla, ano ou
  data para incluir as encerradas. O campo `cobertura` avisa quando o resultado é parcial.
- A Câmara publica o valor líquido da cota com sinal trocado na maioria das despesas. O servidor corrige o sinal e
  desconta só os estornos, como faz a página do deputado no portal da Câmara.
- Para manter as respostas pequenas, cada consulta aceita um intervalo máximo: 90 dias para votações, 31 para agenda e
  um ano para discursos.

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

Contribuições são bem-vindas. Veja [CONTRIBUTING.md](CONTRIBUTING.md).

## Projetos relacionados

Os clientes Python e as skills para agentes que este servidor usa:

- [camara-deputados](https://github.com/olegantonov/camara-deputados)
- [senado-federal](https://github.com/olegantonov/senado-federal)

## Licença

[MIT](LICENSE).

---

## English

**congresso-mcp** is an MCP server for the open-data APIs of Brazil's National Congress: the Chamber of Deputies
(Câmara dos Deputados) and the Federal Senate (Senado Federal). It gives AI assistants read-only access to
legislators, bills, roll-call votes, agendas, committees and parliamentary expense quotas (CEAP).

- 26 read-only tools and 3 prompts. Tool descriptions and outputs are in Portuguese.
- `congresso_acompanhar_proposicao` tracks the same bill across both houses.
- Official public APIs only. No API key needed.

Install with [uv](https://docs.astral.sh/uv/):

```bash
# Claude Code
claude mcp add congresso -- uvx congresso-mcp
```

For Claude Desktop, Cursor, VS Code and Codex, see the configuration snippets above. Use
`--transport streamable-http` to serve over HTTP at `http://127.0.0.1:8000/mcp`.

Issues and pull requests in English are welcome.
