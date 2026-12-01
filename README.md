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

## Realismo e direção avançada

Cada cena aceita enhance (natural, off, restore, depth, restore_depth), shot (auto,
wide, medium, close, detail), focal_point [x,y] de 0 a 1, lighting (natural, soft,
dramatic, documentary), visual_anchor (trecho exato da própria narração), music_level
(auto, quiet, normal, intense, silent), e meme_text (somente beat humor; texto original).
A seleção de foco usa OpenCV. A correção padrão é discreta, com restauração e
profundidade por IA apenas quando solicitadas. Até oito operações de IA por episódio,
em CPU. Para documentários de fatos reais, preserve detalhes originais e prefira
enhance natural ou off. Revise qualquer imagem alterada antes de publicar.

Os modelos opcionais são U2NETP via rembg/ONNX Runtime, Depth Anything V2 Small
Apache-2.0, e Real-ESRGAN compact (realesr-general-x4v3 oficial, BSD-3-Clause).
Modelos são baixados somente quando necessários. Licenças:
https://github.com/xuebinqin/U-2-Net
https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf
https://github.com/xinntao/Real-ESRGAN

O pacote editorial aceita preview_only: true para renderizar um MP4 a 50% da resolução,
com nome preview.mp4. Retire a opção ou defina false para gerar o MP4 final.
A saída inclui storyboard.jpg, storyboard.json e music-beats.json. A prévia e
a versão final são execuções independentes: a disponibilidade da mídia/voz pode variar.

## Geração local de imagens por IA

O pacote editorial aceita ai_prompt em até quatro cenas por episódio. Use ai_mode:
fallback (procura mídia licenciada primeiro e gera imagem somente se necessário)
ou generate (tenta criar a imagem primeiro). ai_seed é opcional, permite reproduzir
o resultado quando o mesmo modelo e ambiente estiverem disponíveis. Por padrão
usa ai_model: sd15_lcm (Stable Diffusion 1.5 + LCM-LoRA em Diffusers, somente CPU).
Também há sd15_openvino (modelo INT8), dreamshaper (LCM INT8), ssd1b,
controlnet e ip_adapter, sujeitos ao resultado dos testes da infraestrutura.
Os dois últimos exigem ai_reference (arquivo em public), ai_reference_credit e
ai_reference_rights. A imagem gerada é identificada nos créditos. Para conteúdo
factual, use mídias reais, ou deixe explícito quando a cena é ilustração/reconstrução.
Se a geração falhar, o fluxo tenta mídia licenciada ou sinaliza fallback.
Não são usadas APIs pagas. As imagens podem ser animadas pela edição e pelo
processamento 2.5D existente; este recurso não gera clipes de vídeo por difusão.
Modelos: https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5
https://huggingface.co/latent-consistency/lcm-lora-sdv1-5
https://huggingface.co/OpenVINO/stable-diffusion-v1-5-int8-ov

## Cortes opcionais (AutoClip) e legendas

Para criar o vídeo inteiro, use o workflow RankRush - Criar video como normalmente.
A escolha caption_mode permite auto, off, plain, animated, highlight ou selective.
Em off, não há legenda automática de narração, mesmo se uma cena tiver caption
configurado. Títulos, mapas e textos editoriais explícitos continuam visíveis.
Em selective, apenas textos editoriais aparecem. Auto mantém as regras atuais
do nicho e do pacote, inclusive a configuração por cena.

O workflow RankRush - Criar cortes (AutoClip) só é disparado manualmente.
Informe o ID ou URL de uma execução anterior com o artefato rankrush-manual
(que contém video.mp4), ou um vídeo próprio carregado na pasta inputs/ do repositório.
O repositório é público; utilize arquivos que possam ser públicos.
Escolha 1–10 cortes, duração mínima/máxima (8–90s), idioma, proporção e legenda.
O padrão de cortes é legenda off. Legendas já incorporadas no arquivo-fonte
não podem ser removidas; para cortes sem legenda, gere o vídeo-fonte com off.

O módulo usa tempos do relatório de narração quando disponível, ou Whisper
local para transcrever outros vídeos, identifica frases e ganchos, evita
sobreposição, reenquadra com OpenCV e renderiza os cortes por FFmpeg.
Se não houver trechos suficientes, entrega apenas os cortes encontrados.
O ZIP rankrush-autoclip inclui MP4s, miniaturas, textos de publicação e manifest.json.
Os cortes não são publicados automaticamente.

### Importar vídeos por links

O AutoClip também aceita source_url. Um link público de arquivo baixável (MP4,
MOV, MKV ou WebM) ou de um arquivo individual no Google Drive pode ser usado
diretamente. Para páginas do YouTube, Instagram, TikTok ou Facebook, informe a
página em source_url e o link do arquivo disponibilizado legalmente em download_url.
Use a exportação oficial de um vídeo próprio ou solicite o arquivo ao titular.
O Google Drive deve permitir a visualização e o download sem login. Se uma
página de login ou confirmação for retornada, use outro link de download autorizado.
Não utilize links privados, temporários com chaves, ou arquivos confidenciais:
este é um repositório público e as execuções podem tornar a informação visível.

Escolha rights: own (próprio, com direitos de todos os elementos), permission
(permissão expressa para cortes e uso comercial), cc_by, cc_by_sa (manter a mesma
licença no derivado), cc0 ou public_domain. Informe autor, licença/link e
atribuição em credit quando aplicável. O sistema registra a declaração e a
origem em source-provenance.json e publication.txt; não certifica direitos.
Não há download de páginas sociais sem arquivo autorizado, cookies ou serviços
pagos. Limite de 500 MB e 30 minutos por arquivo.

## Testes de narração e fontes

Em Actions, use **RankRush - Testar vozes Gemini** para gerar amostras
de Algieba, Charon e Achird em português. A opção `languages` testa
as combinações adicionais de idioma e voz; `spanish_female` repete
somente a voz feminina em espanhol. O fluxo manual executa na branch
main e guarda os áudios como artefato. O Gemini usa a chave já cadastrada,
respeita a cota disponível e aplica até duas novas tentativas em caso de
HTTP 429 temporário. O motor local Kokoro pode ser selecionado na fábrica.

Em **RankRush - Testar fontes de midia**, as opções `pixabay` e `nasa`
fazem pesquisas, downloads reais e seleção de mídia com procedência.
O Pixabay usa a chave cadastrada, com respostas em cache por 24 horas.
Nas cenas do pacote editorial, `"provider": "pixabay"` ou
`"provider": "nasa"` priorizam a fonte indicada. A NASA é especialmente
útil para temas científicos; confira os direitos de cada arquivo no
link de procedência antes de publicar. Os créditos seguem nos relatórios
da edição. Pexels requer uma chave própria, e Unsplash ainda não foi
integrado.

## Importação de áudio e roteiro (etapa de entrada)

Em Actions → RankRush - Importar audio ou roteiro, informe um arquivo público
baixável do Drive ou caminho de arquivo em inputs/, o tipo script (PDF/TXT) ou
audio (MP3/WAV/M4A/AAC/OGG/FLAC/Opus) e idioma. O campo brief aceita um segundo
PDF/TXT com direção visual. O repositório é público; use somente conteúdo que
possa ficar público. PDFs digitalizados passam por OCR local quando necessário.

O artefato rankrush-intake contém source-text.txt, visual-direction.txt,
sections.json, intake-report.json e, se houver áudio, narration.wav e
narration-report.json com os tempos das palavras. O texto original do PDF também
é salvo para conferência. Roteiros com blocos temporizados separam a narração das
alternativas e notas editoriais. A próxima etapa gera o plano de cenas a partir
desses arquivos. O renderizador aceita um plano JSON e --intake para preservar
a voz e os tempos do áudio original; --natural-duration preserva o ritmo da TTS.
Marcadores de pausa de pacotes antigos são aceitos, mas deixam de inserir silêncio
artificial. A direção sonora deverá criar tensão através de ambiência contextual.

## Planejamento cronológico (etapa 2)

No workflow de importação, plan=true gera planned-episode.json e scene-plan.json
usando Qwen2.5-1.5B-Instruct em CPU, sem API paga. O usuário informa nicho, formato,
idioma, tema e legendas. O modelo interpreta cada trecho com o contexto do roteiro
inteiro e do documento de direção visual, em uma sequência que preserva cada
palavra da fonte. O plano registra consulta de mídia, descrição explícita do
visual desejado, localização, período, horário, grupo de cenário e enquadramento.
Se a fonte for áudio, os tempos vêm da transcrição original. No PDF, os tempos
definitivos são obtidos após a narração. A seleção e a substituição semântica de
mídia serão acrescentadas nas etapas seguintes. O plano não é um MP4.

## Renderização de um roteiro ou áudio importado

1. Execute **RankRush - Importar audio ou roteiro** com plan=true.
2. Abra a execução concluída e copie o número identificador da URL (depois de /runs/).
3. Execute **RankRush - Renderizar plano importado** com esse identificador.
4. Baixe o artefato rankrush-imported-video com o MP4, storyboard, miniatura,
   créditos, metadados de publicação, relatório de som e quality-report.json.

O áudio importado mantém sua voz e a ordem das palavras; o roteiro escrito usa
a voz escolhida e sua duração natural. A verificação de imagens usa CLIP em CPU.
Se nenhuma mídia licenciada for compatível, tenta uma busca alternativa e pode
gerar uma reconstrução em SD1.5 LCM, com até quatro tentativas por episódio curto. Documentários longos podem usar até 16 tentativas, conforme a quantidade de cenas e os recursos disponíveis. Uma imagem anterior pode ser reutilizada quando passar novamente na validação visual do novo trecho.
O IP-Adapter pode reutilizar uma referência de cenário recorrente, com créditos
registrados. Os modelos trabalham no runner padrão e não exigem API paga.
Imagens geradas são identificadas como ilustrações nos créditos. Examine o
storyboard e os avisos em quality-report.json antes de publicar, especialmente
quando houver criticalIssues ou status needs_review.
