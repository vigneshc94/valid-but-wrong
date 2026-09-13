# Valid but Wrong — a benchmark for surface-valid, financially impossible LLM plans

Reproduction code and results for the paper **"Valid but Wrong"** (FinNLP 2026, co-located with EMNLP).

> **arXiv:** _pending_ · **ACL Anthology:** _pending_
> Author: Vignesh Coumarane (Founder, InvestEd)

## What this is

Eleven LLMs are asked to produce household-finance allocation plans. Every plan is then scored by an
**independent reference checker** (not the system that produced it) on three axes:

- **instruction** — conservation / sums add up
- **dominance** — no guaranteed, capturable employer match left unclaimed
- **idle** — no cash parked at 0%

**Headline:** across **N = 585** surface-valid plans (all pass type / schema / execution), **15.2%**
(95% CI 12–18%) violate an *unassailable* invariant — the "valid but wrong" floor. Even the strongest
model never fails the floor yet still parks cash idle on ~41% of plans, and the cheap models a fintech
would actually deploy fail up to **85%**. Median **$2,500** of guaranteed employer match is discarded per
dominance violation.

| Reading | Pooled (N=585) | 95% CI |
|---|---|---|
| **Floor** (unassailable invariant) | **15.2%** | 12–18% |
| Strict (incl. idle cash) | 51.3% | 47–56% |

- **Frontier (8 stronger models):** floor 4.5%, dominance 3.6% · **GPT-5:** 0.0% floor, yet parks cash idle on 40.7% of plans · **small deployable model:** up to **85%** floor-invalid.
- **Dollar harm:** median **$2,500** of guaranteed employer match discarded per dominance violation.

Full per-model breakdown and robustness checks are in [`vbw_results.md`](vbw_results.md).

## Reproduce

```bash
export OPENROUTER_API_KEY=sk-or-...      # your own key; nothing is bundled
python3 vbw_full_repro.py                # full run: scenarios + persona study + scoring
# or, minimal reference implementation:
python3 vbw_benchmark.py
```

- `vbw_benchmark.py` — scenario bank + independent checker + persona templates + OpenRouter runner (the anonymized reference implementation).
- `vbw_full_repro.py` — full reproduction driver.
- `MANUAL_WALKTHROUGH.md` — run **one** scenario by hand in 10 minutes to sanity-check the scoring.
- `vbw_results.md` — the frozen results this code produces.

Models are called through [OpenRouter](https://openrouter.ai). Set `OPENROUTER_API_KEY`; no keys, tokens,
or private data are included in this repository.

## Citation

```bibtex
@inproceedings{coumarane2026validbutwrong,
  title     = {Valid but Wrong},
  author    = {Coumarane, Vignesh},
  booktitle = {Proceedings of FinNLP 2026 (co-located with EMNLP)},
  year      = {2026}
}
```
_(Update with the final Anthology / arXiv identifiers once assigned.)_

## License

Code released under the MIT License (see [`LICENSE`](LICENSE)).

## Scope note

This repository contains **only** the "Valid but Wrong" benchmark. Related but separate work (the judge /
evaluator-audit study and the input-contingency study) is **not** included here.
