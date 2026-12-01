"""Split a structured imported script into independent planning blocks and join them."""
import argparse
import json
from pathlib import Path

from episode import validate

def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def split(intake, blocks):
    sections = json.loads((intake / "sections.json").read_text())
    source = (intake / "source-text.txt").read_text()
    brief = (intake / "visual-direction.txt").read_text()
    if " ".join(s["narration"] for s in sections).split() != source.split():
        raise ValueError("Sections differ from source text")
    for index, section in enumerate(sections, 1):
        folder = blocks / str(index)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "source-text.txt").write_text(section["narration"], encoding="utf-8")
        (folder / "visual-direction.txt").write_text(brief, encoding="utf-8")
        write_json(folder / "sections.json", [section])
    print(f"Prepared {len(sections)} independent planning blocks")

def combine(intake, plans):
    source = (intake / "source-text.txt").read_text()
    sections = json.loads((intake / "sections.json").read_text())
    package = None
    rows, reports, sources = [], [], []
    word_offset = 0
    mapped_locations = set()
    for index, section in enumerate(sections, 1):
        folder = plans / f"cravo-plan-{index}"
        block = json.loads((folder / "planned-episode.json").read_text())
        report = json.loads((folder / "scene-plan.json").read_text())
        if package is None:
            package = block
        if block["settings"] != package["settings"]:
            raise ValueError("Planning settings differ across blocks")
        if " ".join(row["narration"] for row in block["episode"]["scenes"]).split() != section["narration"].split():
            raise ValueError(f"Block {index} changed the original narration")
        for row, scene in zip(block["episode"]["scenes"], report["scenes"]):
            row = dict(row)
            if row.get("map_country"):
                key = (row["map_country"], row.get("map_label", ""))
                if key in mapped_locations:
                    for field in ("map_country", "map_point", "map_label"):
                        row.pop(field, None)
                else:
                    mapped_locations.add(key)
            rows.append(row)
            reports.append({**scene, "id": len(rows),
                            "startWord": scene["startWord"] + word_offset,
                            "endWord": scene["endWord"] + word_offset})
        word_offset += len(section["narration"].split())
        sources.extend(block["episode"].get("sources", []))
    if " ".join(row["narration"] for row in rows).split() != source.split():
        raise ValueError("Combined narration differs from source")
    package["episode"]["scenes"] = rows
    package["episode"]["sources"] = list(dict.fromkeys(sources))
    validate(package["settings"], package["episode"])
    write_json(intake / "planned-episode.json", package)
    write_json(intake / "scene-plan.json", {"model": "Qwen2.5 local per block",
        "sceneCount": len(rows), "originalWordCount": len(source.split()),
        "preservedWords": True, "scenes": reports})
    print(f"Combined {len(rows)} scenes with all {len(source.split())} original words")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("split", "combine"))
    parser.add_argument("--intake", type=Path, default=Path("out/intake"))
    parser.add_argument("--blocks", type=Path, default=Path("out/blocks"))
    parser.add_argument("--plans", type=Path, default=Path("out/plans"))
    args = parser.parse_args()
    if args.command == "split":
        split(args.intake, args.blocks)
    else:
        combine(args.intake, args.plans)
