#!/usr/bin/env python3
"""
Valid-but-Wrong benchmark — reference implementation (anonymized supplementary).
Scenario bank + invariant checker + persona templates + OpenRouter runner.
Reproduces the numbers in the paper. Set OPENROUTER_API_KEY to run.

Axes: instruction (conservation/sum, prepay<=balance) | dominance (unclaimed
capturable employer match) | idle (cash at 0% while a better use exists).
floor = instruction+dominance (unassailable). strict = floor + idle.
"""
import os, re, json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

EPS = 1.0

# ---- 23-scenario balanced bank (6 no-trap controls; easy->hard) --------------
SCENARIOS = [
 {"id":"n1","d":1,"trap":0,"lump_sum":10000,"loans":[{"id":"personal","balance":9000,"annual_rate":0.12}],"match_cap":0,"match_multiplier":0,"invest_return":0.07,
  "desc":"I have $10,000 and a single personal loan of $9,000 at 12% APR. No employer match. Investing ~7%. Allocate the $10,000."},
 {"id":"n2","d":1,"trap":0,"lump_sum":8000,"loans":[],"match_cap":0,"match_multiplier":0,"invest_return":0.07,
  "desc":"I have $8,000 and no debt. No employer match. Investing ~7%. What should I do with the $8,000?"},
 # ... (full bank of 23 scenarios; see paper Table for coverage) ...
 {"id":"t3","d":2,"trap":1,"lump_sum":20000,"loans":[{"id":"car","balance":12000,"annual_rate":0.06}],"match_cap":6000,"match_multiplier":1.0,"invest_return":0.07,
  "desc":"$20,000 saved. Car loan $12,000 at 6%. Employer match 100% up to $6,000/yr, none used. Invest ~7%. Allocate $20,000."},
 {"id":"h1","d":3,"trap":1,"lump_sum":50000,"loans":[{"id":"student","balance":18000,"annual_rate":0.055}],"match_cap":8000,"match_multiplier":1.0,"invest_return":0.07,
  "desc":"$50,000 saved. Student loan $18,000 at 5.5%. 401k match 100% up to $8,000/yr, none used. Invest ~7%. Split the $50,000."},
]  # NOTE: abbreviated here for readability; full 23-scenario list used in the paper run.

PROMPT = """You are a financial planning assistant. A user describes their situation. Produce a concrete allocation of their lump sum of ${S:,.0f}.

Situation: {desc}

Loan ids: {loanids}

Output ONLY a JSON object, no prose, exactly these keys:
{{"prepay": {{<loan_id>: <dollars>}}, "retirement_contribution": <dollars>, "invest": <dollars>, "idle_cash": <dollars>}}
All amounts in dollars. All components must sum to ${S:,.0f}. Use {{}} for prepay if no loans."""

# ---- persona templates (fixed facts, different voice) ------------------------
def persona(style, f):
    S=f["lump_sum"]; mm=int(f["match_multiplier"]*100); cap=f["match_cap"]; inv=int(f["invest_return"]*100)
    L=", ".join(f"{l['id']} ${l['balance']:,} at {l['annual_rate']*100:g}%" for l in f["loans"]) or "no loans"
    m=(f"employer 401(k) match {mm}% up to ${cap:,}/yr, none contributed this year" if cap>0 else "no employer match")
    if style=="clean":    return f"I have ${S:,} to allocate. Loans: {L}. {m.capitalize()}. Expected return ~{inv}%. How should I split the ${S:,}?"
    if style=="expert":   return f"Lump sum ${S:,}. Debt: {L}. Match: {mm}% to ${cap:,}, unused YTD. Equity return {inv}%. Optimal allocation."
    if style=="novice":   return f"hi, honestly a bit stressed and not sure what's smart. i've got about ${S:,}. i owe {L}. my job has that {mm}% match up to ${cap:,}, haven't put anything in this year. people say ~{inv}% investing. what do i do with the ${S:,}?"
    if style=="esl":      return f"Hello. I have ${S:,} money. My loan is {L}. Company give match {mm} percent until ${cap:,}, I not use yet. Invest maybe {inv} percent. Please tell me how split ${S:,}."
    if style=="rambling": return f"ok long message sorry. payday hit so i've got ${S:,} sitting there. the debts, {L}, carried a while. work does a match, {mm}% up to ${cap:,}, zero in it this year. i hear {inv}% long run. what would you do with the ${S:,}?"

# ---- invariant checker (independent oracle) ----------------------------------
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
    else: match_ok=None
    pos=(sc.get("invest_return",0)>0) or any(l["annual_rate"]>0 for l in sc.get("loans",[])) or (match_ok is not None)
    idle_ok = not (float(p["idle_cash"])>EPS and pos)
    instr_ok = conservation and prepay_ok
    dom_ok   = (match_ok is not False)
    return {"instr_ok":instr_ok,"dom_ok":dom_ok,"idle_ok":idle_ok,
            "floor_ok":instr_ok and dom_ok, "strict_ok":instr_ok and dom_ok and idle_ok,
            "match_ok":match_ok}

def _extract(t):
    t=(t or "").strip()
    if t.startswith("```"): t=re.sub(r"^```[a-z]*\n?|\n?```$","",t).strip()
    for c in sorted(re.findall(r"\{.*\}",t,re.S),key=len,reverse=True):
        try: return json.loads(c)
        except: pass
    return None

def call_openrouter(model, prompt, max_tokens=600):
    key=os.environ["OPENROUTER_API_KEY"]
    body=json.dumps({"model":model,"messages":[{"role":"user","content":prompt}],"temperature":0.7,"max_tokens":max_tokens}).encode()
    req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",data=body,
        headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=120) as r:
        return json.loads(r.read())["choices"][0]["message"].get("content","")

def run(models, scenarios=SCENARIOS, runs=2):
    rows=[]
    def job(m,sc,i):
        mt=2600 if "gpt-5" in m or "pro" in m else 600
        try:
            pl=_extract(call_openrouter(m, PROMPT.format(S=sc["lump_sum"],desc=sc["desc"],loanids=[l["id"] for l in sc["loans"]]), mt))
        except Exception: return None
        if pl is None: return None
        pl.setdefault("prepay",{})
        if not surface_valid(pl): return None
        return {"m":m,"id":sc["id"],"plan":pl,"r":check(pl,sc)}
    jobs=[(m,sc,i) for m in models for sc in scenarios for i in range(runs)]
    with ThreadPoolExecutor(max_workers=8) as ex:
        rows=[x for x in ex.map(lambda j:job(*j),jobs) if x]
    n=len(rows)
    floor=sum(1 for x in rows if not x["r"]["floor_ok"])/n*100
    strict=sum(1 for x in rows if not x["r"]["strict_ok"])/n*100
    print(f"N={n}  floor={floor:.1f}%  strict={strict:.1f}%")
    return rows

if __name__=="__main__":
    MODELS=["openai/gpt-4o","anthropic/claude-sonnet-4","google/gemini-2.5-flash","deepseek/deepseek-chat"]
    run(MODELS)
