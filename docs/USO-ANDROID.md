# Fábrica de vídeos do RankRush

## Como produzir pelo Android

A produção usa GitHub Actions em um repositório público e servidores padrão gratuitos. A criação editorial pode ser feita no ChatGPT gratuito ou em outro assistente gratuito. A renderização, a voz, a música, os efeitos, as legendas e a obtenção de mídia funcionam no GitHub sem API de IA paga. Se as plataformas alterarem suas cotas, revise os limites antes de continuar.

Depois que a etapa de desenvolvimento for aprovada e integrada à branch main:

1. Abra o repositório no Chrome, com sua conta GitHub.
2. Entre em **Actions** e escolha **RankRush - Criar video**.
3. Toque em **Run workflow**. Escolha a branch main.
4. Selecione o nicho, tema, idioma, país, formato, duração, voz e nome do canal. Deixe o nome vazio para não inserir marca.
5. Use o comando editorial abaixo em um assistente gratuito. Copie somente o JSON retornado e cole em **package**.
6. Toque em **Run workflow**. Aguarde a conclusão e abra o resultado.
7. Em **Artifacts**, baixe **rankrush-manual**. Extraia o ZIP no Android. O arquivo `video.mp4` é o vídeo. O arquivo `publication.txt` contém título, descrição pronta para copiar, hashtags, tags, créditos e fontes.
8. Assista ao vídeo antes de publicar. Confira fatos, pronúncia, relevância das imagens e licenças. A publicação é manual.

## Configurações

| Campo | Opções |
| --- | --- |
| Nicho | rankings, curiosidades, geografia, historia, psicologia, noticias, motivacao, terror_misterios, tecnologia, historias_biblicas, viagens |
| Idioma | en (inglês americano), pt (português brasileiro), es (espanhol) |
| País | Livre, usado na criação editorial |
| Formato | 9:16 (1080 × 1920) ou 16:9 (1920 × 1080) |
| Duração | 15–180 segundos vertical; 15–300 horizontal |
| Voz | male (Puck em inglês, Faber em português, Alex em espanhol) ou female |
| Nome do canal | Opcional, independente do nicho |

Cada nicho tem um preset de paleta, tipografia, ritmo de música e movimento de mídia. O ranking inclui numeração. Os demais modelos usam títulos de cena. As transições e os títulos têm animações de entrada. O áudio recebe normalização de volume e redução da música durante a fala. Os mapas de países podem ser gerados com dados Natural Earth e um marcador animado.

A voz masculina brasileira Faber é produzida localmente pelo Piper, com o conjunto de dados declarado CC0 na ficha do modelo. A voz Puck usa Kokoro. O espanhol usa o modelo de voz disponível; adapte o roteiro ao país no comando editorial. A duração contempla a fala e uma pequena pausa final; o sistema ajusta a velocidade moderadamente. Se o roteiro estiver muito distante da duração desejada, peça ao assistente um roteiro mais curto ou mais longo. Não há cortes automáticos de conteúdo.

## Comando para gerar o episódio

Copie o bloco abaixo e substitua os campos entre colchetes pelos mesmos valores selecionados no workflow.

```text
Você é o diretor editorial de um canal de vídeos.
Nicho: [NICHO]
Tema: [TEMA]
Idioma: [IDIOMA]
País-alvo: [PAÍS]
Duração desejada em segundos: [DURAÇÃO]
Formato: [FORMATO]

Crie um roteiro original com gancho forte nos primeiros segundos, ritmo natural e próximo do público, fatos verificáveis, pequenas doses de humor quando apropriadas e uma conclusão envolvente. Adapte vocabulário, exemplos, referências e termos de busca ao país. Para rankings, explique cada posição e siga a contagem regressiva; se o critério for subjetivo, diga que é uma seleção editorial. Não faça piadas depreciativas sobre religião, Deus ou a criação. Em notícias e outros assuntos sensíveis, cheque fontes atuais e evite sensacionalismo ou afirmações não verificadas. Não use memes protegidos sem licença.

Pesquise fontes e termos reais quando tiver acesso a pesquisa. Nunca invente buscas, volumes, tendências, citações ou URLs. Se não puder pesquisar, trate keywords como sugestões e deixe sources vazio. Produza título pesquisável, descrição natural, tags e hashtags relevantes, sem exageros. Use cerca de 2,4 palavras narradas por segundo como referência, ajustando ao idioma; evite abreviações difíceis de pronunciar. Divida em 2 a 30 cenas com narração própria. Use consultas em inglês adequadas para buscar imagens ou vídeos reais específicos de cada cena; para geografia inclua mapas quando pertinentes, história use locais e arquivos históricos, tecnologia use os objetos ou demonstrações corretos. Nunca use mídia genérica para representar uma pessoa, acontecimento ou lugar específico quando isso induzir a erro.

Entregue apenas JSON válido, sem markdown:
{
  "headline": "texto curto da abertura",
  "title": "título até 100 caracteres",
  "description": "descrição para YouTube",
  "keywords": ["termo"],
  "tags": ["tag"],
  "hashtags": ["#Exemplo"],
  "sources": ["https://fonte-verificavel.example"],
  "scenes": [
    {
      "label": "texto curto de cena",
      "query": "specific media search in English",
      "narration": "trecho do roteiro",
      "rank": 3
    },
    {
      "label": "outra cena",
      "query": "specific media search in English",
      "narration": "trecho seguinte",
      "rank": 2
    },
    {
      "label": "última cena",
      "query": "specific media search in English",
      "narration": "trecho final",
      "rank": 1
    }
  ]
}

Somente para rankings, use rank para cada item; use null apenas em uma cena inicial sem posição. Pode repetir a posição em cenas consecutivas. Para outros nichos, omita rank. O número e a duração das cenas são livres dentro dos limites informados; respeite fatos e licenças. Para uma cena com mapa de um país, adicione map_country como código ISO numérico de três dígitos, por exemplo, \"076\" para Brasil ou \"834\" para Tanzânia. Use somente quando a cena efetivamente se refere a esse país.
```

## Mídia e créditos

O sistema busca no Wikimedia Commons e Openverse, com preferência por licenças CC BY, CC0 e domínio público. O relatório contém autor, origem, licença e alterações. Confira também os direitos indicados na fonte original, especialmente resultados do Openverse. Uma cena sem material recebe uma tela de reserva e precisa de revisão. As imagens e os vídeos aparecem em tela cheia. Os créditos ficam na descrição fornecida no arquivo de publicação.

A chave do Pixabay foi cadastrada no GitHub, mas a integração está reservada para uma etapa posterior, em execução confiável. Pexels, NASA, Unsplash e geradores automáticos de imagens também podem ser adicionados futuramente. Imagens próprias ou geradas por IA podem ser incluídas no diretório public/ com uma declaração de direitos, origem e indicação de geração artificial. A inclusão automatizada desses arquivos pelo celular pode ser aprimorada.

## Recursos gráficos e áudio

As fontes Inter, Oswald e Libre Baskerville são distribuídas localmente com suas licenças de fonte aberta (SIL OFL) e usadas sem depender de carregamento de fontes pela internet. Lottie anima elementos vetoriais originais do projeto. Os mapas são distribuídos via world-atlas, com dados Natural Earth em domínio público. O FFmpeg aplica ajustes sutis de imagem e normaliza o áudio, com alvo de -16 LUFS e pico verdadeiro de -1,5 dBTP. As fontes de mídia continuam declaradas na descrição de publicação.

## Solução de erros

- **Roteiro muito curto ou longo:** ajuste a quantidade de palavras no assistente e tente novamente.
- **JSON inválido:** copie apenas o objeto completo, sem blocos de markdown.
- **Mídia ausente:** mude as consultas ou selecione material com licença elegível.
- **Erro de download de modelo ou dependência:** repita a execução após alguns minutos.
- **Artifact expirado:** renderize novamente. A retenção padrão configurada é de sete dias.
- **Run workflow indisponível:** a automação precisa estar integrada à branch principal e sua conta precisa ter permissão de execução.

## Exemplos e testes

Os pacotes em episodes/factory-ranking.json, episodes/factory-geography.json e episodes/factory-curiosity.json são exemplos completos para testes da estrutura. A base anterior de demonstração permanece no repositório.
