# Mudanças

## 0.1.5 (2026-12-24)

- As descrições das ferramentas e do servidor só descrevem os dados, sem instruções ao assistente, como pede o
  diretório do Claude. Nenhuma ferramenta mudou de comportamento.

## 0.1.4 (2026-12-24)

- Os ícones do site podem ser exibidos em outros sites, como o diretório do Claude. Antes, o navegador os bloqueava.

## 0.1.3 (2026-12-24)

- `camara_deputado`: na 0.1.2, o perfil sem seções extras dava erro interno para qualquer deputado. Atualize se você usa
  a 0.1.2.

## 0.1.2 (2026-12-24)

O projeto passa a se chamar Congresso Aberto. O pacote continua `congresso-mcp`.

- Privacidade: o servidor não grava mais em log as pesquisas nem o IP de quem consulta.
- `camara_despesas_deputado`: com mais de 3.000 documentos no período, a ferramenta pede um mês por vez. Antes, a soma
  podia sair parcial.
- Um CPF completado com zeros não aparece mais como se fosse CNPJ.
- `senado_contratos`: busca sem resultado devolve lista vazia, e não erro.
- `camara_votacoes`: a busca de um único dia voltava vazia, porque a Câmara não inclui a data final. Agora inclui.
- `camara_agenda`: quando há mais eventos que o limite, a resposta avisa. Antes, o corte passava sem aviso.
- `camara_pesquisar_proposicoes`: períodos de mais de 3 meses, que a Câmara recusa, são explicados no erro.
- UF inexistente devolve erro, e não uma lista vazia.
- Modo HTTP: há limites de uso, somados entre todos os clientes e ajustáveis por variável de ambiente. O excesso volta
  como aviso da ferramenta.
- Modo HTTP: `--host 0.0.0.0` agora exige `--allowed-host` com o nome do servidor.
- Segurança: os identificadores são validados, e o servidor só se conecta aos três endereços de dados abertos da Câmara
  e do Senado. O SDK `mcp` foi atualizado para a 2.4.1.
- Título e ícone próprios, e páginas de documentação, privacidade, termos e suporte (opção `--site`).

## 0.1.1 (2026-12-23)

Corrige valores e buscas errados. Atualize se você usa a 0.1.0.

- `camara_despesas_deputado`: os totais saíam errados, quase sempre negativos. A Câmara publica o valor líquido com
  sinal trocado na maioria das despesas; agora só os estornos são descontados. Em sete deputados conferidos, a soma
  bate com a página do deputado no portal da Câmara.
- `senado_pesquisar_materias`: a busca por data de apresentação dava erro 400. Funciona de novo e aceita períodos de
  até 10 anos (sem limite quando há sigla).
- `senado_pesquisar_materias`: o campo `cobertura` avisa quando o Senado devolve só parte das matérias, como na busca
  apenas por termo ou autor, que traz somente o que está em tramitação.
- Consultas travadas no Senado são repetidas depois de 20 segundos, e não mais de 45.

## 0.1.0 (2026-12-18)

Primeira versão.

- 13 ferramentas da Câmara dos Deputados, 12 do Senado Federal e 1 que cruza as duas Casas.
- 3 prompts: resumo da semana, perfil de parlamentar e acompanhamento de proposição.
- Transportes stdio e Streamable HTTP.
