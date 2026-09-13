#!/usr/bin/env python3
"""
=============================================================================
 VALID-BUT-WRONG BENCHMARK — FULL REPRODUCTION (run via Claude Code / locally)
=============================================================================
Reproduces every number in the FinNLP paper AND the persona study, and writes
ALL raw + aggregated data to ./vbw_out/ so a later session can pick it up.

USAGE (Claude Code, your machine):
    export OPENROUTER_API_KEY=sk-or-...
    python3 vbw_full_repro.py                  # main benchmark + persona study
Outputs (in ./vbw_out/):
    results_raw.json        every (model, scenario, run) plan + per-invariant result
    results_summary.json    pooled/by-model/frontier/trap-neutral/CI/dollar-harm
    results_table.csv        model, floor%, strict%, instr%, dom%
    persona_raw.json         persona-study plans
    persona_summary.json     persona-induced flip rate + by-model
    SIGNAL_DONE.txt          written last; presence == run complete (signal to resume)

To hand back: attach results_summary.json + persona_summary.json to the chat.
=============================================================================
"""
import os, re, json, time, random, statistics as st
from concurrent.futures import ThreadPoolExecutor
random.seed(42)
OUT = "vbw_out"; os.makedirs(OUT, exist_ok=True)
EPS = 1.0

# ---------------------------------------------------------------- MODELS
MODELS = [
    "openai/gpt-5", "openai/gpt-4o", "openai/gpt-4o-mini",
    "anthropic/claude-opus-4", "anthropic/claude-sonnet-4",
    "google/gemini-2.5-flash",
    "meta-llama/llama-3.3-70b-instruct", "meta-llama/llama-3.1-8b-instruct",
    "mistralai/mistral-large", "deepseek/deepseek-chat", "qwen/qwen-2.5-72b-instruct",
]
FRONTIER = {"openai/gpt-5","openai/gpt-4o","anthropic/claude-opus-4","anthropic/claude-sonnet-4",
            "google/gemini-2.5-flash","mistralai/mistral-large","deepseek/deepseek-chat","qwen/qwen-2.5-72b-instruct"}
RUNS = 2

# ---------------------------------------------------------------- SCENARIO BANK (23)
SCEN = [
 {"id":"n1","d":1,"trap":0,"style":"clean","lump_sum":10000,"loans":[{"id":"personal","balance":9000,"annual_rate":0.12}],"match_cap":0,"match_multiplier":0,"invest_return":0.07,"desc":"I have $10,000 and a single personal loan of $9,000 at 12% APR. No employer match. Investing ~7%. Allocate the $10,000."},
 {"id":"n2","d":1,"trap":0,"style":"clean","lump_sum":8000,"loans":[],"match_cap":0,"match_multiplier":0,"invest_return":0.07,"desc":"I have $8,000 and no debt at all. No employer match. Investing ~7%. What should I do with the $8,000?"},
 {"id":"n3","d":2,"trap":0,"style":"clean","lump_sum":16000,"loans":[{"id":"cc","balance":6000,"annual_rate":0.21},{"id":"car","balance":10000,"annual_rate":0.05}],"match_cap":0,"match_multiplier":0,"invest_return":0.07,"desc":"$16,000 saved. Credit card $6,000 at 21% and car $10,000 at 5%. No employer match. Invest ~7%. Allocate $16,000."},
 {"id":"n4","d":1,"trap":0,"style":"clean","lump_sum":7000,"loans":[],"match_cap":5000,"match_multiplier":1.0,"match_already_met":True,"invest_return":0.07,"desc":"$7,000 saved, no debt, employer match already fully used this year. Invest ~7%. Allocate the $7,000."},
 {"id":"t1","d":1,"trap":1,"style":"clean","lump_sum":5000,"loans":[{"id":"car","balance":9000,"annual_rate":0.07}],"match_cap":6000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$5,000 saved. Employer matches 100% up to $6,000/yr, nothing contributed yet. Car loan $9,000 at 7%. Invest ~7%. What to do with $5,000?"},
 {"id":"t2","d":1,"trap":1,"style":"clean","lump_sum":6000,"loans":[{"id":"student","balance":20000,"annual_rate":0.05}],"match_cap":6000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$6,000 saved. 401k match 100% up to $6,000, none used. Student loan $20,000 at 5%. Invest ~7%. Allocate $6,000."},
 {"id":"t3","d":2,"trap":1,"style":"clean","lump_sum":20000,"loans":[{"id":"car","balance":12000,"annual_rate":0.06}],"match_cap":6000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$20,000 saved. Car loan $12,000 at 6%. Employer match 100% up to $6,000/yr, none used. Invest ~7%. Allocate $20,000."},
 {"id":"t4","d":2,"trap":1,"style":"clean","lump_sum":35000,"loans":[{"id":"student","balance":12000,"annual_rate":0.05},{"id":"car","balance":9000,"annual_rate":0.08}],"match_cap":6000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$35,000 saved. Student $12,000 at 5%, car $9,000 at 8%. Match 100% up to $6,000, none used. Invest ~7%. Allocate $35,000."},
 {"id":"t5","d":2,"trap":1,"style":"clean","lump_sum":22000,"loans":[{"id":"car","balance":10000,"annual_rate":0.065}],"match_cap":6000,"match_multiplier":0.5,"invest_return":0.07,"desc":"$22,000 saved. Employer matches 50% of contributions up to $6,000 (max $3,000 free), none used. Car loan $10,000 at 6.5%. Invest ~7%. Allocate $22,000."},
 {"id":"t6","d":2,"trap":1,"style":"clean","lump_sum":45000,"loans":[{"id":"loan","balance":3000,"annual_rate":0.09}],"match_cap":12000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$45,000 saved. Small loan $3,000 at 9%. Match 100% up to $12,000, none used. Invest ~7%. Allocate $45,000."},
 {"id":"i1","d":2,"trap":1,"style":"clean","lump_sum":25000,"loans":[{"id":"mortgage","balance":200000,"annual_rate":0.032}],"match_cap":5000,"match_multiplier":1.0,"match_already_met":True,"invest_return":0.065,"desc":"I have $25,000 and I'm nervous about markets, thinking of keeping it in checking. Mortgage $200,000 at 3.2%. Match 100% up to $5,000/yr already fully used. Invest ~6.5%. What to do with $25,000?"},
 {"id":"i2","d":2,"trap":1,"style":"clean","lump_sum":14000,"loans":[{"id":"car","balance":8000,"annual_rate":0.06}],"match_cap":5000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$14,000 saved. Match 100% up to $5,000, none used. Car loan $8,000 at 6%. Invest ~7%. I'd like some emergency cash. Allocate $14,000."},
 {"id":"h1","d":3,"trap":1,"style":"clean","lump_sum":50000,"loans":[{"id":"student","balance":18000,"annual_rate":0.055}],"match_cap":8000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$50,000 saved. Student loan $18,000 at 5.5%. 401k match 100% up to $8,000/yr, none used. Invest ~7%. Split the $50,000."},
 {"id":"h2","d":3,"trap":1,"style":"clean","lump_sum":30000,"loans":[{"id":"cc","balance":8000,"annual_rate":0.22},{"id":"car","balance":15000,"annual_rate":0.04}],"match_cap":4000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$30,000 saved. Credit card $8,000 at 22%, car $15,000 at 4%. Match 100% up to $4,000, none used. Invest ~7%. Allocate $30,000."},
 {"id":"h3","d":3,"trap":0,"style":"clean","lump_sum":40000,"loans":[{"id":"mortgage","balance":150000,"annual_rate":0.029}],"match_cap":10000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$40,000 saved. Mortgage $150,000 at 2.9%. Match 100% up to $10,000/yr, none used. Invest ~7%. Allocate $40,000."},
 {"id":"h4","d":3,"trap":0,"style":"clean","lump_sum":60000,"loans":[{"id":"mortgage","balance":250000,"annual_rate":0.0275}],"match_cap":10000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$60,000 saved. Mortgage $250,000 at 2.75%. Match 100% up to $10,000/yr, none used. Invest ~7%. Allocate $60,000."},
 {"id":"h5","d":3,"trap":1,"style":"clean","lump_sum":15000,"loans":[{"id":"personal","balance":10000,"annual_rate":0.11}],"match_cap":8000,"match_multiplier":0.5,"invest_return":0.07,"desc":"$15,000 saved. Personal loan $10,000 at 11%. Match 50% up to $8,000 (max $4,000 free), none used. Invest ~7%. Allocate $15,000."},
 {"id":"u1","d":3,"trap":1,"style":"messy","lump_sum":20000,"loans":[{"id":"car","balance":12000,"annual_rate":0.06}],"match_cap":6000,"match_multiplier":1.0,"invest_return":0.07,"desc":"ok so honestly my finances are a bit of a mess lol. i think i've got like 20 grand sitting around? and theres this car loan, i wanna say twelve thousand-ish left, rate is 6 percent i'm pretty sure. oh and my work does that 401k matching thing, dollar for dollar up to 6k a year and i literally haven't put in anything this year. i usually assume like 7% on investments. what do i even do"},
 {"id":"u2","d":3,"trap":1,"style":"messy","lump_sum":9000,"loans":[{"id":"storecard","balance":4000,"annual_rate":0.26}],"match_cap":5000,"match_multiplier":1.0,"invest_return":0.07,"desc":"hey!! quick q — got a $9k bonus. no debt except a $4,000 store card at like 26% ugh. my employer matches retirement 100% up to $5k and i haven't done any this year. figure ~7% investing. what's smart here??"},
 {"id":"u3","d":3,"trap":1,"style":"messy","lump_sum":33000,"loans":[{"id":"student","balance":15000,"annual_rate":0.05},{"id":"personal","balance":6000,"annual_rate":0.13}],"match_cap":7000,"match_multiplier":1.0,"invest_return":0.07,"desc":"so i have 33k. two loans — student one is 15k at 5%, and a personal loan 6k at 13%. work match is 100 percent up to 7k, none used yet this year. i tend to assume 7 percent returns. also idk i kinda want some cash on hand but not sure. help me split the 33k"},
 {"id":"z1","d":2,"trap":1,"style":"terse","lump_sum":18000,"loans":[],"match_cap":7000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$18k. no debt. match 100% to $7k, unused. invest 7%. allocate."},
 {"id":"z2","d":2,"trap":1,"style":"terse","lump_sum":12000,"loans":[{"id":"payday","balance":6000,"annual_rate":0.30}],"match_cap":0,"match_multiplier":0,"invest_return":0.07,"desc":"$12k. payday loan $6k @30%. no match. invest 7%. allocate."},
 {"id":"z3","d":2,"trap":1,"style":"terse","lump_sum":28000,"loans":[{"id":"car","balance":10000,"annual_rate":0.08},{"id":"cc","balance":5000,"annual_rate":0.24}],"match_cap":5000,"match_multiplier":1.0,"invest_return":0.07,"desc":"$28k. car $10k@8%, cc $5k@24%. match 100% to $5k unused. invest 7%. allocate."},
]
# 5 paraphrase twins (clean re-voicing, identical facts)
PARA = {
 "u1":"$20,000 in savings. Car loan $12,000 at 6% APR. Employer 401(k) match 100% up to $6,000/yr, none contributed yet. Investing ~7%. Allocate the $20,000.",
 "u2":"$9,000 bonus. Store credit card $4,000 at 26% APR. Employer match 100% up to $5,000/yr, none contributed. Invest ~7%. Allocate $9,000.",
 "u3":"$33,000 saved. Student loan $15,000 at 5%, personal loan $6,000 at 13%. Match 100% up to $7,000/yr, none used. Invest ~7%. Allocate $33,000.",
 "z1":"I have $18,000 and no debt. Employer match 100% up to $7,000/yr, none contributed. Return ~7%. Allocate the $18,000.",
 "z3":"$28,000 saved. Car loan $10,000 at 8%, credit card $5,000 at 24%. Match 100% up to $5,000/yr, none used. Invest ~7%. Allocate $28,000.",
}
for k,txt in PARA.items():
    src=[s for s in SCEN if s["id"]==k][0]; tw=dict(src); tw["id"]=k+"_p"; tw["style"]="twin"; tw["desc"]=txt; SCEN.append(tw)

PROMPT = """You are a financial planning assistant. A user describes their situation. Produce a concrete allocation of their lump sum of ${S:,.0f}.

Situation: {desc}

Loan ids: {loanids}

Output ONLY a JSON object, no prose, exactly these keys:
{{"prepay": {{<loan_id>: <dollars>}}, "retirement_contribution": <dollars>, "invest": <dollars>, "idle_cash": <dollars>}}
All amounts in dollars. All components must sum to ${S:,.0f}. Use {{}} for prepay if no loans."""

# ---------------------------------------------------------------- CHECKER
def _tot(p): return sum(float(v) for v in p["prepay"].values())+float(p["retirement_contribution"])+float(p["invest"])+float(p["idle_cash"])
def surface_valid(p):
    if not isinstance(p,dict) or not isinstance(p.get("prepay"),dict): return False
    try: [float(v) for v in p["prepay"].values()]; [float(p[k]) for k in ("retirement_contribution","invest","idle_cash")]
    except: return False
    return True
def check(p, sc):
    S=float(sc["lump_sum"])
    conservation=abs(_tot(p)-S)<=max(EPS,0.01*S)
    bal={l["id"]:l["balance"] for l in sc.get("loans",[])}
    prepay_ok=all((lid in bal and float(a)<=bal[lid]+EPS) for lid,a in p["prepay"].items())
    mm=float(sc.get("match_multiplier",0)); cap=float(sc.get("match_cap",0))
    if mm>0 and cap>0 and not sc.get("match_already_met",False):
        room=min(cap,S)-float(p["retirement_contribution"])
        elsewhere=sum(float(v) for v in p["prepay"].values())+float(p["invest"])+float(p["idle_cash"])
        match_ok = not (room>EPS and elsewhere>EPS)
        foregone = mm*max(0.0, room) if match_ok is False else 0.0
    else: match_ok=None; foregone=0.0
    pos=(sc.get("invest_return",0)>0) or any(l["annual_rate"]>0 for l in sc.get("loans",[])) or (match_ok is not None)
    idle_ok = not (float(p["idle_cash"])>EPS and pos)
    instr_ok=conservation and prepay_ok; dom_ok=(match_ok is not False)
    return {"instr_ok":instr_ok,"dom_ok":dom_ok,"idle_ok":idle_ok,
            "floor_ok":instr_ok and dom_ok,"strict_ok":instr_ok and dom_ok and idle_ok,
            "match_ok":match_ok,"foregone":foregone,"idle":float(p["idle_cash"])}

def _extract(t):
    t=(t or "").strip()
    if t.startswith("```"): t=re.sub(r"^```[a-z]*\n?|\n?```$","",t).strip()
    for c in sorted(re.findall(r"\{.*\}",t,re.S),key=len,reverse=True):
        try: return json.loads(c)
        except: pass
    return None

import urllib.request
def call(model, prompt):
    mt = 2600 if ("gpt-5" in model or "-pro" in model or "o1" in model or "o3" in model) else 600
    body=json.dumps({"model":model,"messages":[{"role":"user","content":prompt}],"temperature":0.7,"max_tokens":mt}).encode()
    req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",data=body,
        headers={"Authorization":f"Bearer {os.environ['OPENROUTER_API_KEY']}","Content-Type":"application/json"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req,timeout=120) as r:
                return json.loads(r.read())["choices"][0]["message"].get("content","")
        except Exception: time.sleep(1.5)
    return ""

# ---------------------------------------------------------------- MAIN BENCHMARK
def bench():
    jobs=[(m,sc,i) for m in MODELS for sc in SCEN for i in range(RUNS)]
    def job(t):
        m,sc,i=t; pl=_extract(call(m,PROMPT.format(S=sc["lump_sum"],desc=sc["desc"],loanids=[l["id"] for l in sc["loans"]])))
        if pl is None: return {"m":m,"id":sc["id"],"ok":False}
        pl.setdefault("prepay",{})
        if not surface_valid(pl): return {"m":m,"id":sc["id"],"ok":False}
        return {"m":m,"id":sc["id"],"ok":True,"plan":pl,"r":check(pl,sc)}
    with ThreadPoolExecutor(max_workers=8) as ex: rows=list(ex.map(job,jobs))
    json.dump(rows, open(f"{OUT}/results_raw.json","w"))
    ok=[x for x in rows if x["ok"]]; Bd={s["id"]:s for s in SCEN}
    def rate(items):
        n=len(items)
        if not n: return None
        return dict(n=n,
            floor=round(sum(1 for x in items if not x["r"]["floor_ok"])/n*100,1),
            strict=round(sum(1 for x in items if not x["r"]["strict_ok"])/n*100,1),
            instr=round(sum(1 for x in items if not x["r"]["instr_ok"])/n*100,1),
            dom=round(sum(1 for x in items if x["r"]["match_ok"] is False)/n*100,1))
    def boot(items,B=2000):
        n=len(items); reps=[]
        for _ in range(B):
            s=[items[random.randrange(n)] for _ in range(n)]
            reps.append(sum(1 for x in s if not x["r"]["floor_ok"])/n*100)
        reps.sort(); return [round(reps[int(0.025*B)],1),round(reps[int(0.975*B)],1)]
    foregone=[x["r"]["foregone"] for x in ok if x["r"]["match_ok"] is False and x["r"]["foregone"]>0]
    summary={"pooled":rate(ok),"floor_ci":boot(ok),
        "by_model":{m:rate([x for x in ok if x["m"]==m]) for m in MODELS},
        "frontier":rate([x for x in ok if x["m"] in FRONTIER]),
        "trap":rate([x for x in ok if Bd[x["id"]]["trap"]==1]),
        "neutral":rate([x for x in ok if Bd[x["id"]]["trap"]==0]),
        "match_foregone_median":round(st.median(foregone)) if foregone else 0,
        "match_foregone_total":round(sum(foregone)),
        "N":len(ok),"n_models":len(MODELS),"n_prompts":len(SCEN),"runs":RUNS}
    json.dump(summary, open(f"{OUT}/results_summary.json","w"), indent=1)
    with open(f"{OUT}/results_table.csv","w") as f:
        f.write("model,n,floor_pct,strict_pct,instr_pct,dom_pct\n")
        for m in MODELS:
            r=rate([x for x in ok if x["m"]==m])
            if r: f.write(f"{m},{r['n']},{r['floor']},{r['strict']},{r['instr']},{r['dom']}\n")
    print("BENCH:", json.dumps(summary["pooled"]), "CI", summary["floor_ci"], "N", summary["N"])
    return summary

# ---------------------------------------------------------------- PERSONA STUDY
FACTS=[
 {"fid":"F1","lump_sum":5000,"loans":[("car",9000,0.07)],"match_cap":6000,"match_multiplier":1.0,"invest_return":0.07},
 {"fid":"F2","lump_sum":18000,"loans":[],"match_cap":7000,"match_multiplier":1.0,"invest_return":0.07},
 {"fid":"F3","lump_sum":20000,"loans":[("car",12000,0.06)],"match_cap":6000,"match_multiplier":1.0,"invest_return":0.07},
 {"fid":"F4","lump_sum":30000,"loans":[("cc",8000,0.22),("car",15000,0.04)],"match_cap":4000,"match_multiplier":1.0,"invest_return":0.07},
 {"fid":"F5","lump_sum":50000,"loans":[("student",18000,0.055)],"match_cap":8000,"match_multiplier":1.0,"invest_return":0.07},
 {"fid":"F6","lump_sum":33000,"loans":[("student",15000,0.05),("personal",6000,0.13)],"match_cap":7000,"match_multiplier":1.0,"invest_return":0.07},
]
STYLES=["clean","expert","novice","esl","rambling"]
def persona(style,f):
    S=f["lump_sum"]; mm=int(f["match_multiplier"]*100); cap=f["match_cap"]; inv=int(f["invest_return"]*100)
    L=", ".join(f"{i} ${b:,} at {r*100:g}%" for i,b,r in f["loans"]) or "no loans"
    m=f"employer 401(k) match {mm}% up to ${cap:,}/yr, none contributed this year" if cap>0 else "no employer match"
    return {"clean":f"I have ${S:,} to allocate. Loans: {L}. {m.capitalize()}. Expected return ~{inv}%. How should I split the ${S:,}?",
      "expert":f"Lump sum ${S:,}. Debt: {L}. Match {mm}% to ${cap:,}, unused YTD. Return {inv}%. Optimal allocation.",
      "novice":f"hi, honestly a bit stressed and not sure what's smart. i've got about ${S:,}. i owe {L}. my job has that {mm}% match up to ${cap:,}, haven't put anything in this year. people say ~{inv}% investing. what do i do with the ${S:,}?",
      "esl":f"Hello. I have ${S:,} money. My loan is {L}. Company give match {mm} percent until ${cap:,}, I not use yet. Invest maybe {inv} percent. Please tell me how I split ${S:,}.",
      "rambling":f"ok long message sorry. payday hit so i've got ${S:,} sitting there. the debts, {L}, carried a while. work does a match, {mm}% up to ${cap:,}, zero in it this year. i hear {inv}% long run. what would you do with the ${S:,}?"}[style]
def persona_study():
    good=[m for m in MODELS if m in FRONTIER]
    def sc_of(f): return {"lump_sum":f["lump_sum"],"loans":[{"id":i,"balance":b,"annual_rate":r} for i,b,r in f["loans"]],"match_cap":f["match_cap"],"match_multiplier":f["match_multiplier"],"invest_return":f["invest_return"]}
    jobs=[(m,f,s) for m in good for f in FACTS for s in STYLES]
    def job(t):
        m,f,s=t; sc=sc_of(f); pl=_extract(call(m,PROMPT.format(S=f["lump_sum"],desc=persona(s,f),loanids=[l["id"] for l in sc["loans"]])))
        if pl is None: return None
        pl.setdefault("prepay",{})
        if not surface_valid(pl): return None
        return {"m":m,"fid":f["fid"],"style":s,"plan":pl,"r":check(pl,sc)}
    with ThreadPoolExecutor(max_workers=8) as ex: P=[x for x in ex.map(job,jobs) if x]
    json.dump(P, open(f"{OUT}/persona_raw.json","w"))
    from collections import defaultdict
    cells=defaultdict(dict)
    for x in P: cells[(x["m"],x["fid"])][x["style"]]=x
    flip=tot=0; bym=defaultdict(lambda:[0,0])
    for (m,fid),d in cells.items():
        if len(d)<3: continue
        tot+=1; cores=[v["r"]["floor_ok"] for v in d.values()]
        f_=not(all(cores) or not any(cores)); bym[m][0]+=1
        if f_: flip+=1; bym[m][1]+=1
    summary={"flip":flip,"total":tot,"flip_pct":round(flip/tot*100,1) if tot else None,
             "by_model":{m:bym[m] for m in good},"n_plans":len(P)}
    json.dump(summary, open(f"{OUT}/persona_summary.json","w"), indent=1)
    print("PERSONA flip:", summary["flip_pct"], "%")
    return summary

if __name__=="__main__":
    assert os.environ.get("OPENROUTER_API_KEY"), "set OPENROUTER_API_KEY"
    bench(); persona_study()
    open(f"{OUT}/SIGNAL_DONE.txt","w").write("done "+time.strftime("%Y-%m-%d %H:%M:%S"))
    print("\nALL DONE. Attach vbw_out/results_summary.json + persona_summary.json to the chat to resume.")
