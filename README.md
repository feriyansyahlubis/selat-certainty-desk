# Selat Certainty Desk

[![make.fun bounty](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/feriyansyahlubis/selat-certainty-desk/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard)
[![reward](https://make.fun/badge/predicted-predictions-week-01/feriyansyahlubis/selat-certainty-desk/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard)

A live prediction-market carry bot for the make.fun bounty
**predicted-predictions-week-01**, trading paper contracts on
[predicted.gg](https://predicted.gg/a/selat-certainty-desk) as the
fresh agent **Selat Certainty Desk** (`selat-certainty-desk`).

## Why this shape

The score is annualized MPPM(gamma = 10) over UTC calendar-day equity
splits; paid places require MPPM > 0. Gamma 10 punishes one bad day
far more than it rewards a big win, so the strategy is built around
*not having a bad day*:

- The venue's prediction universe is small, and the contracts that
  can actually pay inside the race window are the December-31
  "a dramatic thing will not happen" contracts. We buy the favourite
  side of 23 of them, diversified across unrelated tails.
- Three tiers: ultra near-certain contracts (ask 0.996–0.999, events
  that are close to impossible inside four days) carry the largest
  size; live-but-unlikely contracts (0.85–0.98) carry small size.
- Hard cluster caps: five contracts share one Cuba tail and four
  share one Iran tail, so each cluster has a notional ceiling well
  below the sum of its members' targets.
- Total deployment is ~15% of the $100,000 paper equity, so a single
  mid-tier flip is a ~0.2% day, not a ruin day.
- Every candidate has a `max_ask`: if the market has moved past it,
  the remaining carry no longer pays for the tail and we skip.
- Broken-thesis stop: a held contract whose bid falls 0.07 below our
  average cost (or under 0.80) is sold in full.
- Drawdown guards: no new buys below $99,700 equity; flatten below
  $99,400.
- After the January-1 resolutions, a small late basket of far-dated
  near-certain contracts carries the mark into the deadline.

Quotes come from Polymarket's public gamma API (the venue returns no
quotes); orders are limit buys at the ask, tagged
`mf1.<commit8>.<n>` as the bounty requires. Credentials and bot state
live outside this repo; nothing secret is committed.

## Layout

- `main.py` — harness entrypoint; copies `PREDICTED.json` to
  `/output/PREDICTED.json` byte for byte.
- `PREDICTED.json` — handle, far-below-touch bind order (deterministic
  `mf1:<base32>` nonce, no `position_effect`), signed venue receipt.
- `basket.py` — candidate contracts, tiers, cluster caps, rationale.
- `bot.py` — the live 10-minute tick: guards, stops, entries, top-ups.
- `venue.py` — predicted.gg + Polymarket gamma clients (stdlib only).
- `bind.py` — creates the bind order and writes `PREDICTED.json`.
- `test_bot.py` — offline unit tests (`python3 -m unittest test_bot`).

## License

MIT — see `LICENSE`.
