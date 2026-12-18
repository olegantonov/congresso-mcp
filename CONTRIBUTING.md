# Como contribuir

Obrigado pelo interesse. Issues e pull requests podem ser em português ou inglês.

## Antes de abrir uma issue

- **Erro em uma ferramenta:** informe o nome da ferramenta, os argumentos usados e a mensagem recebida. Se a API
  oficial estiver fora do ar, o problema costuma passar sozinho.
- **Dado errado:** confira se o dado também está errado no site da Câmara ou do Senado. Nesse caso o erro é da
  fonte, e vale avisar a Casa.
- **Nova ferramenta:** descreva a pergunta que ela responderia. Ferramentas novas precisam resolver uma tarefa real,
  não apenas expor mais um endpoint.

## Ambiente

```bash
git clone https://github.com/olegantonov/congresso-mcp
cd congresso-mcp
uv sync
uv run pytest
```

## Regras do código

- Toda ferramenta é somente leitura e fica em `camara.py`, `senado.py` ou `cruzado.py`, registrada com o decorador
  `@ferramenta("Título")`.
- Nome em `snake_case` com prefixo da Casa (`camara_`, `senado_`) ou `congresso_` quando usa as duas.
- A docstring é o que o modelo lê: diga o que a ferramenta devolve e quando usá-la. Todo parâmetro precisa de
  `Field(description=...)`.
- Devolva só os campos úteis, com `resposta(...)`, e corte listas longas com `recorte(...)`.
- Não exponha CPF nem outros dados pessoais além do que a Casa já publica sobre o parlamentar.
- Erros esperados (filtro faltando, nome ambíguo) viram `ToolError` com uma mensagem que ajude a corrigir a chamada.
- Testes usam dados fictícios. Testes que chamam as APIs reais levam a marca `live` e só rodam com
  `CONGRESSO_MCP_LIVE=1`.
- Antes do PR: `uv run ruff check . && uv run ruff format --check . && uv run pytest`.

## Problemas nas APIs oficiais

Endpoints quebrados ou mal documentados das APIs da Câmara e do Senado podem ser registrados aqui ou nos repositórios
dos clientes: [camara-deputados](https://github.com/olegantonov/camara-deputados) e
[senado-federal](https://github.com/olegantonov/senado-federal).
