"""Evaluate phoneme alignment against the existing word timeline; never overwrite it."""
import argparse
import json
from pathlib import Path

import whisperx


def segments_from_words(words, max_seconds=12):
    segments = []
    group = []
    for word in words:
        if group and word["end"] - group[0]["start"] > max_seconds:
            segments.append(segment(group))
            group = []
        group.append(word)
    if group:
        segments.append(segment(group))
    return segments


def segment(words):
    return {"start": words[0]["start"], "end": words[-1]["end"],
            "text": " ".join(word["text"] for word in words)}


def review(video, report, limit=None):
    audio = whisperx.load_audio(str(video))
    words = report["words"]
    if limit is not None:
        words = [word for word in words if word["end"] <= limit]
        audio = audio[:int(limit * 16000)]
    if not words:
        raise ValueError("No reference words")
    model, metadata = whisperx.load_align_model(language_code=report["language"], device="cpu")
    result = whisperx.align(segments_from_words(words), model, metadata, audio, "cpu",
                            return_char_alignments=False)
    output_words = result["word_segments"]
    timed = [word for word in output_words if "start" in word and "end" in word]
    invalid = [word for word in timed if word["start"] < 0 or word["end"] < word["start"]]
    return {"sourceWordCount": len(words), "alignedWordCount": len(timed),
            "outputWordCount": len(output_words),
            "timedFraction": round(len(timed) / max(1, len(output_words)), 4),
            "invalidIntervals": len(invalid), "words": output_words,
            "note": "Comparison only; timed fraction does not establish alignment accuracy."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("narration", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=float)
    args = parser.parse_args()
    result = review(args.video, json.loads(args.narration.read_text()), args.limit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print({key: value for key, value in result.items() if key != "words"})


if __name__ == "__main__":
    main()
