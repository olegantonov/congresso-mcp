# Mudanças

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
