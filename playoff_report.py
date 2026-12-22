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

CSS="""<style>
:root{color-scheme:dark;--bg:#0a101b;--panel:#131d2c;--line:#2b3b51;--muted:#a8b5c6;--gold:#f5c969;--green:#6ce4a9;--red:#ff8395}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#f3f6fc;font:15px/1.55 system-ui,-apple-system,sans-serif}main{max-width:1060px;margin:auto;padding:22px 18px 65px}a{color:#a8d2ff}p{color:#b9c6d6;margin:6px 0 12px}h1{font-size:clamp(44px,8vw,88px);letter-spacing:-.07em;line-height:.95;margin:22px 0 12px}h2{font-size:clamp(22px,4vw,32px);letter-spacing:-.035em;margin:40px 0 8px}h3{margin:0 0 8px;font-size:18px;line-height:1.25}.hero{padding:26px 23px;background:radial-gradient(ellipse at top right,#443b25,#172335 55%,#121a28);border:1px solid #786236;border-radius:24px}.hero img{width:58px;height:58px;object-fit:cover;border-radius:13px;float:right}.eyebrow,.small{font-size:12px;color:var(--muted)}.eyebrow{color:var(--gold);font-weight:900;letter-spacing:.12em}.hero strong{color:var(--gold)}.nav{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}.nav a{background:#1c2b40;border:1px solid var(--line);border-radius:99px;padding:6px 12px;text-decoration:none;font-size:13px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.card{background:var(--panel);border:1px solid var(--line);border-radius:17px;padding:15px;margin:10px 0}.grid .card{margin:0}.label{font-size:11px;text-transform:uppercase;font-weight:850;letter-spacing:.06em;color:var(--gold)}.bracket{display:grid;gap:12px;grid-template-columns:repeat(var(--cols),minmax(0,1fr));align-items:start}.round{min-width:0}.round-title{font-size:12px;font-weight:850;letter-spacing:.04em;color:var(--muted);margin-bottom:9px}.match{border:1px solid var(--line);border-radius:13px;overflow:hidden;margin:0 0 11px;background:#101926}.match .label{display:block;padding:9px 11px;border-bottom:1px solid var(--line);font-size:10px}.team{display:flex;justify-content:space-between;gap:8px;padding:10px;font-size:13px;font-weight:750;overflow-wrap:anywhere}.team+.team{border-top:1px solid #273448}.team b{white-space:nowrap}.team.winner{background:#173a2e;color:var(--green)}.team.pending{color:var(--muted)}.match small{display:block;padding:5px 10px;color:var(--muted)}.seed{color:var(--muted);font-size:11px;font-weight:600}.gold{color:var(--gold)}.green{color:var(--green)}.red{color:var(--red)}.number{font-size:28px;font-weight:900;letter-spacing:-.03em}.chips{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}.chip{background:#202e42;border-radius:9px;padding:9px;overflow-wrap:anywhere}.chip b{display:block;font-size:15px}.chip small{color:var(--muted);font-size:11px}.award{border-top:3px solid var(--gold)}.award .emoji{font-size:30px}.award p{font-size:14px}.story-headline{font-size:19px;margin:12px 0}.story p{margin:10px 0}.story summary{cursor:pointer;font-weight:800;list-style:none;display:flex;justify-content:space-between;gap:8px}.story summary span:last-child{color:var(--gold);white-space:nowrap}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;font-size:11px;color:var(--muted)}th,td{padding:9px 8px;border-bottom:1px solid var(--line);white-space:nowrap}.bar-track{background:#26364b;border-radius:4px;height:6px;overflow:hidden;min-width:45px}.bar-track i{display:block;height:100%;background:var(--gold);border-radius:4px}footer{color:var(--muted);font-size:12px;margin-top:36px}.status{font-size:12px;color:var(--muted)}@media(max-width:700px){.bracket{grid-template-columns:1fr}.round{border-left:2px solid #334661;padding-left:12px}.grid{grid-template-columns:1fr}.hero{padding:21px 17px}.hero img{width:46px;height:46px}th,td{padding:8px 5px}}
</style>"""

def render(teams,regular,bracket,states,facts,awards,stories,snapshot,start,latest,estimate,now):
    by={f["roster_id"]:f for f in facts};ranked=sorted(facts,key=lambda f:(f["weekly_rank"],f["roster_id"]))
    end=max(n["week"] for n in bracket);round_name="Championship week" if latest==end else ("Quarterfinals" if latest==start else "Semifinals")
    active=[n for n in bracket if n["week"]==latest and n["winner"] is not None]
    playoffs=[n for n in active if title_path(n)]
    high=ranked[0];parts=[f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DieNasty | Playoff Mode · Week {latest}</title>{CSS}</head><body><main data-mode="playoff" data-week="{latest}">',
        f'<section class="hero"><img src="assets/league-logo.png" alt="DieNasty logo"><div class="eyebrow">DIENASTY 4 LYFE · POSTSEASON</div><h1>PLAYOFF<br>MODE.</h1><p><strong>Week {latest} · {round_name}</strong> — best ball, maximum emotional damage.</p><p class="small">Finalized Sleeper scores · Updated {esc(now)}</p></section>',
        '<nav class="nav"><a href="#championship">Championship</a><a href="#toilet">Toilet Bowl</a><a href="#previews">Next round</a><a href="#awardz">Awardz</a><a href="#stories">Team reports</a><a href="regular-season.html">Regular-season archive</a></nav>',
        f'<div class="grid"><div class="card"><span class="label">Weekly high score</span><h3>{esc(high["manager"])}</h3><div class="number gold">{fmt(high["weekly_points"])}</div><p>{esc(high["postseason"]["status"])} · #{high["weekly_rank"]} of {len(facts)} scored teams</p></div><div class="card"><span class="label">Championship-track results</span><div class="number">{len(playoffs)}</div><p>{" · ".join(esc(teams[n["winner"]]) for n in playoffs)} {"won the title matchup" if latest==end else "advanced"}</p></div></div>']
    def team_line(i,val,feeder,win):
        if i is None:return f'<div class="team pending"><span>{esc(feeder or "TBD")}</span><b>—</b></div>'
        return f'<div class="team {"winner" if win else ""}"><span><span class="seed">#{regular[i]["regular_rank"]}</span> {esc(teams[i])}</span><b>{fmt(val) if val is not None else "—"}</b></div>'
    for kind,title,anchor in (("championship","🏆 Road to glory","championship"),("toilet","🚽 Toilet Bowl","toilet")):
        nodes=[n for n in bracket if n["kind"]==kind]
        weeks=sorted({n["week"] for n in nodes})
        parts.append(f'<h2 id="{anchor}">{title}</h2><p class="small">Numbers before team names are final regular-season ranks. Winners highlighted; upcoming slots use official bracket lineage. Consolation labels follow Sleeper’s bracket, not assumed draft order.</p><div class="bracket" style="--cols:{len(weeks)}">')
        for w in weeks:
            parts.append(f'<div class="round"><div class="round-title">WEEK {w} · {"FINALIZED" if w<=latest else "UPCOMING"}</div>')
            for n in [n for n in nodes if n["week"]==w]:
                parts.append(f'<article class="match" data-bracket="{kind}" data-match="{n["id"]}" data-week="{w}"><div class="label">{esc(match_label(n))} · M{n["id"]}</div>'+team_line(n["a"],n["a_score"],n["a_from"],n["winner"] is not None and n["winner"]==n["a"])+team_line(n["b"],n["b_score"],n["b_from"],n["winner"] is not None and n["winner"]==n["b"])+(f'<small>Winner: {esc(teams[n["winner"]])}</small>' if n["winner"] else '<small>Not played / not finalized</small>')+'</article>')
            parts.append('</div>')
        parts.append('</div>')
    bye=[i for i,st in states.items() if st["result"]=="BYE"]
    if bye:
        parts.append('<h2>Bye Week Bandits</h2><div class="grid">')
        for i in bye:
            v=by.get(i)
            parts.append(f'<div class="card"><div class="label">Confirmed first-round bye</div><h3>{esc(teams[i])}</h3><div class="number">{fmt(v["weekly_points"]) if v else "—"}</div><p>Score shown for comparison only. No head-to-head win or loss.</p></div>')
        parts.append('</div>')
    parts.append('<h2 id="previews">Next round: the scouting desk</h2>')
    upcoming=[n for n in bracket if n["week"]==latest+1 and n["a"] is not None and n["b"] is not None]
    if upcoming:
        parts.append('<p class="small">Form estimate = 50% regular-season points per game + 50% last three available weekly scores. Descriptive scoring estimates, not injury-adjusted projections or win probabilities.</p><div class="grid">')
        for n in upcoming:
            a,b=n["a"],n["b"];ea,eb=estimate[a],estimate[b]
            favorite=a if ea>eb else b if eb>ea else None
            def pos(i):
                if i not in by:return "No counted lineup recorded this week."
                p=by[i]["counted_best_ball"]["position_points"]
                return " · ".join(f"{esc(k)} {fmt(v)}" for k,v in sorted(p.items()))
            advantage=""
            if a in by and b in by:
                pa=by[a]["counted_best_ball"]["position_points"];pb=by[b]["counted_best_ball"]["position_points"]
                diffs=sorted(((k,round(pa.get(k,0)-pb.get(k,0),2)) for k in set(pa)|set(pb)),key=lambda x:(-abs(x[1]),x[0]))
                advantage="; ".join(f"{esc(teams[a if d>0 else b])} +{fmt(abs(d))} at {esc(k)}" for k,d in diffs[:2] if d)
            parts.append(f'<article class="card" data-preview="{n["kind"]}-{n["id"]}"><span class="label">{esc(match_label(n))}</span><h3>{esc(teams[a])} vs {esc(teams[b])}</h3><div class="chips"><div class="chip"><b>{fmt(ea)}</b><small>{esc(teams[a])}</small></div><div class="chip"><b>{fmt(eb)}</b><small>{esc(teams[b])}</small></div><div class="chip"><b>{fmt(abs(ea-eb))}</b><small>Form gap</small></div></div><p><b>Form edge:</b> {esc(teams[favorite]) if favorite else "Even"}</p><p class="small">{esc(teams[a])}: {pos(a)}</p><p class="small">{esc(teams[b])}: {pos(b)}</p><p class="small"><b>Latest positional edges:</b> {advantage or "No comparable counted lineup"}</p></article>')
        parts.append('</div>')
        contenders=sorted({i for n in upcoming if title_path(n) for i in (n["a"],n["b"])},key=lambda i:(-estimate[i],i))
        if contenders:parts.append(f'<div class="card"><span class="label">Championship form favorite</span><h3>{esc(teams[contenders[0]])} · {fmt(estimate[contenders[0]])}</h3><p>Highest form estimate among remaining title contenders; not a guaranteed result.</p></div>')
    else:parts.append('<p>No further finalized bracket slots to preview.</p>')
    eliminated=[n for n in bracket if n["week"]==latest and title_path(n) and n["placement"]!=1 and n["loser"] is not None]
    if eliminated:
        parts.append('<h2>🪦 Elimination obituaries</h2><div class="grid">')
        storymap={s["roster_id"]:s for s in stories}
        for n in eliminated:
            loser=n["loser"];winner=n["winner"];story=storymap.get(loser,{})
            parts.append(f'<article class="card"><span class="label">Title run ends</span><h3>{esc(teams[loser])}</h3><p>Eliminated by {esc(teams[winner])}, {fmt(n["a_score"] if n["a"]==loser else n["b_score"])}–{fmt(n["b_score"] if n["a"]==loser else n["a_score"])}.</p><p>{esc(story.get("next_episode",""))}</p></article>')
        parts.append('</div>')
    parts.append(f'<h2 id="awardz">🏅 Postseason Awardz</h2><p class="small">{len(awards)} scored managers · unique trophies · independent editorial review.</p><div class="grid">')
    for a in awards:
        chips="".join(f'<div class="chip"><b>{esc(c["value"])}</b><small>{esc(c["label"])}</small></div>' for c in a["receipts"])
        parts.append(f'<article class="card award" data-award-id="{esc(a["award_id"])}" data-manager-id="{a["roster_id"]}"><div class="emoji">{esc(a["emoji"])}</div><div class="label">{esc(a["award"])}</div><h3>{esc(a["name"])}</h3><p>{esc(a["blurb"])}</p><div class="chips">{chips}</div></article>')
    parts.append('</div><h2 id="stories">State of every bro</h2>')
    storymap={s["roster_id"]:s for s in stories}
    for i in sorted(teams,key=lambda i:regular[i]["regular_rank"]):
        f=by.get(i);st=states[i];s=storymap.get(i)
        parts.append(f'<details class="card story" data-team="{i}"><summary><span>{esc(teams[i])} · {esc(st["status"])}</span><span>{fmt(f["weekly_points"]) if f else "—"}</span></summary>')
        if s and f:
            parts.extend([f'<h3 class="story-headline">{esc(s["headline"])}</h3>',*(f'<p>{esc(s[k])}</p>' for k in ("film_room","bigger_conspiracy","next_episode")), '<p class="small"><b>Top counted scorers:</b> '+", ".join(f'{esc(p["name"])} {fmt(p["points"])}' for p in f["counted_best_ball"]["top_five"][:3])+'</p>'])
        else:parts.append('<p>No counted score available; no synthetic matchup or commentary.</p>')
        parts.append('</details>')
    parts.append(f'<h2>Week {latest} scoring &amp; all-play</h2><p class="small">Comparison across {len(facts)} scored teams, including scored byes. Not head-to-head results.</p><div class="card scroll"><table><tr><th>Rank</th><th>Manager</th><th>Result</th><th>Pts</th><th>All-play</th></tr>')
    for f in ranked:
        parts.append(f'<tr><td>#{f["weekly_rank"]}</td><td>{esc(f["manager"])}</td><td>{esc(f["postseason"]["status"])}</td><td>{fmt(f["weekly_points"])}</td><td>{f["weekly_allplay_wins"]}-{f["weekly_allplay_losses"]}'+(f'-{f["weekly_allplay_ties"]}' if f["weekly_allplay_ties"] else '')+'</td></tr>')
    parts.append('</table></div><h2>Frozen regular-season standings</h2><p class="small">Through Week '+str(start-1)+'. Postseason points and outcomes do not modify these records or schedule luck.</p><div class="card scroll"><table><tr><th>Rank</th><th>Manager</th><th>Record</th><th>Points</th><th>Luck</th></tr>')
    for i in sorted(regular,key=lambda i:regular[i]["regular_rank"]):
        r=regular[i]
        parts.append(f'<tr><td>{r["regular_rank"]}</td><td>{esc(teams[i])}</td><td>{r["wins"]}-{r["losses"]}'+(f'-{r["ties"]}' if r["ties"] else '')+f'</td><td>{fmt(r["points"])}</td><td>{r["luck"]:+.2f}</td></tr>')
    parts.append('</table><p><a href="regular-season.html">Open complete regular-season archive</a></p></div><h2>NFL Reality Check</h2><div class="grid">')
    for p in snapshot["players"]:
        parts.append(f'<article class="card" data-nfl-kind="{esc(p["kind"])}"><div class="label">{esc(p["label"])}</div><h3>{esc(p["name"])}</h3><p>{esc(p["story"])}</p><div class="chips">'+''.join(f'<div class="chip"><b>{esc(value)}</b><small>{esc(label)}</small></div>' for label,value in p["metrics"])+'</div></article>')
    parts.append(f'</div><p id="report-freshness" class="small">Week {latest} verified · {len(facts)} scored teams · {len(awards)} approved awards · {len(stories)} approved team stories · 3 NFL cards.</p><footer>DieNasty 4 Lyfe · Sleeper league {LEAGUE_ID} · Bracket and scores from Sleeper · NFL data: {esc(snapshot.get("source"))}.</footer></main></body></html>')
    return "".join(parts)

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
