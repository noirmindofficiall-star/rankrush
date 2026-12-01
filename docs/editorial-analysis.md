# Análise editorial de referências

A análise em CPU mede cortes com PySceneDetect (BSD-3-Clause), semelhança
visual com DINOv2 Small (Apache-2.0), descrição visual com Florence-2 Base
(MIT) e energia sonora com Librosa (ISC). Não utiliza APIs pagas.

Em Actions, use RankRush - Analise editorial com o ID de uma execução e o
nome de um artefato autorizado que contenha video.mp4. A saída contém
perfis JSON, sem republicar o vídeo. O vídeo reprovado do Cravo Lelê é
uma referência negativa, não um padrão artístico a ser imitado.

As métricas de semelhança e descrições não são aprovação artística.
Elas permitem identificar repetições, estimar ritmo e comparar cenas
com a narração. A análise da mixagem não identifica pausas de fala
isoladamente. O pipeline existente já usa Librosa e faster-whisper;
WhisperX deve ser validado em ambiente separado antes de substituir
o alinhamento, para preservar a compatibilidade.

Referências oficiais:
- https://github.com/Breakthrough/PySceneDetect
- https://huggingface.co/facebook/dinov2-small
- https://huggingface.co/microsoft/Florence-2-base
- https://huggingface.co/florence-community/Florence-2-base
- https://librosa.org/
- https://github.com/m-bain/whisperX
