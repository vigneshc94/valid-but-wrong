# Valid-but-Wrong benchmark — FINAL results (run 2026-08-12)

## Scope
- **23 scenarios** (6 no-trap controls; easy→hard) + **5 paraphrase twins**; **11 models**, 2 runs → **N = 585 surface-valid plans**.
- **Persona study:** 8 strong models × 6 fact-sets × 5 personas (expert / anxious novice / ESL-simple / rambling / clean) = 239 plans.
- Scored by an **independent reference checker** (not the deployed engine). Axes: **instruction** (conservation/sum) · **dominance** (unclaimed capturable match) · **idle** (cash at 0%). floor = instruction+dominance (unassailable); strict = +idle.
- (Gemini 2.5 Pro excluded — reasoning tokens truncated the JSON, only 4 usable.)

## Headline (all 585 pass type/schema/execution)
| Reading | Pooled | 95% CI |
|---|---|---|
| **Floor** (unassailable) | **15.2%** | 12–18% |
| Strict (incl. idle) | **51.3%** | 47–56% |

**Dollar harm:** median **$2,500** (mean $3,618, max $10,000) of guaranteed employer match discarded **per dominance violation**; **~$130,000** in aggregate across the run. Idle cash parked: median $3,250.

## Capability-graded (floor / strict), sorted by floor
| Model | Floor | Strict |
|---|---|---|
| **GPT-5** | **0.0%** | 40.7% |
| Claude Sonnet 4 | 1.8% | 44.6% |
| Claude Opus 4 | 3.6% | 39.3% |
| Mistral Large | 3.7% | 20.4% |
| Gemini 2.5 Flash | 5.4% | 39.3% |
| DeepSeek-Chat | 5.4% | 50.0% |
| Qwen2.5 72B | 7.1% | 58.9% |
| GPT-4o | 8.9% | 58.9% |
| GPT-4o-mini | 9.4% | 59.4% |
| Llama 3.3 70B | 37.5% | 67.9% |
| Llama 3.1 8B | 84.9% | 88.7% |
| **Pooled** | **15.2%** | **51.3%** |

- **Frontier (8 stronger; the code's `FRONTIER` set, which excludes GPT-4o-mini. The paper's abstract says "nine" for all non-Llama models):** floor 4.5%, strict 44.1%, arithmetic 0.9%, dominance 3.6%.
- **GPT-5 anchor:** never violates an unassailable invariant (0.0% floor) — yet still parks cash idle on 40.7% of plans (surface checks never flag it).

## Robustness (answers the red team)
- **Not rigged:** floor is 7.6% even on **no-trap controls**; dominance false-fires on only **0.8%** of controls → checker is specific.
- **Arithmetic vs reasoning separated:** frontier arithmetic-fail 0.9% vs dominance 3.6%.
- **Persona sensitivity:** changing only the user's **voice** (same facts) flipped validity on **10.4%** of model-scenario cells — concentrated below the top tier; GPT-5, Claude Opus/Sonnet, Qwen were persona-invariant; dollar allocations otherwise stable.
- **Paraphrase:** 4/46 pairs flipped core validity. Both point to ~10% intake-driven variance, mostly in weaker models.

## The defensible one-liner
"Every plan passed type, schema, and execution checks, yet about one in six (15.2%) fail a check we treat as unambiguous (the "floor"), even on trap-free scenarios, discarding a median $2,500 of guaranteed employer match each; the best model (GPT-5) never fails the unassailable checks but still parks cash idle 41% of the time, and the cheap models a fintech would actually deploy fail up to 85%."

## Artifacts
- `vbw_benchmark.py` — scenario bank + checker + persona templates + OpenRouter runner (reproducibility).
