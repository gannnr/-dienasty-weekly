"""Publish only approved GBSN articles; retain approved archive across weekly retries."""
import json
from pathlib import Path
import writers_room

def generate(week,facts):
    candidate=writers_room.generate(week,facts)
    editorial=candidate.get("editorial",{})
    if editorial.get("approved") is not True or editorial.get("week")!=week:
        raise RuntimeError("Writers Room did not approve this report week")
    path=Path("data/narratives")/f"2026_{week}.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(candidate,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return candidate
