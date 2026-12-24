# Marca do Congresso Aberto

Guia curto. A prancha com tudo desenhado está em [`guia.png`](guia.png).

## Símbolo: um traço, duas casas

As duas molduras são a Câmara e o Senado, iguais em forma, área e peso. O traço é a proposição, a mesma dos dois lados: fecha as duas molduras e segue além delas. O vão entre moldura e traço é o "aberto" do nome.

Construção, em módulos (1 módulo = 2 unidades do SVG):

| Parte | Medida |
| --- | --- |
| Símbolo inteiro | 10 x 8 |
| Traço | 10 x 1 |
| Cada moldura | 5 x 3, parede de 1 |
| Vão entre moldura e traço | 1/2 |
| Recuo da moldura em relação à ponta do traço | 1 |
| Trecho comum às duas molduras | 2 |

A figura é igual quando girada em 180 graus.

## Versões

| Arquivo em `svg/` | Uso |
| --- | --- |
| `simbolo-*` | onde o nome já está escrito ao lado |
| `horizontal-*` | uso geral |
| `empilhada-*` | espaço estreito; a palavra "Congresso" tem a largura do traço |
| `assinatura-*` | peça sozinha (vídeo, slide, impresso): já traz descritor e aviso |
| `icone-miudo` | 16 a 48 px |

Cada uma existe em `cor` (fundo claro), `negativa` (fundo escuro) e `uma-cor`. Para trocar a cor única, mude o `fill` do elemento `<svg>`. O texto está em curvas. Em `png/` há as versões em cor e negativa, com fundo transparente, e a imagem do GitHub (1280 x 640).

O ícone quadrado, o favicon e a imagem de compartilhamento ficam em `src/congresso_mcp/site/`. O `icone.svg` tem fundo cheio até a borda: quem exibe faz o recorte, em círculo ou em quadrado arredondado. Nele o traço é um pouco mais cheio que no símbolo mestre.

## Área de respiro

Deixe livre, em volta de qualquer versão, a altura de uma moldura (3 módulos).

## Tamanho mínimo

| Versão | Tela | Impresso |
| --- | --- | --- |
| Símbolo | 20 px de largura | 6 mm |
| Horizontal | 120 px de largura | 30 mm |
| Empilhada | 56 px de largura | 15 mm |
| Assinatura | 400 px de largura | 85 mm |
| Ícone | 16 px, com o `icone-miudo` | não se aplica |

## Cores

| Nome | Hex | Uso |
| --- | --- | --- |
| Grafite | `#1E1B1F` | texto, molduras, fundo escuro |
| Papel | `#F7F6F4` | fundo claro, texto em negativo |
| Ameixa | `#76446F` | traço, links, fundo do ícone |
| Lilás | `#D6AECF` | traço e links no fundo escuro |
| Cinza | `#5F5A62` | texto de apoio no claro |
| Cinza claro | `#B8B2BA` | texto de apoio no escuro |
| Campo | `#ECE9EC` | fundo de código no claro |
| Campo escuro | `#2A262C` | fundo de código no escuro |

Contraste pela fórmula da WCAG 2 (texto comum pede 4,5:1):

| Par | Contraste |
| --- | --- |
| Grafite e papel | 15,78:1 |
| Papel e ameixa | 6,87:1 |
| Lilás e grafite | 8,77:1 |
| Lilás e ameixa (só forma, não texto) | 3,82:1 |
| Cinza e papel | 6,22:1 |
| Cinza e campo | 5,57:1 |
| Cinza claro e grafite | 8,21:1 |
| Cinza claro e campo escuro | 7,16:1 |
| Grafite e campo | 14,15:1 |
| Papel e campo escuro | 13,76:1 |
| Ameixa e campo | 6,16:1 |
| Lilás claro (aviso na arte) e ameixa | 5,52:1 |
| Ameixa e `#212121` (fundo escuro de aplicativo) | 2,16:1 |

O símbolo funciona só em grafite. A cor nunca é a única pista. Verde e azul não distinguem as Casas, e verde e vermelho não distinguem votos: use rótulo escrito.

Campos do diretório da OpenAI: `brandColor` `#76446F`, `brandColorDark` `#D6AECF`.

## Tipografia

Libre Franklin, licença [SIL Open Font License 1.1](fonte/OFL.txt), de <https://github.com/googlefonts/Libre-Franklin>. É uma releitura da Franklin Gothic, letra muito usada em título de jornal, e combina com o tom de consulta e de arquivo da marca. SemiBold (600) no nome, Medium (500) no descritor, Regular (400) no texto.

Nas páginas do servidor, a fonte é a do sistema: a política de segurança não permite fonte externa ou embutida.

## Assinatura e aviso

O aviso de independência aparece na mesma tela ou página em que o nome aparece. No ícone, fica ao lado, nunca dentro.

- Longa: Congresso Aberto. Proposições, votações, agenda, comissões e cota parlamentar da Câmara dos Deputados e do Senado Federal, no seu assistente de IA. Projeto independente, sem vínculo com a Câmara ou o Senado. Usa dados abertos publicados pelas duas Casas.
- Média: Congresso Aberto. Dados abertos da Câmara e do Senado no seu assistente de IA. Projeto independente, sem vínculo com a Câmara ou o Senado.
- Curta: Congresso Aberto, projeto independente, sem vínculo com a Câmara ou o Senado.

## Não faça

- Encostar as molduras no traço ou fechar as molduras.
- Dar uma cor a cada Casa, ou pôr o nome de uma Casa em cada moldura.
- Espelhar, girar, inclinar ou esticar.
- Mudar o tamanho de uma moldura só.
- Clarear até perder contraste, ou pôr sobre foto.
- Usar perto de brasão, bandeira ou logotipo da Câmara ou do Senado.
- Escrever "oficial" junto do nome, abreviar para "CA" ou juntar as palavras.

## Editar

`fonte/guia.html` gera a prancha. `fonte/compartilhar.svg` e `fonte/github.svg` geram as imagens de compartilhamento. A fonte tipográfica está em `fonte/LibreFranklin-VF.ttf`.
