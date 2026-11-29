# rankrush
Automated YouTube Shorts production

## Terror documental cinematográfico

Em Actions → RankRush - Criar video, escolha `terror_misterios`.
Formato horizontal aceita até 600 segundos; vertical até 180. O pacote editorial
pode ter até 100 cenas e 7000 caracteres de narração. A duração real deve ser
compatível com a velocidade da voz escolhida. A narração usa a configuração
Gemini/Kokoro existente.

Cada cena tem `label`, `narration` e `query` (busca de imagens). Campos opcionais:
- `black: true`: tela preta (query pode ser omitida).
- `still: true`: mantém o enquadramento fixo.
- `overlay`: texto intencional de até 140 caracteres (fonte, pergunta, contador).
- `pause_after`: silêncio adicional entre falas, 0–10 segundos.
- `sound`: drone, wind, crickets, whistle_far, whistle_near, whistle_inside ou silence.
- `map_country`: código ISO numérico do país (076 para Brasil).
- `custom_file` e créditos: imagem própria ou gerada, em public/; seguem a validação existente.

Use consultas concretas para locais vazios, objetos e natureza, e documentos
somente quando forem autênticos. O modelo aplica a paleta dessaturada quente,
grão, vinheta, movimento lento, corte seco e textos seletivos. Revise a
correspondência das imagens e o áudio antes de publicar.

## Direção audiovisual profissional

Os novos nichos luxo, ciencia e futebol estão disponíveis no formulário. Cada cena pode escolher beat (hook, explanation, reveal, humor, suspense, closing), camera (still, push, pull, pan, depth), transition (cut, fade, flash, wipe), effect (none, impact, whoosh, pop) e caption (off, plain, highlight). Os defaults se adaptam à função editorial. Para profundidade 2.5D real, forneça custom_file e foreground_file (PNG/WebP transparente, com enquadramento correspondente e os mesmos créditos/licença). Sem camada separada, depth aplica movimento de câmera.

Gráficos opcionais: graphic = {"type":"counter","title":"População","value":1000,"unit":"hab."}; barras: {"type":"bars","title":"Comparação","items":[{"label":"A","value":10},{"label":"B","value":20}]}; timeline: {"type":"timeline","title":"Eventos","items":[{"label":"1900"},{"label":"2000"}]}. Mapas aceitam route com 2–10 pares [longitude, latitude].

A seleção de mídia compara até três candidatos por fonte, prioriza resolução, enquadramento, contraste/nitidez e título, e evita imagens quase idênticas. A avaliação é heurística; confirme o conteúdo antes de publicar.

O artefato final inclui thumbnail.jpg e quality-report.json, com alertas de mídia, sincronização, decodificação e volume. Os gráficos e fontes devem ser fornecidos pelo pacote editorial com dados verificados.
