"""DieNasty's postseason broadcast presentation; renders approved data without API calls."""
import html
import json
from pathlib import Path
import re
from playoff_report import fmt, esc, title_path, match_label, team_state, LEAGUE_ID, SEASON

CSS = """<style>
:root{color-scheme:dark;--bg:#090b11;--panel:#151823;--ink:#f9f6ed;--muted:#aeb0bc;--line:#333747;--acid:#e9ff4e;--hot:#ff6e51;--gold:#ffcd72;--blue:#7aafff;--green:#b5f69c;--spread:16px}*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:12px}body{margin:0;background:radial-gradient(ellipse at 65% -15%,#262c32 0%,transparent 48%),var(--bg);font:15px/1.55 system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:var(--ink)}main{max-width:1120px;margin:auto;padding:16px 18px 64px}a{color:inherit}button,summary,a{-webkit-tap-highlight-color:transparent}a:focus-visible,summary:focus-visible{outline:2px solid var(--acid);outline-offset:3px}h1,h2,h3,p{margin:0}h1,h2,.display,.score,.trophy-title{font-family:'Arial Black',Impact,'Arial Narrow',system-ui,sans-serif;font-weight:950;letter-spacing:-.055em}h2{font-size:clamp(29px,5vw,50px);line-height:1.02;text-transform:uppercase}h3{font-size:19px;letter-spacing:-.02em;line-height:1.2}p{color:#d1d2db;line-height:1.58}.small{color:var(--muted);font-size:12px}.kicker{font-size:11px;font-weight:850;text-transform:uppercase;letter-spacing:.115em;color:var(--muted)}.acid{color:var(--acid)}.hot{color:var(--hot)}.green{color:var(--green)}.section{margin-top:46px}.section-head{display:flex;gap:16px;justify-content:space-between;align-items:end;margin-bottom:16px}.section-head p{font-size:13px;text-align:right;max-width:290px}.topbar{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line);padding:4px 0 14px;gap:12px}.brand{display:flex;align-items:center;gap:10px;font-size:15px;font-weight:950;letter-spacing:-.035em;text-decoration:none}.brand img{width:40px;height:40px;border-radius:10px;object-fit:cover;border:1px solid #555}.topbar .edition{font-size:11px;color:var(--muted);text-align:right;font-weight:750;letter-spacing:.01em}.topbar .edition strong{color:var(--acid);display:block;font-size:13px}.hero{position:relative;overflow:hidden;isolation:isolate;background:#101219;border:1px solid #4b4f40;border-radius:22px;margin-top:18px;min-height:365px;padding:28px;display:grid;grid-template-columns:1.16fr .84fr;gap:20px;align-items:center}.hero:before{content:"";z-index:-2;position:absolute;inset:0;background:radial-gradient(ellipse at 82% 42%,#48512a 0%,#232a20 26%,transparent 60%),repeating-linear-gradient(118deg,transparent 0 31px,#7e8b5c12 31px 33px,transparent 33px 58px)}.hero:after{content:"";position:absolute;z-index:-1;height:460px;width:460px;border:48px solid #e9ff4e0b;border-radius:50%;right:-135px;top:-78px;box-shadow:0 0 0 20px #e9ff4e08,0 0 0 48px #e9ff4e05}.hero-copy{min-width:0}.hero .kicker{color:var(--acid);letter-spacing:.15em}.hero h1{font-size:clamp(54px,8.7vw,106px);line-height:.82;transform:skew(-7deg);margin:24px 0 20px;text-shadow:4px 5px #060708;white-space:nowrap}.hero h1 em{font-style:normal;color:var(--acid);display:block}.hero-copy p{font-size:16px;color:#d8d8d0;max-width:420px}.hero-feature{position:relative;isolation:isolate;background:#eeeecc;color:#12140f;border-radius:16px;padding:20px;box-shadow:6px 7px 0 #070907;min-width:0;transform:rotate(-1.4deg);border:2px solid #f6f6d3}.hero-feature::before{content:"";position:absolute;inset:0;z-index:-1;opacity:.13;background:radial-gradient(#182a0d 1px,transparent 1.2px);background-size:6px 6px;mask-image:linear-gradient(135deg,transparent 20%,black)}.hero-feature .kicker{color:#343b22;letter-spacing:.08em}.hero-feature .avatar{width:86px;height:86px;object-fit:cover;border:3px solid #13170c;border-radius:14px;box-shadow:4px 4px 0 #71802d;float:right;margin-left:12px}.hero-feature .score{color:#1a230c;font-size:clamp(48px,6vw,77px);line-height:.96;letter-spacing:-.07em;margin:9px 0 5px;font-variant-numeric:tabular-nums}.hero-feature h3{color:#17200b;overflow-wrap:anywhere;font-weight:950;font-size:clamp(23px,3.5vw,34px);margin-top:4px}.hero-feature p{color:#343b22;font-size:13px;line-height:1.45;margin-top:7px}.hero-feature .feature-headline{font-weight:760;border-top:2px solid #28300f44;padding-top:10px;margin-top:12px;color:#13170c}.feature-tag{display:inline-block;background:#1a230c;color:var(--acid);font-weight:800;font-size:11px;padding:3px 7px;border-radius:5px;margin-top:4px}.nav{display:flex;gap:7px;flex-wrap:wrap;margin:15px 0 0;align-items:center}.nav a{text-decoration:none;border:1px solid var(--line);border-radius:6px;padding:7px 12px;font-size:12px;font-weight:800;color:#d6d6dc;background:#12151d}.nav a:hover{border-color:var(--acid);color:var(--acid)}.nav a:first-child{color:#15180a;background:var(--acid);border-color:var(--acid)}.avatar{object-fit:cover;width:42px;height:42px;border-radius:9px;border:1px solid #545761;flex-shrink:0;background:#262931}.avatar-fallback{display:inline-grid;place-items:center;font-size:14px;font-weight:900;color:#999;border:1px solid #545761;background:#262931}.bracket-board{--accent:var(--acid);background:linear-gradient(145deg,#191e25,#10121a 68%);border:1px solid #4b4d37;border-radius:20px;padding:16px;overflow:hidden;position:relative}.bracket-board.toilet{--accent:var(--hot);border-color:#694237;background:linear-gradient(145deg,#2a1c1a,#151214 74%)}.bracket-grid{display:grid;grid-template-columns:repeat(var(--round-count),minmax(0,1fr));gap:24px;align-items:stretch}.round{position:relative;min-width:0;display:flex;flex-direction:column}.round-name{display:flex;flex-direction:column;gap:1px;padding:0 0 9px;border-bottom:2px solid var(--accent);margin-bottom:14px}.round-name strong{font-size:14px;font-weight:900;color:var(--accent);letter-spacing:-.02em}.round-name span{font-size:10px;color:var(--muted);font-weight:750;text-transform:uppercase;letter-spacing:.08em}.match-stack{display:flex;flex-direction:column;flex:1;justify-content:space-around;gap:14px}.match{position:relative;background:#10131a;border:1px solid #4a4e5b;border-radius:12px;overflow:visible;min-width:0;box-shadow:0 3px 0 #0d0f15}.match.featured{border:1px solid var(--accent);box-shadow:0 0 0 1px #e9ff4e33,0 4px 0 #090a0c}.match .match-meta{display:flex;justify-content:space-between;align-items:center;gap:4px;font-size:9px;font-weight:850;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);padding:7px 9px;border-bottom:1px solid #30343e;border-radius:11px 11px 0 0;background:#1d2029}.match.featured .match-meta{color:var(--accent);background:#252820}.match .team{display:flex;align-items:center;justify-content:space-between;gap:9px;padding:9px 9px;min-width:0;min-height:55px}.match .team+.team{border-top:1px solid #2c3039}.team .avatar{height:33px;width:33px;border-radius:7px}.team .team-name{flex:1;min-width:0;overflow-wrap:anywhere;font-size:12px;font-weight:760;line-height:1.2}.team .seed{display:block;color:#aeb0bc;font-size:10px;font-weight:700;margin-bottom:2px}.team .points{font-size:15px;font-weight:900;font-variant-numeric:tabular-nums;white-space:nowrap}.team.winner{color:#f7ffd4;background:#26351d}.team.winner .points{color:var(--green)}.team.loser{color:#aeb0bc}.team.placeholder{color:#9b9eaa;min-height:55px}.team.placeholder .points{color:#666b78}.team:last-child{border-radius:0 0 11px 11px}.match .win-strip{padding:4px 9px;font-size:10px;color:var(--green);background:#18271b;border-radius:0 0 11px 11px;font-weight:800}.match .future-strip{font-size:10px;padding:4px 9px;background:#1b1e26;color:#b4b6c1;border-radius:0 0 11px 11px}.round:not(:last-child) .match::after{content:"";position:absolute;right:-13px;top:50%;width:12px;border-top:1px solid var(--accent);opacity:.65}.round:not(:first-child) .match::before{content:"";position:absolute;left:-13px;top:50%;width:12px;border-top:1px solid var(--accent);opacity:.65}.round.merge .match:first-child::after{height:calc(50% + 8px);border-right:1px solid var(--accent);border-radius:0 5px 0 0}.round.merge .match:last-child::after{top:auto;bottom:50%;height:calc(50% + 8px);border-top:0;border-bottom:1px solid var(--accent);border-right:1px solid var(--accent);border-radius:0 0 5px 0}.round.merge .match:only-child::after{height:0;border-right:0}.bracket-note{margin-top:14px;display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap}.bracket-note p{color:var(--muted);font-size:11px}.bye-rail{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px;align-items:center}.bye-chip{display:flex;align-items:center;gap:7px;background:#262c20;border:1px solid #4a5740;border-radius:9px;padding:6px 9px;color:#dbe5cd;font-size:12px;font-weight:700;min-width:0}.bye-chip .avatar{width:27px;height:27px;border-radius:6px}.bye-chip strong{color:var(--acid)}details.drawer{border:1px solid var(--line);background:#12151d;border-radius:13px;margin-top:12px;padding:0 13px}details.drawer summary{cursor:pointer;font-size:14px;font-weight:850;padding:12px 1px;display:flex;align-items:center;justify-content:space-between;gap:10px;list-style:none}summary::-webkit-details-marker{display:none}summary .chev{color:var(--muted);font-size:16px;line-height:1;transition:transform .15s}details[open]>summary .chev{transform:rotate(90deg)}details.drawer>div{padding-bottom:13px}.placement-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(216px,1fr));gap:10px}.placement-grid .match:before,.placement-grid .match:after{display:none}.duel-grid,.obit-grid,.award-grid,.nfl-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.duel{background:linear-gradient(135deg,#1d222e,#141820);border:1px solid var(--line);border-radius:15px;padding:15px;min-width:0}.duel-head{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:var(--muted);font-weight:700;margin-bottom:12px}.duel-head strong{color:var(--acid);text-transform:uppercase;font-size:10px;letter-spacing:.05em}.faceoff{display:grid;grid-template-columns:minmax(0,1fr) 26px minmax(0,1fr);gap:4px;align-items:center}.faceoff>div{text-align:center;min-width:0}.faceoff .avatar{width:52px;height:52px;border-radius:12px;border:2px solid #555d6d;margin:auto}.faceoff .duel-name{font-size:13px;font-weight:800;line-height:1.2;overflow-wrap:anywhere;margin:5px 0}.faceoff .score{font-size:31px;line-height:1.12;letter-spacing:-.06em}.vs{color:var(--muted);font-weight:900;font-size:11px}.faceoff .fav .score{color:var(--acid)}.form-bar{display:flex;border-radius:99px;overflow:hidden;height:9px;background:#303541;margin:12px 0 10px}.form-bar .left{background:var(--acid)}.form-bar .right{background:var(--blue)}.duel .edge{font-size:12px;font-weight:800;color:#edede6;text-align:center}.duel .edge b{color:var(--acid)}.duel .pos-edges{color:var(--muted);font-size:11px;margin-top:8px;line-height:1.4;text-align:center}.duel details{margin-top:10px;border-top:1px solid #333846}.duel details summary{font-size:11px;color:#aeb0bc;cursor:pointer;padding-top:8px;list-style:none;display:flex;justify-content:space-between}.duel details p{font-size:12px;margin:8px 0}.favorite{display:flex;align-items:center;gap:12px;border:1px solid #586133;background:#20291b;padding:12px;border-radius:13px;margin-top:11px}.favorite .avatar{width:47px;height:47px}.favorite h3{font-size:16px}.favorite .score{margin-left:auto;color:var(--acid);font-size:25px;white-space:nowrap}.obit{background:linear-gradient(145deg,#201b23,#17171f);border:1px solid #4a3b4c;border-radius:16px;padding:17px;position:relative;overflow:hidden}.obit:before{content:"";position:absolute;top:-25px;right:-25px;width:100px;height:100px;border:12px solid #ed77731b;border-radius:50%}.obit .identity{display:flex;gap:12px;align-items:center}.obit .avatar{width:54px;height:54px;filter:grayscale(.7)}.obit .kicker{color:#f68b88}.obit h3{overflow-wrap:anywhere}.obit .result-line{color:#ffb7a9;font-size:12px;margin:12px 0 8px;font-weight:800}.obit p{font-size:14px}.award-grid{gap:16px}.award{background:#171a23;border:1px solid #383b4c;border-radius:17px;overflow:hidden;min-width:0;display:flex;flex-direction:column}.award-art{position:relative;overflow:hidden;isolation:isolate;aspect-ratio:4/3;display:flex;flex-direction:column;justify-content:space-between;align-items:flex-start;padding:17px 18px 15px;background:radial-gradient(ellipse at 70% 30%,color-mix(in srgb,var(--poster) 40%,#0d1017),#141720 66%);color:var(--ink);border-bottom:1px solid #6b6a57}.award-art:before{content:"";position:absolute;inset:0;z-index:-1;background:repeating-linear-gradient(140deg,transparent 0px 21px,#ffffff11 21px 23px,transparent 23px 35px),radial-gradient(#fff4 1px,transparent 1.5px);background-size:auto,7px 7px;mask-image:linear-gradient(120deg,transparent 0%,#000 40%,transparent 100%)}.award-art:after{content:"";z-index:-1;position:absolute;width:63%;aspect-ratio:1;right:-8%;top:5%;border-radius:50%;border:16px solid color-mix(in srgb,var(--poster) 25%,transparent);box-shadow:0 0 0 11px #ffffff13,0 0 0 24px #ffffff08}.award-art .art-brand{font-size:11px;color:var(--poster);font-weight:950;letter-spacing:.13em}.award-art .illustration{font-size:clamp(75px,12vw,128px);align-self:center;text-shadow:5px 8px #08090f99;line-height:1.04;transform:rotate(-7deg);filter:drop-shadow(0px 9px 14px #05060a8a)}.award-art .trophy-title{font-size:clamp(29px,4.2vw,46px);line-height:.9;letter-spacing:-.05em;text-transform:uppercase;max-width:100%;color:var(--poster);text-shadow:2px 3px #08090f;overflow-wrap:anywhere}.award-art .art-rule{height:4px;background:var(--poster);width:53px;margin-bottom:8px}.legacy-art{width:100%;display:block;aspect-ratio:4/3;object-fit:cover;background:#151821}.award-body{padding:15px;flex:1;display:flex;flex-direction:column}.award-winner{display:flex;align-items:center;gap:9px;margin-bottom:11px}.award-winner .avatar{width:45px;height:45px;border-radius:8px}.award-winner h3{font-size:18px;overflow-wrap:anywhere}.award-winner .kicker{color:var(--gold);font-size:10px}.award-body .award-title{font-size:13px;font-weight:850;color:var(--acid);margin-bottom:8px}.award-body p{font-size:14px;line-height:1.55;margin:0 0 14px}.receipts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:auto}.receipt{padding:8px;background:#222631;border-radius:8px;overflow-wrap:anywhere}.receipt b{display:block;font-size:14px;line-height:1.3;font-weight:850;color:#f4f3ed;font-variant-numeric:tabular-nums}.receipt small{display:block;font-size:10px;color:var(--muted);margin-top:3px;line-height:1.2}.story-list{display:grid;grid-template-columns:1fr 1fr;gap:8px}.story{background:#151823;border:1px solid var(--line);border-radius:13px;overflow:hidden;min-width:0}.story summary{cursor:pointer;display:flex;align-items:center;padding:12px;gap:10px;list-style:none}.story summary .avatar{width:41px;height:41px;flex-shrink:0}.story summary .bio{min-width:0;flex:1}.story summary .bio b{display:block;font-size:13px;overflow-wrap:anywhere;line-height:1.2}.story summary .bio small{font-size:10px;color:var(--muted)}.story summary .score{font-size:18px;white-space:nowrap;color:var(--acid)}.story-body{padding:0 13px 15px;border-top:1px solid var(--line)}.story-headline{font-size:19px;margin:13px 0 10px;line-height:1.2}.story-body p{font-size:14px;margin:0 0 10px}.scorers{font-size:12px;color:var(--muted);border-top:1px solid var(--line);padding-top:8px;margin-top:5px}.nfl-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.nfl{border-radius:14px;background:#191d29;border:1px solid var(--line);padding:13px;min-width:0}.nfl-identity{display:flex;align-items:center;gap:10px;margin:8px 0 10px}.nfl-headshot{width:67px;height:64px;border-radius:10px;background:#283246;object-fit:contain;flex-shrink:0}.nfl-identity h3{font-size:16px;overflow-wrap:anywhere}.nfl .kicker{font-size:10px;color:var(--blue)}.nfl p{font-size:13px;margin:6px 0 10px}.nfl .receipts{grid-template-columns:repeat(2,minmax(0,1fr))}.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:8px 6px;border-bottom:1px solid #343944;text-align:left;white-space:nowrap}th{font-size:11px;text-transform:uppercase;color:var(--muted)}td:first-child{font-weight:900;color:var(--acid)}tfoot,footer{font-size:12px;color:var(--muted)}footer{margin-top:35px;border-top:1px solid var(--line);padding-top:18px}footer p{font-size:12px;color:var(--muted);margin-top:6px}.archive-link{font-weight:800;color:var(--acid);display:inline-block;margin-top:12px}.freshness{color:var(--muted);font-size:11px;margin-top:18px}.nowrap{white-space:nowrap}
@media(max-width:900px){.hero{padding:22px;min-height:0}.hero h1{font-size:clamp(49px,8.8vw,84px)}.bracket-grid{gap:15px}.round:not(:last-child) .match:after{right:-8px;width:7px}.round:not(:first-child) .match:before{left:-8px;width:7px}.nfl-headshot{width:52px;height:52px}}@media(max-width:680px){main{padding:12px 12px 45px}.section{margin-top:35px}.section-head{align-items:start;flex-direction:column;gap:5px;margin-bottom:12px}.section-head p{text-align:left;max-width:none}.topbar .brand{font-size:14px}.topbar .edition{font-size:10px}.hero{grid-template-columns:1fr;padding:20px;gap:23px;border-radius:17px}.hero h1{font-size:clamp(56px,14vw,82px);margin:18px 0 13px;white-space:normal}.hero-copy p{font-size:14px}.hero-feature{padding:16px;transform:rotate(-.5deg)}.hero-feature .avatar{width:68px;height:68px}.hero-feature .score{font-size:58px}.hero-feature h3{font-size:26px}.hero-feature p{font-size:12px}.nav a{padding:7px 9px;font-size:11px}.bracket-board{padding:12px;border-radius:15px}.bracket-grid{grid-template-columns:1fr;gap:17px}.round{border-left:2px solid var(--accent);padding-left:10px}.round-name{border-bottom:0;padding-bottom:0;margin-bottom:8px}.match-stack{display:grid;grid-template-columns:1fr;gap:8px}.round .match::before,.round .match::after{display:none!important}.team .team-name{font-size:13px}.team .points{font-size:17px}.match .team{min-height:50px}.duel-grid,.obit-grid,.award-grid,.story-list,.nfl-grid{grid-template-columns:1fr}.award-art .trophy-title{font-size:clamp(32px,8.5vw,45px)}.award-art .illustration{font-size:110px}.award-body p{font-size:15px}.story summary .score{font-size:21px}.nfl-identity .nfl-headshot{width:68px;height:64px}.nfl .receipts{grid-template-columns:repeat(4,minmax(0,1fr))}.nfl .receipt{padding:7px 5px}.nfl .receipt b{font-size:13px}.bracket-note{gap:5px}.duel .faceoff .score{font-size:33px}.favorite .score{font-size:22px}.placement-grid{grid-template-columns:1fr}}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{transition:none!important}}

/* A real feeder tree: each first-round lane is either a match or an earned bye. */
.tree-scroll{overflow-x:auto;overflow-y:hidden;padding:0 0 5px;scrollbar-color:var(--accent) #20232b;scrollbar-width:thin}.tree-hint{display:none;color:var(--muted);font-size:11px;font-weight:700;margin-bottom:9px}.tree-grid{--tree-gap:36px;--lane-h:166px;--lane-gap:9px;display:grid;grid-template-columns:repeat(var(--round-count),minmax(0,1fr));gap:var(--tree-gap);min-width:var(--tree-min)}.tree-round{min-width:0;display:flex;flex-direction:column}.tree-lanes{display:grid;grid-template-rows:repeat(var(--lanes),var(--lane-h));gap:var(--lane-gap)}.tree-slot{position:relative;display:flex;align-items:center;min-width:0}.tree-slot>.match,.tree-slot>.bye-match{width:100%}.tree-slot.incoming::before{content:"";position:absolute;right:100%;top:50%;width:calc(var(--tree-gap)/2);border-top:2px solid var(--accent);opacity:.7;pointer-events:none}.tree-slot[data-branch]::after{content:"";position:absolute;left:100%;width:calc(var(--tree-gap)/2);height:calc((var(--lane-h) + var(--lane-gap))*var(--span)/2);border-right:2px solid var(--accent);opacity:.7;pointer-events:none}.tree-slot[data-branch="upper"]::after{top:50%;border-top:2px solid var(--accent);border-radius:0 6px 0 0}.tree-slot[data-branch="lower"]::after{bottom:50%;border-bottom:2px solid var(--accent);border-radius:0 0 6px 0}.bye-match{border:1px solid #788741;border-radius:12px;background:linear-gradient(135deg,#252e1b,#171c17);box-shadow:0 3px 0 #0c1010;overflow:hidden;position:relative}.bye-match .match-meta{display:flex;justify-content:space-between;padding:8px 9px;border-bottom:1px solid #495637;font-size:9px;letter-spacing:.08em;text-transform:uppercase;font-weight:850;color:var(--acid);background:#303b22}.bye-match .team{display:flex;align-items:center;gap:9px;min-height:55px;padding:9px;color:#f4ffd5}.bye-match .team .points{color:var(--acid);font-size:11px}.bye-match .bye-strip{background:#1a2518;color:var(--green);font-size:10px;font-weight:800;padding:6px 9px}.tree-slot .match:before,.tree-slot .match:after,.round.unlinked .match:before,.round.unlinked .match:after{display:none}.tree-grid .match .team{min-height:51px;padding:7px 8px}.tree-grid .match .match-meta{min-height:27px}.tree-grid .match .win-strip,.tree-grid .match .future-strip{padding:4px 8px}.tree-grid .team .team-name{font-size:12px}.tree-grid .team .points{font-size:15px}.tree-grid .team .avatar{width:32px;height:32px}.tree-grid .round-name{min-height:48px}
@media(max-width:900px){.tree-grid{--tree-gap:28px}}
@media(max-width:680px){.tree-hint{display:block}.tree-grid{--tree-gap:28px;--lane-h:155px;--lane-gap:8px}.tree-grid .round-name{border-bottom:2px solid var(--accent);padding-bottom:8px;margin-bottom:8px}.tree-grid .match .team{min-height:50px}.tree-grid .team .team-name{font-size:12px}.tree-grid .team .points{font-size:14px}}
</style>"""

# Exact-theme artwork from DieNasty's original Awardz library; new playoff categories
# have their own poster compositions rather than mislabeling a regular-season award.
LEGACY_ART={"brick","cardiac","execution","depth","spikes"}
PALETTES={"nuclear":"#ff7955","backpack":"#7bb8ff","stinker":"#d1ff63","qb":"#98d7ff","bounce":"#ffb969","baseline":"#f7d86c","spike":"#f98ad9","rank":"#8bcfff","bye":"#70f6c2","advance":"#eaff5c","choke":"#ff8889","toilet":"#ffb56b","cardiac":"#ff869f","execution":"#ff9771","brick":"#ffbd78","depth":"#95c6ff"}
MOTIFS={"rank":"📊","baseline":"🏅","advance":"🎟️","toilet":"🚽","choke":"🪦","bye":"🏝️","stinker":"☣️","nuclear":"💣","backpack":"🎒","qb":"🏈","spike":"🎆","bounce":"🎬"}

def avatar_map():
    archive=Path("regular-season.html")
    if not archive.exists():return {}
    src=archive.read_text(encoding="utf-8")
    av={}
    for card in re.findall(r'<article class="card" data-award-id="[^"]+" data-manager-id="[^"]+">[\s\S]*?</article>', src):
        rid=re.search(r'data-manager-id="(\d+)"',card)
        image=re.search(r'class="manager-avatar" src="([^"]+)"',card)
        if rid and image:
            path=html.unescape(image.group(1))
            if re.fullmatch(r"assets/manager-avatars/\d+\.(?:png|webp|jpe?g)",path):
                av[int(rid.group(1))]=path
    return av


def bracket_lanes(nodes):
    """Lay out each real winner feed and earned first-round bye from the final backwards.
    Return None for an unsupported shape rather than drawing misleading connections.
    """
    if not nodes:return None
    finals=[n for n in nodes if n["placement"]==1]
    if len(finals)!=1:return None
    final=finals[0];first=min(n["week"] for n in nodes);last=final["week"]
    if not 1<=last-first<=3:return None
    index={n["id"]:n for n in nodes}
    if len(index)!=len(nodes):return None
    initial={i for n in nodes if n["week"]==first for i in (n["a"],n["b"])}
    seen=set();byes=set();lanes={w:[] for w in range(first,last+1)}
    total=2**(last-first)
    def walk(n,lo,span,branch=None,target=None):
        if n["id"] in seen or n["week"] not in lanes:raise ValueError("Invalid bracket tree")
        seen.add(n["id"])
        lanes[n["week"]].append({"node":n,"lo":lo,"span":span,"branch":branch,"target":target})
        if n["week"]==first:
            if span!=1:raise ValueError("Unexpected round depth")
            return
        if span<2:raise ValueError("Unexpected feeder")
        half=span//2
        for side,start,orientation in (("a",lo,"upper"),("b",lo+half,"lower")):
            source=n[side+"_from"]
            found=re.fullmatch(r"Winner of match (\d+)",source or "")
            if found:
                child=index.get(int(found.group(1)))
                if child is None or child["week"]!=n["week"]-1:raise ValueError("Unexpected winner feed")
                walk(child,start,half,orientation,n["id"])
            elif not source and n["week"]==first+1 and n[side] is not None and n[side] not in initial and n[side] not in byes:
                byes.add(n[side])
                lanes[first].append({"bye":n[side],"lo":start,"span":half,"branch":orientation,"target":n["id"]})
            else:raise ValueError("Unresolved or unsupported feeder")
    try:walk(final,0,total)
    except ValueError:return None
    if seen!=set(index):return None
    return total,lanes

def render(teams,regular,bracket,states,facts,awards,stories,snapshot,start,latest,estimate,now):
    by={f["roster_id"]:f for f in facts}
    storymap={s["roster_id"]:s for s in stories}
    av=avatar_map()
    ranked=sorted(facts,key=lambda f:(f["weekly_rank"],f["roster_id"]))
    end=max(n["week"] for n in bracket)
    rnd_name="Championship" if latest==end else "Quarterfinals" if latest==start else "Semifinals"
    high=ranked[0];hi=high["roster_id"]
    def name(i):return esc(teams[i].strip())
    def avatar(i):
        if i in av:return f'<img class="avatar" src="{esc(av[i])}" alt="" loading="lazy" width="84" height="84">'
        initial="".join(x[0].upper() for x in teams.get(i,"?").split()[:2])
        return f'<span class="avatar avatar-fallback" aria-hidden="true">{esc(initial)}</span>'
    def chev():return '<span class="chev" aria-hidden="true">›</span>'
    def section(title,subtitle="",id=""):
        return f'<section class="section"'+(f' id="{id}"' if id else '')+f'><div class="section-head"><h2>{title}</h2>'+(f'<p>{subtitle}</p>' if subtitle else '')+'</div>'
    def chips(rows):
        return '<div class="receipts">'+''.join(f'<div class="receipt"><b>{esc(v)}</b><small>{esc(k)}</small></div>' for k,v in rows)+'</div>'
    def teamline(i,val,feed,won,lost):
        if i is None:return f'<div class="team placeholder"><div class="team-name">{esc(feed or "TBD")}</div><b class="points">—</b></div>'
        return f'<div class="team {"winner" if won else "loser" if lost else ""}">{avatar(i)}<div class="team-name"><span class="seed">#{regular[i]["regular_rank"]}</span>{name(i)}</div><b class="points">{fmt(val) if val is not None else "—"}</b></div>'
    def match(n,featured=False):
        complete=n["winner"] is not None
        status="Final" if complete else "Upcoming"
        return f'<article class="match{" featured" if featured else ""}" data-bracket="{n["kind"]}" data-match="{n["id"]}" data-week="{n["week"]}"><div class="match-meta"><span>{esc(match_label(n))}</span><span>{status}</span></div>'+teamline(n["a"],n["a_score"],n["a_from"],complete and n["winner"]==n["a"],complete and n["loser"]==n["a"])+teamline(n["b"],n["b_score"],n["b_from"],complete and n["winner"]==n["b"],complete and n["loser"]==n["b"])+(f'<div class="win-strip">✓ {name(n["winner"])} wins</div>' if complete else '<div class="future-strip">Awaiting finalized result</div>')+'</article>'
    def roundtitle(kind,week,nodes):
        if kind=="toilet":return "Round one" if week==start else "Final"
        if week==start:return "Quarterfinals"
        if any(n["placement"]==1 for n in nodes):return "Final"
        return "Semifinals"
    parts=[f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DieNasty | Playoff Mode · Week {latest}</title>{CSS}</head><body><main data-mode="playoff" data-week="{latest}">',
           f'<header class="topbar"><a class="brand" href="./"><img src="assets/league-logo.png" alt="DieNasty logo" width="40" height="40">DIENASTY 4 LYFE</a><div class="edition"><strong>POSTSEASON · WEEK {latest}</strong>{esc(rnd_name)} edition</div></header>',
           f'<section class="hero"><div class="hero-copy"><div class="kicker">Week {latest} / {esc(rnd_name)}</div><h1>PLAYOFF<em>SEASON.</em></h1><p>Best ball. Bracket pressure. Everybody has a receipt.</p></div>',
           f'<div class="hero-feature">{avatar(hi)}<div class="kicker">Score of the week</div><div class="score">{fmt(high["weekly_points"])}</div><h3>{name(hi)}</h3><span class="feature-tag">{esc(high["postseason"]["status"])}</span><p>{high["weekly_allplay_wins"]}–{high["weekly_allplay_losses"]} all-play · #{high["weekly_rank"]} of {len(facts)} scored teams</p>',
           (f'<p class="feature-headline">{esc(storymap[hi]["headline"])}</p>' if hi in storymap else '')+'</div></section>',
           '<nav class="nav" aria-label="Report sections"><a href="#championship">🏆 Bracket</a><a href="#toilet">🚽 Toilet Bowl</a><a href="#awardz">Awardz</a><a href="#stories">Team reports</a><a href="#previews">Matchup previews</a><a href="#receipts">Stats</a><a href="regular-season.html">Regular-season archive</a></nav>']
    for kind,heading,sub in (("championship","Road to glory","Win the matchup. Stay alive."),("toilet","Toilet Bowl","The other path to hardware.")):
        all_nodes=[n for n in bracket if n["kind"]==kind]
        main_nodes=[n for n in all_nodes if n["placement"] in (None,1)]
        other_nodes=[n for n in all_nodes if n["placement"] not in (None,1)]
        weeks=sorted({n["week"] for n in main_nodes})
        parts.append(section(("🏆 " if kind=="championship" else "🚽 ")+heading,sub,kind))
        tree=bracket_lanes(main_nodes)
        parts.append(f'<div class="bracket-board {kind}" style="--round-count:{len(weeks)}">')
        if tree:
            total,lanes=tree
            min_width=260*len(weeks)
            parts.append(f'<p class="tree-hint">Swipe to follow the bracket →</p><div class="tree-scroll" tabindex="0" aria-label="{esc(heading)} bracket, scroll horizontally on smaller screens"><div class="tree-grid" style="--lanes:{total};--tree-min:{min_width}px">')
            for w in weeks:
                nodes=[n for n in main_nodes if n["week"]==w]
                parts.append(f'<div class="tree-round"><div class="round-name"><strong>{roundtitle(kind,w,nodes)}</strong><span>Week {w} · {"Finalized" if w<=latest else "Upcoming"}</span></div><div class="tree-lanes">')
                for entry in sorted(lanes[w],key=lambda e:e["lo"]):
                    pos=f'grid-row:{entry["lo"]+1}/span {entry["span"]};--span:{entry["span"]}'
                    edge=f' data-branch="{entry["branch"]}" data-advances-to="{entry["target"]}"' if entry["branch"] else ''
                    parts.append(f'<div class="tree-slot{" incoming" if w>weeks[0] else ""}" style="{pos}"{edge}>')
                    if "bye" in entry:
                        i=entry["bye"]
                        parts.append(f'<article class="bye-match" data-bye-roster="{i}"><div class="match-meta"><span>First-round bye</span><span>Seed #{regular[i]["regular_rank"]}</span></div><div class="team">{avatar(i)}<div class="team-name"><span class="seed">#{regular[i]["regular_rank"]}</span>{name(i)}</div><b class="points">BYE</b></div><div class="bye-strip">✓ Auto-advanced to semifinals</div></article>')
                    else:
                        n=entry["node"]
                        parts.append(match(n,featured=n["placement"]==1))
                    parts.append('</div>')
                parts.append('</div></div>')
            parts.append('</div></div>')
            note='Seeds are final regular-season standings. Bye cards show automatic advancement, not matchup wins. Highlighted teams won their matchup.' if any("bye" in e for entries in lanes.values() for e in entries) else 'Seeds are final regular-season standings. Highlighted teams won their matchup.'
        else:
            # Preserve the verified cards, but do not claim an unrecognized feeder relationship.
            parts.append('<div class="bracket-grid">')
            for w in weeks:
                nodes=[n for n in main_nodes if n["week"]==w]
                parts.append(f'<div class="round unlinked"><div class="round-name"><strong>{roundtitle(kind,w,nodes)}</strong><span>Week {w} · {"Finalized" if w<=latest else "Upcoming"}</span></div><div class="match-stack">')
                parts.extend(match(n,featured=n["placement"]==1) for n in nodes)
                parts.append('</div></div>')
            parts.append('</div>')
            note='Seeds are final regular-season standings. Highlighted teams won their matchup.'
        parts.append(f'<div class="bracket-note"><p>{note}</p></div></div>')
        if other_nodes:
            parts.append('<details class="drawer"><summary>Placement games '+chev()+'</summary><div class="placement-grid">')
            parts.extend(match(n) for n in other_nodes)
            parts.append('</div></details>')
        parts.append('</section>')
    eliminated=[n for n in bracket if n["week"]==latest and title_path(n) and n["placement"]!=1 and n["loser"] is not None]
    if eliminated:
        parts.append(section("🪦 Franchise obituaries","The title run is over. The slander is not."))
        parts.append('<div class="obit-grid">')
        for n in eliminated:
            i=n["loser"];j=n["winner"];lp=n["a_score"] if n["a"]==i else n["b_score"];wp=n["b_score"] if n["a"]==i else n["a_score"]
            parts.append(f'<article class="obit"><div class="identity">{avatar(i)}<div><div class="kicker">Eliminated from title contention</div><h3>{name(i)}</h3></div></div><div class="result-line">{fmt(lp)} – {fmt(wp)} · lost to {name(j)}</div><p>{esc(storymap.get(i,{}).get("next_episode",""))}</p></article>')
        parts.append('</div></section>')
    parts.append(section("🏅 Postseason Awardz","Receipts with every roast.","awardz")+'<div class="award-grid">')
    # Order the trophy gallery by real weekly score, not award optimizer internals.
    for a in sorted(awards,key=lambda a:(by[a["roster_id"]]["weekly_rank"],a["roster_id"])):
        i=a["roster_id"];key=a["award_id"];title=a["award"]
        if key in LEGACY_ART:
            art=f'<img class="legacy-art" loading="lazy" src="assets/awardz/posters/{esc(key)}.svg" alt="{esc(title)} poster" width="960" height="720">'
        else:
            motif=MOTIFS.get(key,a.get("emoji","🏆"))
            art=f'<div class="award-art" style="--poster:{PALETTES.get(key,"#f1ce6c")}" aria-label="{esc(title)} trophy poster"><span class="art-brand">DIENASTY 4 LYFE · PLAYOFFS</span><span aria-hidden="true" class="illustration">{esc(motif)}</span><div><div class="art-rule"></div><div class="trophy-title">{esc(title)}</div></div></div>'
        parts.append(f'<article class="award" data-award-id="{esc(key)}" data-manager-id="{i}">{art}<div class="award-body"><div class="award-winner">{avatar(i)}<div><div class="kicker">Award recipient</div><h3>{name(i)}</h3></div></div><div class="award-title">{esc(title)}</div><p>{esc(a["blurb"])}</p>{chips([(c["label"],c["value"]) for c in a["receipts"]])}</div></article>')
    parts.append('</div></section>')
    parts.append(section("The scouting desk","A form-based look at the next matchups.","previews"))
    upcoming=[n for n in bracket if n["week"]==latest+1 and n["a"] is not None and n["b"] is not None]
    def duel(n):
        a,b=n["a"],n["b"];ea,eb=estimate[a],estimate[b];fav=a if ea>eb else b if eb>ea else None
        share=100*ea/(ea+eb) if ea+eb else 50
        pa=by.get(a,{}).get("counted_best_ball",{}).get("position_points",{})
        pb=by.get(b,{}).get("counted_best_ball",{}).get("position_points",{})
        diffs=sorted(((k,round(pa.get(k,0)-pb.get(k,0),2)) for k in set(pa)|set(pb)),key=lambda x:(-abs(x[1]),x[0])) if pa and pb else []
        advantage=" · ".join(f'{name(a if d>0 else b)} +{fmt(abs(d))} {esc(k)}' for k,d in diffs[:2] if d)
        def face(i,e):return f'<div class="{"fav" if i==fav else ""}">{avatar(i)}<div class="duel-name">{name(i)}</div><div class="score">{fmt(e)}</div></div>'
        def pos(p):return ' · '.join(f'{esc(k)} {fmt(v)}' for k,v in sorted(p.items())) if p else "No counted lineup"
        return f'<article class="duel" data-preview="{n["kind"]}-{n["id"]}"><div class="duel-head"><strong>{esc(match_label(n))}</strong>Week {n["week"]}</div><div class="faceoff">{face(a,ea)}<div class="vs">VS</div>{face(b,eb)}</div><div class="form-bar" aria-hidden="true"><div class="left" style="width:{share:.2f}%"></div><div class="right" style="width:{100-share:.2f}%"></div></div><p class="edge">Form edge: <b>{name(fav) if fav else "Even"}</b> · {fmt(abs(ea-eb))} pts</p><p class="pos-edges">{advantage or "No comparable latest position scores"}</p><details><summary>Latest counted positional scores {chev()}</summary><p>{name(a)}: {pos(pa)}</p><p>{name(b)}: {pos(pb)}</p></details></article>'
    if upcoming:
        primary=[n for n in upcoming if title_path(n) or (n["kind"]=="toilet" and n["placement"] in (None,1))]
        secondary=[n for n in upcoming if n not in primary]
        parts.append('<p class="small" style="margin-bottom:12px">Form estimates: 50% regular-season scoring average, 50% last three available scores. Not win probabilities or injury-adjusted projections.</p><div class="duel-grid">')
        parts.extend(duel(n) for n in primary);parts.append('</div>')
        contenders=sorted({i for n in upcoming if title_path(n) for i in (n["a"],n["b"])},key=lambda i:(-estimate[i],i))
        if contenders:
            i=contenders[0]
            parts.append(f'<div class="favorite">{avatar(i)}<div><div class="kicker">Title-track form favorite</div><h3>{name(i)}</h3></div><div class="score">{fmt(estimate[i])}</div></div>')
        if secondary:
            parts.append('<details class="drawer"><summary>Other matchup previews '+chev()+'</summary><div class="duel-grid">')
            parts.extend(duel(n) for n in secondary);parts.append('</div></details>')
    else:
        parts.append('<p>No remaining matchups to preview.</p>')
    parts.append('</section>')
    parts.append(section("State of every bro","Tap a franchise for its full film room.","stories")+'<div class="story-list">')
    for i in sorted(teams,key=lambda i:regular[i]["regular_rank"]):
        f=by.get(i);st=states[i];s=storymap.get(i)
        parts.append(f'<details class="story" data-team="{i}"><summary>{avatar(i)}<div class="bio"><b>{name(i)}</b><small>{esc(st["status"])}</small></div><span class="score">{fmt(f["weekly_points"]) if f else "—"}</span>{chev()}</summary><div class="story-body">')
        if s and f:
            parts.append(f'<h3 class="story-headline">{esc(s["headline"])}</h3>')
            parts.extend(f'<p>{esc(s[k])}</p>' for k in ("film_room","bigger_conspiracy","next_episode"))
            parts.append('<div class="scorers"><b>Top counted scorers:</b> '+", ".join(f'{esc(p["name"])} {fmt(p["points"])}' for p in f["counted_best_ball"]["top_five"][:3])+'</div>')
        else:
            parts.append('<p>No counted score available; no synthetic matchup or commentary.</p>')
        parts.append('</div></details>')
    parts.append('</div></section>')
    parts.append(section("NFL Reality Check","Three real-life explosions from the same week.")+'<div class="nfl-grid">')
    for p in snapshot["players"]:
        pid=p.get("espn_id");photo=f'https://a.espncdn.com/i/headshots/nfl/players/full/{esc(pid)}.png' if pid and str(pid).isdigit() else 'assets/nfl-headshots/default.svg'
        parts.append(f'<article class="nfl" data-nfl-kind="{esc(p["kind"])}"><span class="kicker">{esc(p["label"])}</span><div class="nfl-identity"><img class="nfl-headshot" src="{photo}" alt="" loading="lazy" onerror="this.onerror=null;this.src=\'assets/nfl-headshots/default.svg\'"><div><h3>{esc(p["name"])}</h3><span class="small">{esc(p.get("team",""))} vs {esc(p.get("opponent",""))}</span></div></div><p>{esc(p["story"])}</p>{chips(p["metrics"])}</article>')
    parts.append('</div></section>')
    parts.append(section("The receipts vault","The numbers are here when you want them.","receipts"))
    parts.append('<details class="drawer"><summary>Week '+str(latest)+' scoring &amp; all-play '+chev()+'</summary><div class="scroll"><p class="small">All-play compares '+str(len(facts))+' scored rosters, including scored byes. It is not a head-to-head record.</p><table><tr><th>Rank</th><th>Manager</th><th>Result</th><th>Pts</th><th>All-play</th></tr>')
    for f in ranked:
        ties=f'-{f["weekly_allplay_ties"]}' if f["weekly_allplay_ties"] else ''
        parts.append(f'<tr><td>#{f["weekly_rank"]}</td><td>{esc(f["manager"])}</td><td>{esc(f["postseason"]["status"])}</td><td>{fmt(f["weekly_points"])}</td><td>{f["weekly_allplay_wins"]}-{f["weekly_allplay_losses"]}{ties}</td></tr>')
    parts.append('</table></div></details><details class="drawer"><summary>Final regular-season standings '+chev()+'</summary><div class="scroll"><p class="small">Frozen through Week '+str(start-1)+'. Postseason points and outcomes do not modify these records or schedule luck.</p><table><tr><th>Rank</th><th>Manager</th><th>Record</th><th>Points</th><th>Luck</th></tr>')
    for i in sorted(regular,key=lambda i:regular[i]["regular_rank"]):
        r=regular[i];tie=f'-{r["ties"]}' if r["ties"] else ''
        parts.append(f'<tr><td>{r["regular_rank"]}</td><td>{name(i)}</td><td>{r["wins"]}-{r["losses"]}{tie}</td><td>{fmt(r["points"])}</td><td>{r["luck"]:+.2f}</td></tr>')
    parts.append('</table><a class="archive-link" href="regular-season.html">Open complete regular-season archive →</a></div></details><a class="archive-link" href="regular-season.html">← Full regular-season edition</a></section>')
    parts.append(f'<p id="report-freshness" class="freshness">Week {latest} verified · {len(facts)} scored teams · {len(awards)} approved awards · {len(stories)} approved team stories · 3 NFL cards.</p><footer>DIENASTY 4 LYFE<p>Finalized Week {latest} · Report generated {esc(now)} · Sleeper league {LEAGUE_ID} · NFL data: {esc(snapshot.get("source"))}.</p></footer></main></body></html>')
    return "".join(parts)

def rerender():
    """Regenerate only presentation from the published, independently approved archive."""
    status=json.loads(Path("data/report_status.json").read_text())
    if status.get("mode")!="playoff" or status.get("editorial_approved") is not True:
        raise ValueError("No approved playoff report to restyle")
    week=status["week"]
    evidence=json.loads(Path(f"data/playoff/{SEASON}_{week}.json").read_text())
    teams={int(k):v for k,v in evidence["teams"].items()}
    regular={int(k):v for k,v in evidence["regular"].items()}
    estimates={int(k):v for k,v in evidence["estimates"].items()}
    bracket=evidence["bracket"];start=evidence["start"]
    states={i:team_state(i,bracket,start,week) for i in teams}
    awards=json.loads(Path(f"data/awardz/{SEASON}_{week}.json").read_text())["awards"]
    stories=json.loads(Path(f"data/narratives/{SEASON}_{week}.json").read_text())["managers"]
    nfl=json.loads(Path(f"data/nfl_week_{SEASON}_{week}.json").read_text())
    content=render(teams,regular,bracket,states,evidence["facts"],awards,stories,nfl,start,week,estimates,evidence["generated_at"])
    Path("index.html").write_text(content,encoding="utf-8")
    print(f"Restyled verified Week {week} using archived content; no API calls.")
if __name__=="__main__":rerender()
