"""Independent postseason publish gate, preserving the same review thresholds."""
from pathlib import Path
import html
import hashlib
import json
import math
import re
import sys
import awardz_v2
import writers_room
from playoff_report import VERSION, LEAGUE_ID

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def validate():
    status=read("data/report_status.json")
    week=status["week"];season=status["season"]
    evidence=read(f"data/playoff/{season}_{week}.json")
    awards=read(f"data/awardz/{season}_{week}.json")
    narrative=read(f"data/narratives/{season}_{week}.json")
    nfl=read(f"data/nfl_week_{season}_{week}.json")
    page=Path("index.html").read_text(encoding="utf-8")
    archived=Path("regular-season.html").read_text(encoding="utf-8")
    ids=set(status["manager_ids"]);scored=set(status["scored_manager_ids"])
    facts={f["roster_id"]:f for f in evidence["facts"]}
    af={f["roster_id"]:f for f in evidence["award_facts"]}
    rf={f["roster_id"]:f for f in evidence["reviewed_story_facts"]}
    story_hash=hashlib.sha256(json.dumps(sorted(rf.values(),key=lambda f:f["roster_id"]),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    cards=awards["awards"];stories=narrative["managers"];ed=narrative["editorial"]
    reviews=writers_room.grade(ed,sorted(scored))
    teams={int(i):v for i,v in evidence["teams"].items()}
    matches=[n for n in evidence["bracket"] if n["week"]==week]
    all_nodes=evidence["bracket"]
    pairs={i:n for n in matches for i in (n["a"],n["b"])}
    esc=lambda s:html.escape(str(s),quote=True)
    checks={
        "postseason report version and season": status["mode"]=="playoff" and status["playoff_version"]==VERSION and evidence["version"]==VERSION and season==evidence["season"]==2026 and week==evidence["week"],
        "complete ten-team league and scored roster coverage":len(ids)==10 and ids==set(teams)=={int(x) for x in evidence["regular"]} and bool(scored) and scored==set(facts)==set(af) and scored<=ids,
        "current completed round": evidence["start"]==status["playoff_start"] and evidence["end"]==status["playoff_end"] and evidence["start"]<=week<=evidence["end"] and status["completed_weeks"]==list(range(1,week+1)),
        "actual bracket pair coverage": len(pairs)==2*len(matches) and set(pairs)<=scored and all(n["winner"] in (n["a"],n["b"]) and n["loser"] in (n["a"],n["b"]) and n["winner"]!=n["loser"] and facts[n["a"]]["weekly_points"]==n["a_score"] and facts[n["b"]]["weekly_points"]==n["b_score"] for n in matches),
        "no phantom opponents or wins": all((f["opponent"]==teams[pairs[i]["b"] if pairs[i]["a"]==i else pairs[i]["a"]] and f["result"]==("WIN" if pairs[i]["winner"]==i else "LOSS")) if i in pairs else (f["opponent"] is None and f["opponent_points"] is None and f["weekly_matchup_margin"] is None and f["result"] in ("BYE","NO MATCHUP")) for i,f in facts.items()),
        "all-play comparison":all(f["weekly_allplay_wins"]==sum(g["weekly_points"]<f["weekly_points"] for g in facts.values()) and f["weekly_allplay_losses"]==sum(g["weekly_points"]>f["weekly_points"] for g in facts.values()) and f["weekly_allplay_ties"]==sum(g["weekly_points"]==f["weekly_points"] for g in facts.values())-1 for f in facts.values()),
        "regular-season records frozen": all(f["regular_season_through_week"]==evidence["start"]-1 and f["season_total_points"]==evidence["regular"][str(i)]["points"] and f["actual_wins"]==evidence["regular"][str(i)]["wins"] and f["schedule_luck_wins"]==evidence["regular"][str(i)]["luck"] for i,f in facts.items()) and f"WEEK {evidence['start']-1}<br>IS UNWELL" in archived and "Total Season Lucky Dawg Rankings" in archived,
        "official bracket sections and match cards": {n["kind"] for n in all_nodes}=={"championship","toilet"} and page.count('data-bracket=')==len(all_nodes) and all(f'data-bracket="{n["kind"]}" data-match="{n["id"]}" data-week="{n["week"]}"' in page for n in all_nodes),
        "postseason award coverage": awards["season"]==season and awards["week"]==week and awards["mode"]=="playoff" and len(cards)==len(scored)==len({a["award_id"] for a in cards}) and {a["roster_id"] for a in cards}==scored,
        "award mechanical and independent editorial gates": all(a["award_editorial"]["approved"] is True and a["award_editorial"]["version"]==awardz_v2.VERSION and a["award_editorial"]["fact_hash"]==awardz_v2.hash_data(af[a["roster_id"]]) and awardz_v2.approved(a["blurb"],a["award_editorial"]["review"],af[a["roster_id"]]) and len(a["receipts"])==3 for a in cards),
        "rendered award copy and receipts":page.count('data-award-id=')==len(cards) and all(esc(a["blurb"]) in page and all(esc(c["value"]) in page and esc(c["label"]) in page for c in a["receipts"]) for a in cards),
        "all roster cards and approved scored-team commentary": page.count('data-team=')==len(ids) and page.count('class="story-headline"')==len(scored) and len(stories)==len(scored) and {s["roster_id"] for s in stories}==scored and all(all(esc(s[k]) in page for k in writers_room.FIELDS) for s in stories),
        "independent team story editorial gates": ed["approved"] is True and ed["version"]==writers_room.VERSION and ed["season"]==season and ed["week"]==week and ed["fact_hash"]==story_hash and set(rf)==scored and all(all(rf[i].get(k)==v for k,v in f.items()) for i,f in facts.items()) and all(r["total"]>=85 and r["factual_errors"]==[] for r in reviews.values()) and all(not writers_room.mechanical(s,rf[s["roster_id"]]) for s in stories),
        "verified NFL cards": nfl["season"]==season and nfl["week"]==week and len(nfl["players"])==3 and {p["kind"] for p in nfl["players"]}=={"receiving","rushing","passing"} and all(len(p["metrics"])==4 and esc(p["name"]) in page for p in nfl["players"]) and page.count("data-nfl-kind=")==3,
        "freshness and archive navigation":status["awards"]==status["award_blurbs_approved"]==status["team_stories"]==len(scored) and status["editorial_approved"] is True and status["nfl_cards"]==3 and status["awardz_version"]==awardz_v2.VERSION and status["editorial_version"]==writers_room.VERSION and 'id="report-freshness"' in page and 'href="regular-season.html"' in page and LEAGUE_ID in page and page.strip().endswith("</html>")
    }
    for k,v in checks.items(): print(("PASS " if v else "FAIL ")+k)
    if not all(checks.values()):raise SystemExit("Playoff publish gate failed; retaining prior live site.")

if __name__=="__main__":validate()
