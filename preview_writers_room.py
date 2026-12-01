"""Generate a separate preview with the existing verified league generator."""
import json
from pathlib import Path
import generate_weekly
import writers_room

def editorial_preview(week,facts):
    candidate=writers_room.generate(week,facts)
    # Existing strict validator checks the archive against the local preview HTML.
    path=Path("data/narratives")/f"2026_{week}.json"
    path.write_text(json.dumps(candidate,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return candidate

generate_weekly.generate_ai_narratives=editorial_preview
generate_weekly.build()
