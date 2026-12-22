"""Postseason-specific DieNasty report. Bracket lineage and Sleeper scores are authoritative."""
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import html
import json
import math
import os
import statistics

LEAGUE_ID = "1312113845380083712"
SEASON = 2026
VERSION = "playoff-mode-1.0"
ARCHIVE = Path("regular-season.html")

def esc(x):
    return html.escape(str(x), quote=True)

def fmt(x):
    return f"{x:,.2f}"

def dump(path, data):
    path=Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

def score(row):
    value=row.get("custom_points") if row.get("custom_points") is not None else row.get("points")
    if value is None or not math.isfinite(float(value)):
        raise ValueError("Missing or invalid Sleeper score")
    return round(float(value),2)

def row_index(rows, ids):
    if not isinstance(rows,list):
        raise ValueError("Missing matchup response")
    out={int(r["roster_id"]):r for r in rows}
    if len(out)!=len(rows) or not set(out)<=ids:
        raise ValueError("Duplicate or unexpected roster in Sleeper response")
    return out

def actual_pairs(rows):
    groups=defaultdict(list)
    for rid,row in rows.items():
        if row.get("matchup_id") is not None:
            groups[row["matchup_id"]].append(rid)
    if any(len(v)!=2 for v in groups.values()):
        raise ValueError("Malformed Sleeper head-to-head pair")
    return {frozenset(v) for v in groups.values()}

def has_scores(row):
    return bool([p for p in (row.get("starters") or []) if p and p!="0"]) and row.get("points") is not None

def regular_summary(history, ids, start):
    wins={i:0 for i in ids};losses=dict(wins);ties=dict(wins);totals={i:0. for i in ids};expected=dict(totals)
    for week in range(1,start):
        rows=history[week]
        if set(rows)!=ids or len(actual_pairs(rows))!=len(ids)//2:
            raise ValueError("Incomplete regular-season data in week "+str(week))
        points={i:score(r) for i,r in rows.items()}
        if any(not has_scores(r) for r in rows.values()):
            raise ValueError("Missing finalized regular-season lineups")
        for i,v in points.items():
            totals[i]+=v
            expected[i]+=sum(v>points[j] for j in ids if j!=i)/(len(ids)-1)
        for pair in actual_pairs(rows):
            a,b=sorted(pair)
            if points[a]>points[b]:wins[a]+=1;losses[b]+=1
            elif points[b]>points[a]:wins[b]+=1;losses[a]+=1
            else:ties[a]+=1;ties[b]+=1
    order=sorted(ids,key=lambda i:(-wins[i]-.5*ties[i],-totals[i],i))
    return {i:{"wins":wins[i],"losses":losses[i],"ties":ties[i],"points":round(totals[i],2),"expected":round(expected[i],2),"luck":round(wins[i]-expected[i],2),"regular_rank":order.index(i)+1} for i in ids}

def resolve_brackets(raw, history, start, latest, ids):
    """Resolve official bracket lineage; published winners use finalized scores, never projections.
    Sleeper can lag in populating w/l and t1/t2, so resolve documented feeder references.
    """
    result=[]
    for kind,nodes in raw.items():
        if not isinstance(nodes,list) or not nodes:
            raise ValueError("Missing "+kind+" bracket")
        known={};seen=set()
        for n in sorted(nodes,key=lambda x:(int(x["r"]),int(x["m"]))):
            mid=int(n["m"]);rnd=int(n["r"]);week=start+rnd-1
            if mid in seen or rnd<1:raise ValueError("Invalid bracket node")
            seen.add(mid)
            def slot(key):
                direct=n.get(key)
                ref=n.get(key+"_from") or (direct if isinstance(direct,dict) else None)
                if isinstance(direct,dict):direct=None
                if direct is not None:
                    direct=int(direct)
                    if direct not in ids:raise ValueError("Unknown bracket roster")
                derived=None;label=None
                if ref:
                    if len(ref)!=1 or next(iter(ref)) not in ("w","l"):raise ValueError("Unknown bracket feeder")
                    side,source=next(iter(ref.items()));source=int(source)
                    if source not in known:raise ValueError("Bracket feeder precedes source")
                    derived=known[source]["winner" if side=="w" else "loser"]
                    label=("Winner" if side=="w" else "Loser")+f" of match {source}"
                    if direct is not None and derived is not None and direct!=derived:
                        raise ValueError("Sleeper bracket feeder conflicts with resolved participant")
                return direct if direct is not None else derived,label
            a,af=slot("t1");b,bf=slot("t2")
            if a is not None and a==b:raise ValueError("Roster paired with itself")
            row={"kind":kind,"id":mid,"round":rnd,"week":week,"placement":n.get("p"),"a":a,"b":b,"a_from":af,"b_from":bf,"winner":None,"loser":None,"a_score":None,"b_score":None}
            if week<=latest:
                if a is None or b is None:raise ValueError("Unresolved completed bracket matchup")
                rows=history.get(week,{})
                if a not in rows or b not in rows or frozenset((a,b)) not in actual_pairs(rows):
                    raise ValueError("Bracket does not match Sleeper head-to-head pair")
                if not has_scores(rows[a]) or not has_scores(rows[b]):
                    raise ValueError("Completed bracket missing counted lineup")
                pa,pb=score(rows[a]),score(rows[b]);row.update(a_score=pa,b_score=pb)
                official=n.get("w");official_l=n.get("l")
                if official is not None:
                    official=int(official)
                    if official not in (a,b):raise ValueError("Invalid official winner")
                    if pa!=pb and official!=(a if pa>pb else b):raise ValueError("Official bracket winner conflicts with score")
                    winner=official
                elif pa!=pb:winner=a if pa>pb else b
                else:raise ValueError("Tied match awaiting Sleeper tiebreak")
                loser=b if winner==a else a
                if official_l is not None and int(official_l)!=loser:raise ValueError("Invalid official loser")
                row.update(winner=winner,loser=loser)
            known[mid]=row;result.append(row)
    for week in range(start,latest+1):
        scheduled=[n for n in result if n["week"]==week]
        scheduled_ids=[i for n in scheduled for i in (n["a"],n["b"])]
        if len(scheduled_ids)!=len(set(scheduled_ids)):raise ValueError("Duplicate team in playoff round")
        if {frozenset((n["a"],n["b"])) for n in scheduled}!=actual_pairs(history[week]):
            raise ValueError("Sleeper bracket and matchup endpoint disagree for week "+str(week))
    return result

def title_path(n):
    return n["kind"]=="championship" and n["placement"] in (None,1)

def match_label(n):
    if n["kind"]=="toilet":
        return "Toilet Bowl final" if n["placement"]==1 else "Consolation placement" if n["placement"] is not None else "Toilet Bowl matchup"
    if n["placement"]==1:return "Championship final"
    if n["placement"] is not None:return f"{n['placement']}{'rd' if n['placement']==3 else 'th'} place"
    return "Championship quarterfinal" if n["round"]==1 else "Championship semifinal"

def team_state(rid, bracket, start, latest):
    current=next((n for n in bracket if n["week"]==latest and rid in (n["a"],n["b"])),None)
    upcoming=next((n for n in bracket if n["week"]==latest+1 and rid in (n["a"],n["b"])),None)
    if current:
        won=current["winner"]==rid
        if title_path(current):
            status=("Champion" if current["placement"]==1 else "Advanced") if won else ("Runner-up" if current["placement"]==1 else "Eliminated from title race")
        elif current["kind"]=="toilet":
            status="Toilet Bowl win" if won else "Toilet Bowl loss"
        else:status="Placement win" if won else "Placement loss"
        foe=current["b"] if rid==current["a"] else current["a"]
        return {"status":status,"result":"WIN" if won else "LOSS","opponent":foe,"match":current,"next_match":upcoming}
    # True first-round bye only for an already-identified next-round title participant.
    bye=latest==start and upcoming is not None and title_path(upcoming)
    return {"status":"First-round bye" if bye else "No scheduled matchup","result":"BYE" if bye else "NO MATCHUP","opponent":None,"match":None,"next_match":upcoming}

def player_detail(row, players):
    ids=[str(p) for p in row.get("starters",[]) if p and p!="0"]
    points=row.get("players_points") or {}
    leaders=[]
    for p in ids:
        entry=players.get(p) or {}
        name=entry.get("full_name") or " ".join([entry.get("first_name") or "",entry.get("last_name") or ""]).strip()
        if not name or p not in points:raise ValueError("Incomplete counted player names/scores")
        leaders.append({"name":name,"position":entry.get("position") or "UNKNOWN","points":round(float(points[p]),2)})
    if len(leaders)<2:raise ValueError("Insufficient counted players")
    leaders.sort(key=lambda p:(-p["points"],p["name"]))
    pos=defaultdict(float)
    for p in leaders:pos[p["position"]]+=p["points"]
    return {"top_five":leaders[:5],"all_players":leaders,"position_points":{k:round(v,2) for k,v in pos.items()},
            "top_three_share_pct":round(100*sum(p["points"] for p in leaders[:3])/score(row),1) if score(row)>0 else None}

def form_estimate(rid, history, start, latest):
    regular=[score(history[w][rid]) for w in range(1,start)]
    recent=[score(history[w][rid]) for w in range(max(1,latest-2),latest+1) if rid in history[w] and has_scores(history[w][rid])]
    return round(.5*statistics.mean(regular)+.5*statistics.mean(recent),2)

def award_facts(facts, states):
    """Unique awards optimized across all scored managers; match-only awards never go to byes."""
    ids=[f["roster_id"] for f in facts];by={f["roster_id"]:f for f in facts}; candidates={}
    def add(i,key,title,emoji,metric,criterion,receipts,bonus=0):
        candidates.setdefault(key,[]).append((i,metric,bonus,title,emoji,criterion,receipts))
    for i,f in by.items():
        s=f["weekly_points"];rank=f["weekly_rank"];d=f["counted_best_ball"];top=d["top_five"][0]
        status=states[i]["status"];res=f["result"];m=states[i]["match"];rec=[("Week points",fmt(s)),("Scoring rank",f"#{rank}"),("Regular-season points",fmt(f["season_total_points"]))]
        delta=round(s-f["three_week_scores"][-2]["points"],2) if len(f["three_week_scores"])>1 else 0
        three=round(sum(p["points"] for p in d["top_five"][:3]),2)
        depth=round(s-three,2);share=round(top["points"]/s*100,1) if s>0 else 0
        qb=d["position_points"].get("QB",0);weekly=f["weekly_allplay_wins"]
        add(i,"nuclear","Postseason Nuclear Warhead","💣",s,"High weekly score",rec,15)
        add(i,"backpack","Backpack MVP","🎒",share,"High share of points from the leading counted player",[(top["name"],fmt(top["points"])),("Share",f"{share:.1f}%"),("Week points",fmt(s))],10)
        add(i,"depth","Depth Merchant","🧠",depth,"Counted points outside the top three",[("Outside top three",fmt(depth)),("Top three",fmt(three)),("Week points",fmt(s))])
        add(i,"brick","Brick Squad","🧱",-three,"Low combined points from top three counted players",[("Top three",fmt(three)),("Week points",fmt(s)),("Scoring rank",f"#{rank}")])
        add(i,"stinker","Postseason Stinker","🗑️",-s,"Low weekly score",rec,3)
        add(i,"qb","QB Factory","🐐",qb,"Combined counted QB scoring",[("QB points",fmt(qb)),("Week points",fmt(s)),("Scoring rank",f"#{rank}")])
        add(i,"bounce","Plot Twist","🎬",delta,"Weekly scoring change versus previous available scored week",[("Previous score",fmt(s-delta)),("Point change",fmt(delta)),("Week points",fmt(s))])
        add(i,"baseline","Certified Franchise","📜",f["season_total_points"],"Regular-season scoring strength",rec)
        add(i,"spike","Spike Week Demon","🎆",sum(p["points"]>=20 for p in d["all_players"]),"Counted players with at least 20 points",[("20+ scorers",str(sum(p["points"]>=20 for p in d["all_players"]))),("Week points",fmt(s)),("All-play wins",str(weekly))])
        add(i,"rank","Scoreboard Auditor","📊",weekly,"Weekly all-play wins",[("All-play wins",str(weekly)),("Scoring rank",f"#{rank}"),("Week points",fmt(s))])
        if res=="BYE":add(i,"bye","Bye Week Bandit","🏖️",s,"Scored on a confirmed championship bye, no H2H result",rec,95)
        if m:
            margin=abs(f["weekly_matchup_margin"]);mr=[("Margin",fmt(margin)),("Week points",fmt(s)),("Opponent points",fmt(f["opponent_points"]))]
            if title_path(m) and res=="WIN":add(i,"advance","Ticket Puncher","🎟️",margin,"Won a championship-track matchup",mr,80)
            if title_path(m) and res=="LOSS":add(i,"choke","Choke Artist","🪦",margin,"Lost a championship-track matchup; no claim about specific cause",mr,80)
            if m["kind"]=="toilet":add(i,"toilet","Toilet Bowl Terrorist","🚽",s,"High scoring in a Toilet Bowl matchup",mr,75)
            add(i,"cardiac","Cardiac Arrest","🫀",-margin,"Close actual head-to-head result",mr,12)
            if res=="WIN":add(i,"execution","Public Execution","🪓",margin,"Large actual victory margin",mr,10)
    dp={0:(0,[])}
    for key,rows in candidates.items():
        lo=min(x[1] for x in rows);hi=max(x[1] for x in rows)
        nxt=dict(dp)
        for mask,(v,choices) in dp.items():
            for row in rows:
                i,metric,bonus,*_=row;bit=1<<ids.index(i)
                if mask&bit:continue
                strength=(metric-lo)/(hi-lo) if hi>lo else .5
                value=v+75*strength+bonus
                if mask|bit not in nxt or value>nxt[mask|bit][0]:
                    nxt[mask|bit]=(value,choices+[(key,row)])
        dp=nxt
    chosen=dp[(1<<len(ids))-1][1];out=[]
    for key,row in chosen:
        i,metric,bonus,title,emoji,criterion,receipts=row
        f=by[i]
        ctx={**f,"name":f["manager"],"award_id":key,"award":title,"criterion":criterion,
             "criterion_rank_among_eligible":1+sum(x[1]>metric for x in candidates[key]),
             "eligible_managers":len(candidates[key]),"required_receipts":[{"label":a,"value":b} for a,b in receipts]}
        out.append(({"roster_id":i,"name":f["manager"],"award_id":key,"award":title,"emoji":emoji},ctx))
    return out

def make_facts(ids,teams,history,regular,states,players,start,latest):
    rows=history[latest];scored={i:score(r) for i,r in rows.items() if has_scores(r)}
    if not scored:raise ValueError("No scored playoff rosters")
    facts=[]
    for i,s in sorted(scored.items(),key=lambda pair:(-pair[1],pair[0])):
        st=states[i];r=regular[i];foe=st["opponent"];up=st["next_match"]
        upcoming_foe=(up["b"] if up["a"]==i else up["a"]) if up else None
        future=[{"week":w,"points":score(history[w][i])} for w in range(max(1,latest-2),latest+1) if i in history[w] and has_scores(history[w][i])]
        d=player_detail(rows[i],players)
        f={"roster_id":i,"manager":teams[i],"season":SEASON,"week":latest,"report_mode":"playoff",
           "result":st["result"],"opponent":teams[foe] if foe is not None else None,"weekly_points":s,
           "opponent_points":scored[foe] if foe is not None else None,
           "weekly_rank":1+sum(v>s for v in scored.values()),"scored_manager_count":len(scored),
           "weekly_allplay_wins":sum(v<s for v in scored.values()),"weekly_allplay_losses":sum(v>s for v in scored.values()),
           "weekly_allplay_ties":sum(v==s for v in scored.values())-1,
           "season_record":f"{r['wins']}-{r['losses']}"+(f"-{r['ties']}" if r["ties"] else ""),
           "season_total_points":r["points"],"season_points_rank":1+sum(x["points"]>r["points"] for x in regular.values()),
           "scoring_deserved_wins":r["expected"],"actual_wins":r["wins"],"schedule_luck_wins":r["luck"],
           "regular_season_through_week":start-1,"three_week_scores":future,"counted_best_ball":d,
           "weekly_matchup_margin":round(s-scored[foe],2) if foe is not None else None,
           "postseason":{"status":st["status"],"round":latest-start+1,"match_label":match_label(st["match"]) if st["match"] else None,
                         "next_match":match_label(up) if up else None,"next_opponent":teams[upcoming_foe] if upcoming_foe is not None else None}}
        facts.append(f)
    return facts

def render(teams,regular,bracket,states,facts,awards,stories,snapshot,start,latest,estimate,now):
    from playoff_theme import render as render_theme
    return render_theme(teams,regular,bracket,states,facts,awards,stories,snapshot,start,latest,estimate,now)

def build(api,league,users,rosters,state):
    import awardz_v2
    from production_writers_room import generate as generate_stories
    from build_nfl_reality import build as nfl_build
    settings=league["settings"];start=int(settings["playoff_week_start"])
    if int(settings.get("playoff_round_type",0))!=0:raise ValueError("Multiweek playoff rounds require separate handling")
    if str(league.get("season"))!=str(SEASON):raise ValueError("Unexpected season")
    names={u["user_id"]:u.get("metadata",{}).get("team_name") or u.get("display_name") or "Unknown" for u in users}
    teams={int(r["roster_id"]):names.get(r.get("owner_id"),"Roster "+str(r["roster_id"])) for r in rosters}
    ids=set(teams)
    if len(ids)!=10:raise ValueError("Expected ten DieNasty rosters")
    raw={"championship":api(f"/league/{LEAGUE_ID}/winners_bracket"),"toilet":api(f"/league/{LEAGUE_ID}/losers_bracket")}
    if not all(isinstance(b,list) and b for b in raw.values()):raise ValueError("Playoff brackets unavailable")
    end=start+max(int(n["r"]) for b in raw.values() for n in b)-1
    latest=min(end,int(state["week"])-1)
    if league.get("status")=="complete" and int(settings.get("last_scored_leg",0))>=end:latest=end
    if latest<start:raise ValueError("First playoff round not yet finalized")
    if "last_scored_leg" in settings and int(settings["last_scored_leg"])<latest:
        raise ValueError("Sleeper has not scored latest required playoff week")
    history={week:row_index(api(f"/league/{LEAGUE_ID}/matchups/{week}"),ids) for week in range(1,latest+1)}
    regular=regular_summary(history,ids,start)
    bracket=resolve_brackets(raw,history,start,latest,ids)
    states={i:team_state(i,bracket,start,latest) for i in ids}
    players=api("/players/nfl")
    facts=make_facts(ids,teams,history,regular,states,players,start,latest)
    estimate={i:form_estimate(i,history,start,latest) for i in ids}
    if not ARCHIVE.exists():
        old=Path("index.html").read_text(encoding="utf-8")
        if f"WEEK {start-1}<br>IS UNWELL" not in old:raise ValueError("Cannot freeze missing final regular-season report")
        ARCHIVE.write_text(old,encoding="utf-8")
    archive=Path("data/playoff")/f"{SEASON}_{latest}.json"
    evidence={"version":VERSION,"season":SEASON,"week":latest,"start":start,"end":end,"teams":teams,
              "regular":regular,"bracket":bracket,"facts":facts,"estimates":estimate}
    # Deterministic award assignment followed by existing independent writer/editor gate.
    pairs=award_facts(facts,states)
    awards_out=awardz_v2.write_blurbs(latest,[f for _,f in pairs])
    awards=[dict(a,**awards_out[a["roster_id"]]) for a,_ in pairs]
    dump(f"data/awardz/{SEASON}_{latest}.json",{"season":SEASON,"week":latest,"mode":"playoff","awards":awards})
    narrative=generate_stories(latest,facts)
    stories=narrative["managers"]
    if {s["roster_id"] for s in stories}!={f["roster_id"] for f in facts}:raise ValueError("Missing approved playoff stories")
    nfl_build(latest)
    snapshot=json.loads(Path(f"data/nfl_week_{SEASON}_{latest}.json").read_text())
    if snapshot.get("week")!=latest or snapshot.get("season")!=SEASON or len(snapshot.get("players",[]))!=3:
        raise ValueError("NFL snapshot mismatch")
    now=datetime.now(ZoneInfo("America/Chicago")).strftime("%B %d, %Y at %I:%M %p CT")
    reviewed_facts=json.loads(Path("editorial_preview/facts.json").read_text(encoding="utf-8"))
    evidence.update(award_facts=[f for _,f in pairs],reviewed_story_facts=reviewed_facts,generated_at=now)
    dump(archive,evidence)
    content=render(teams,regular,bracket,states,facts,awards,stories,snapshot,start,latest,estimate,now)
    old_status=Path("data/report_status.json")
    if old_status.exists() and json.loads(old_status.read_text()).get("week",0)>latest:raise ValueError("Existing report is newer")
    # Only after all approvals and data checks have succeeded.
    Path("index.html").write_text(content,encoding="utf-8")
    dump(old_status,{"season":SEASON,"week":latest,"mode":"playoff","playoff_version":VERSION,"generated_at":now,
        "awards":len(awards),"awardz_version":awardz_v2.VERSION,"award_blurbs_approved":len(awards),
        "team_stories":len(stories),"editorial_version":narrative["editorial"]["version"],"editorial_approved":True,
        "nfl_cards":3,"nfl_source":snapshot.get("source"),"manager_ids":sorted(ids),"scored_manager_ids":sorted(f["roster_id"] for f in facts),
        "completed_weeks":list(range(1,latest+1)),"playoff_start":start,"playoff_end":end})
    print(f"Generated DieNasty playoff mode week {latest}, {len(facts)} scored teams and {len(awards)} approved Awardz",flush=True)
