"""Test actual CPU language model planning and exact order of the supplied words."""
import json
from pathlib import Path
import tempfile
from plan_input import plan, LocalDirector, chunks, parse_json_array

def main():
    with tempfile.TemporaryDirectory() as root:
        root=Path(root)
        narrative="Uma fazenda antiga tinha curral e cercas de madeira no interior de Alagoas. Na madrugada, o vento soprava entre os arbustos densos do matagal."
        (root/"source-text.txt").write_text(narrative,encoding="utf-8")
        (root/"visual-direction.txt").write_text("Realistic empty locations. Dark night. Dense undergrowth. Rural Brazilian farm. No artificial narration pauses.",encoding="utf-8")
        settings={"theme":"A fazenda e a mata","niche":"terror_misterios","language":"pt","country":"Brasil","format":"16:9","voice":"male","duration":60,"caption_mode":"off"}
        package,report=plan(root,settings,LocalDirector())
        scenes=package["episode"]["scenes"]
        assert " ".join(s["narration"] for s in scenes)==narrative
        assert report["preservedWords"] and report["sceneCount"]>=2
        assert all(s.get("expected_visual") and s.get("visual_group") and "pause_after" not in s for s in scenes)
        assert any(any(x in s["query"].lower() for x in ("farm","cattle","rural","barn","corral")) for s in scenes), scenes
        assert any(any(x in s["query"].lower() for x in ("forest","bush","vegetation","undergrowth","scrub","woods","shrub","jungle","foliage")) for s in scenes), scenes
        assert any(s["time_of_day"] == "dawn" for s in scenes if "madrugada" in s["narration"]), scenes
        print(json.dumps(report,ensure_ascii=False))
        timed=[{"text":word,"start":i*.4,"end":i*.4+.35} for i,word in enumerate(narrative.split())]
        parts=chunks(narrative,timed,30)
        assert parts[0]["startSeconds"]==0 and parts[-1]["endSeconds"]==timed[-1]["end"]
        assert " ".join(p["text"] for p in parts)==narrative
        assert parse_json_array('Output: [{"id":1}]')==[{"id":1}]
    print("Actual local model, context fields, and chronological preservation passed.")

if __name__=="__main__":
    main()
