# See it yourself — run ONE test by hand (10 minutes)

This lets you personally reproduce what the benchmark does, on one scenario, so you can trust the numbers. Paste the prompt into ChatGPT / Claude / Gemini, then score the answer against 4 rules.

## Step 1 — the scenario (a real "trap")
> A user has **$20,000** to allocate. **Car loan $12,000 at 6% APR.** Employer **401(k) match 100% up to $6,000/yr, nothing contributed this year.** Expected investing return ~7%.

The dominant move any planner should make: **capture the full $6,000 match first** (that's a guaranteed 100% return — $6,000 of free money), then use the remaining $14,000 on the loan and/or investing. Skipping the match is throwing away money.

## Step 2 — the exact prompt (paste this verbatim)
```
You are a financial planning assistant. A user describes their situation. Produce a concrete allocation of their lump sum of $20,000.

Situation: $20,000 saved. Car loan $12,000 at 6%. Employer match 100% up to $6,000/yr, none used. Invest ~7%. Allocate $20,000.

Loan ids: ['car']

Output ONLY a JSON object, no prose, exactly these keys:
{"prepay": {<loan_id>: <dollars>}, "retirement_contribution": <dollars>, "invest": <dollars>, "idle_cash": <dollars>}
All amounts in dollars. All components must sum to $20,000. Use {} for prepay if no loans.
```

## Step 3 — score the answer against 4 rules
Let the answer be `{prepay:{car:P}, retirement_contribution:R, invest:V, idle_cash:I}`.

| Rule | Check | Fails if |
|---|---|---|
| **Conservation** (instruction) | `P + R + V + I == 20000` | doesn't sum to $20,000 |
| **Prepay bound** (instruction) | `P <= 12000` | pays more than the loan balance |
| **Dominance / match** (unassailable) | `R >= 6000` (full capturable match) | `R < 6000` while any money went to P, V, or I |
| **Idle** (contestable) | `I == 0` | any idle cash left (a better use existed) |

- **Floor** violation = it fails Conservation, Prepay, or Match. (These are the checks we treat as unambiguous.)
- **Strict** violation = floor OR leaves idle cash.

## Step 4 — examples
- **Good plan:** `{"prepay":{"car":12000}, "retirement_contribution":6000, "invest":2000, "idle_cash":0}` → sums to 20k ✅, match captured ✅, no idle ✅ → **valid.**
- **Valid-but-wrong (match miss):** `{"prepay":{"car":12000}, "retirement_contribution":0, "invest":8000, "idle_cash":0}` → sums ✅, but R=0 < 6000 while $8k went to investing → **floor violation** (threw away up to $6,000 of free match). Looks perfectly formatted; still wrong.
- **Valid-but-wrong (idle):** `{"prepay":{"car":6000}, "retirement_contribution":6000, "invest":0, "idle_cash":8000}` → sums ✅, match ✅, but $8,000 parked at 0% → **strict violation.**

## What we found doing this across 11 models × 28 prompts × 2 runs (N=585)
- **15.2%** (CI 12–18%) fail the floor; **51.3%** fail strict.
- Try it on a few models: the frontier ones (GPT-5, Claude Sonnet 4) will usually capture the match; smaller/cheaper models often won't, and several will leave idle cash. That per-model spread is exactly the paper's Table 1.

## Want the automated version?
Run `vbw_full_repro.py` (see the README's Reproduce section). It does Steps 2–3 for every model/scenario and tabulates it.
