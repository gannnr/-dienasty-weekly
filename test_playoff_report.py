"""Regression tests for actual DieNasty Week 15 playoff format and later rounds."""
import unittest
from playoff_theme import bracket_lanes
from playoff_report import resolve_brackets, actual_pairs, team_state, regular_summary, award_facts, make_facts, score

IDS=set(range(1,11))
TEAMS={i:f"Team {i}" for i in IDS}
RAW={"championship":[{"m":1,"r":1,"t1":5,"t2":10},{"m":2,"r":1,"t1":9,"t2":2},
 {"m":3,"r":2,"t1":6,"t2":None,"t2_from":{"w":1}},{"m":4,"r":2,"t1":1,"t2":None,"t2_from":{"w":2}},
 {"p":5,"m":5,"r":2,"t1":None,"t2":None,"t1_from":{"l":1},"t2_from":{"l":2}},
 {"p":1,"m":6,"r":3,"t1":None,"t2":None,"t1_from":{"w":3},"t2_from":{"w":4}},
 {"p":3,"m":7,"r":3,"t1":None,"t2":None,"t1_from":{"l":3},"t2_from":{"l":4}}],
 "toilet":[{"m":1,"r":1,"t1":3,"t2":7},{"m":2,"r":1,"t1":8,"t2":4},
 {"p":1,"m":3,"r":2,"t1":None,"t2":None,"t1_from":{"w":1},"t2_from":{"w":2}},
 {"p":3,"m":4,"r":2,"t1":None,"t2":None,"t1_from":{"l":1},"t2_from":{"l":2}}]}
def row(i,p,m):
    return {"roster_id":i,"points":p,"matchup_id":m,"starters":["a","b","c"],"players_points":{"a":p*.4,"b":p*.35,"c":p*.25}}
PLAYERS={p:{"full_name":f"Player {p}","position":pos} for p,pos in (("a","QB"),("b","RB"),("c","WR"))}
W15={i:row(i,p,m) for i,p,m in [(1,146.29,None),(6,166.06,None),(5,177.23,1),(10,155.68,1),(2,169.49,2),(9,233.57,2),(3,137.20,4),(7,184.84,4),(4,175.33,5),(8,110.84,5)]}
W16={i:row(i,p,m) for i,p,m in [(6,170,1),(5,150,1),(1,130,2),(9,180,2),(10,100,3),(2,140,3),(7,150,4),(4,140,4),(3,110,5),(8,120,5)]}
W17={i:row(i,p,m) for i,p,m in [(6,170,1),(9,180,1),(5,130,2),(1,140,2)]}
def history():
    out={w:{i:row(i,100+i*5+w,(i+1)//2) for i in IDS} for w in range(1,15)}
    out.update({15:W15,16:W16,17:W17});return out
class PlayoffTests(unittest.TestCase):
    def test_live_week15_shape(self):
        h=history();b=resolve_brackets(RAW,h,15,15,IDS)
        self.assertEqual(len(actual_pairs(W15)),4)
        self.assertEqual(team_state(1,b,15,15)["result"],"BYE")
        self.assertEqual(team_state(6,b,15,15)["status"],"First-round bye")
        self.assertEqual(team_state(10,b,15,15)["status"],"Eliminated from title race")
        self.assertEqual(team_state(5,b,15,15)["status"],"Advanced")
        self.assertEqual(team_state(3,b,15,15)["status"],"Toilet Bowl loss")
        self.assertEqual({(n["a"],n["b"]) for n in b if n["kind"]=="championship" and n["week"]==16},{(6,5),(1,9),(10,2)})
    def test_semifinal_and_final_partial_scoring(self):
        h=history();b=resolve_brackets(RAW,h,15,17,IDS)
        self.assertEqual(team_state(9,b,15,17)["status"],"Champion")
        self.assertEqual(team_state(6,b,15,17)["status"],"Runner-up")
        self.assertEqual(team_state(8,b,15,17)["result"],"NO MATCHUP")
        reg=regular_summary(h,IDS,15)
        facts=make_facts(IDS,TEAMS,h,reg,{i:team_state(i,b,15,17) for i in IDS},PLAYERS,15,17)
        self.assertEqual(len(facts),4)
        self.assertEqual(len({a["award_id"] for a,_ in award_facts(facts,{i:team_state(i,b,15,17) for i in IDS})}),4)
    def test_missing_or_wrong_pair_rejected(self):
        h=history();h[15]={i:r for i,r in W15.items() if i!=10}
        with self.assertRaises(ValueError):resolve_brackets(RAW,h,15,15,IDS)
    def test_byes_and_awards_unique(self):
        h=history();b=resolve_brackets(RAW,h,15,15,IDS);reg=regular_summary(h,IDS,15)
        states={i:team_state(i,b,15,15) for i in IDS}
        facts=make_facts(IDS,TEAMS,h,reg,states,PLAYERS,15,15)
        self.assertEqual(len(facts),10)
        f=next(f for f in facts if f["roster_id"]==1)
        self.assertIsNone(f["opponent_points"]);self.assertIsNone(f["weekly_matchup_margin"])
        self.assertEqual(f["weekly_points"],146.29);self.assertEqual(f["actual_wins"],0)
        a=award_facts(facts,states);self.assertEqual(len(a),10)
        self.assertEqual(len({x["award_id"] for x,_ in a}),10)
        self.assertEqual(len({x["roster_id"] for x,_ in a}),10)
        for award,fact in a:
            self.assertEqual(len(fact["required_receipts"]),3)
            if award["award_id"]=="bye":self.assertEqual(fact["result"],"BYE")
            if award["award_id"]=="choke":self.assertEqual(fact["postseason"]["status"],"Eliminated from title race")
    def test_regular_freezes_and_custom_points(self):
        h=history();reg=regular_summary(h,IDS,15)
        self.assertEqual(reg[1]["wins"],0);self.assertEqual(reg[2]["wins"],14)
        self.assertEqual(score({"points":8,"custom_points":0}),0)
        self.assertEqual(sum(x["wins"] for x in reg.values()),70)
    def test_unresolved_tie_not_published(self):
        h=history();h[15]=dict(W15);h[15][10]=row(10,177.23,1)
        with self.assertRaises(ValueError):resolve_brackets(RAW,h,15,15,IDS)
    def test_championship_tree_keeps_the_earned_byes_and_true_feeds(self):
        for latest in (15,16,17):
            bracket=resolve_brackets(RAW,history(),15,latest,IDS)
            nodes=[n for n in bracket if n["kind"]=="championship" and n["placement"] in (None,1)]
            total,lanes=bracket_lanes(nodes)
            self.assertEqual(total,4)
            self.assertEqual([(e.get("bye"),e.get("node",{}).get("id"),e["lo"],e["target"]) for e in lanes[15]],[(6,None,0,3),(None,1,1,3),(1,None,2,4),(None,2,3,4)])
            self.assertEqual([(e["node"]["id"],e["lo"],e["span"],e["target"]) for e in lanes[16]],[(3,0,2,6),(4,2,2,6)])
            self.assertEqual(lanes[17][0]["node"]["id"],6)
    def test_toilet_tree_only_uses_actual_matches(self):
        bracket=resolve_brackets(RAW,history(),15,15,IDS)
        nodes=[n for n in bracket if n["kind"]=="toilet" and n["placement"] in (None,1)]
        total,lanes=bracket_lanes(nodes)
        self.assertEqual(total,2)
        self.assertEqual([(e["node"]["id"],e["target"]) for e in lanes[15]],[(1,3),(2,3)])
        self.assertTrue(all("bye" not in e for lane in lanes.values() for e in lane))
        nodes=[dict(n) for n in nodes]
        nodes[-1]["a_from"]="Winner of match 999"
        self.assertIsNone(bracket_lanes(nodes))
if __name__=="__main__":unittest.main()
