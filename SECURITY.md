# Segurança

## Como relatar uma vulnerabilidade

Use o [relato privado do GitHub](https://github.com/olegantonov/congresso-mcp/security/advisories/new). Só você e o
mantenedor leem o relato. Não abra Issue pública nem publique os detalhes antes da correção.

Inclua, se puder:

- a versão do `congresso-mcp` e o modo de uso (no computador, hospedado por você ou pelo endereço público);
- os passos para reproduzir;
- o que alguém conseguiria fazer com a falha.

O projeto tem um só mantenedor. Não há prazo garantido nem recompensa. Você acompanha a análise e a correção no próprio
relato. Se houver aviso público, você decide se quer ser citado.

## Versões com correção

As correções saem na versão mais recente publicada no [PyPI](https://pypi.org/project/congresso-mcp/). Atualize antes de
relatar.

## O que está no escopo

- O código deste repositório e o pacote `congresso-mcp`.
- O endereço público `https://congresso-mcp.danielmarques.org`.

Ficam de fora as APIs e os sites da Câmara e do Senado, que este projeto não controla. Relate falhas deles à própria
Casa.

Ao testar o endereço público, não faça teste de carga nem tente tirar o serviço do ar. Para testes pesados, rode o
servidor na sua máquina.

## English

Please report vulnerabilities through
[GitHub private vulnerability reporting](https://github.com/olegantonov/congresso-mcp/security/advisories/new), not in a
public Issue. Include the version, the steps to reproduce and the impact. In scope: this repository, the
`congresso-mcp` package and `https://congresso-mcp.danielmarques.org`. Out of scope: the APIs and websites of the Chamber of
Deputies and the Senate. Do not run load or denial-of-service tests against the public endpoint. Fixes ship in the latest
release. There is no guaranteed response time and no bounty.
