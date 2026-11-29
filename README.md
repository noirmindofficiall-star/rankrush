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
