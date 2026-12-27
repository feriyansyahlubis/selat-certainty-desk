"""Selat Certainty Desk — live tick for predicted.gg.

Run every 10 minutes by cron.  Each tick:
  1. reads account + positions from the venue;
  2. drawdown guard: below $99,700 equity no new buys; below $99,400
     sell every basket position at the bid (protect the MPPM day);
  3. stop rule: a held contract whose bid has fallen 0.07 below our
     average cost, or under 0.80, is sold in full — the thesis
     ("near-certain") is broken and gamma=10 hates the tail;
  4. entries/top-ups: for each basket candidate not yet at target,
     fetch the Polymarket quote and place a limit buy at the ask when
     ask <= max_ask, spread is sane, the market is still open and
     ends inside the race window (late basket after 2027-01-01);
  5. cluster caps and a total deployment ceiling are enforced on
     notional (held + ordered this tick).

Orders are tagged mf1.<commit8>.<n> with a persisted counter, as the
bounty requires >= 80% tagged accepted orders.  State (counter,
entries, tick log) lives outside the repo; credentials too.
"""
import json
import math
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from basket import CANDIDATES, CLUSTER_CAPS, LATE_CANDIDATES, MAX_DEPLOYED, MAX_SPREAD, MIN_ASK
from venue import Venue, gamma_quote

CRED = os.environ.get("PREDICTED_CRED", "~/.makefun/predicted-predictions-week-01.json")
STATE = os.environ.get("BOT_STATE", "~/.makefun/predicted-predictions-week-01-state.json")
COMMIT8 = os.environ.get("MF_COMMIT8", "")
DEADLINE = "2027-01-02T23:47:00Z"
LATE_FROM = "2027-01-01T12:00:00Z"
EQUITY_NO_BUY = 99700.0
EQUITY_FLATTEN = 99400.0
STOP_DROP = 0.07
STOP_FLOOR = 0.80
MAX_ORDERS_PER_TICK = 10
TOPUP_FRACTION = 0.70     # only top up when below 70% of target


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_state():
    try:
        with open(os.path.expanduser(STATE)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"counter": 0, "ticks": 0}


def save_state(state):
    path = os.path.expanduser(STATE)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, path)


def round_tick(price, tick, direction):
    units = price / tick
    units = math.ceil(units - 1e-9) if direction == "up" else math.floor(units + 1e-9)
    return round(units * tick, 6)


def fmt(x):
    return f"{x:.6f}".rstrip("0").rstrip(".") or "0"


def main():
    if len(COMMIT8) != 8:
        print("MF_COMMIT8 not set to the submitted commit8; refusing to trade untagged")
        return 2
    state = load_state()
    state["ticks"] = state.get("ticks", 0) + 1
    venue = Venue(CRED)
    acct = venue.account()
    if "equity" not in acct:
        print(now_iso(), "account unreadable:", acct)
        save_state(state)
        return 1
    equity = float(acct["equity"])
    pos_rows = venue.positions()
    positions = {}
    if isinstance(pos_rows, dict):
        for p in pos_rows.get("items", pos_rows.get("positions", [])):
            if float(p.get("qty", 0)) > 0:
                positions[p["symbol"]] = p
    print(f"{now_iso()} tick={state['ticks']} equity={equity:.2f} "
          f"cash={acct.get('cash')} positions={len(positions)}")

    def next_id():
        state["counter"] = state.get("counter", 0) + 1
        return f"mf1.{COMMIT8}.{state['counter']}"

    placed = 0
    candidates = list(CANDIDATES)
    if now_iso() >= LATE_FROM:
        candidates += LATE_CANDIDATES
    by_symbol = {c[0]: c for c in candidates}

    # --- exits: flatten guard + broken-thesis stop ---
    for symbol, p in list(positions.items()):
        cand = by_symbol.get(symbol)
        if cand is None:
            continue
        quote = gamma_quote(cand[1], cand[2])
        if quote is None:
            continue
        bid = quote[0]
        avg = float(p.get("avg_cost", 0))
        reason = None
        if equity < EQUITY_FLATTEN:
            reason = "flatten-guard"
        elif bid < STOP_FLOOR or (avg and bid <= avg - STOP_DROP):
            reason = "stop"
        if reason and placed < MAX_ORDERS_PER_TICK:
            limit = round_tick(max(bid, cand[6]), cand[6], "down")
            order = {
                "client_order_id": next_id(),
                "symbol": symbol,
                "asset_class": "prediction",
                "side": "sell",
                "qty": fmt(float(p["qty"])),
                "type": "limit",
                "limit_price": fmt(limit),
                "time_in_force": "gtc",
            }
            resp = venue.place(order)
            placed += 1
            print(" SELL", reason, symbol, order["qty"], "@", limit,
                  "->", json.dumps(resp)[:300])
            positions.pop(symbol, None)
            if reason == "stop":
                # Never re-enter a broken thesis: without this the
                # entry loop would buy the same contract back next
                # tick while it still screens as "near-certain".
                stopped = state.setdefault("stopped", [])
                if symbol not in stopped:
                    stopped.append(symbol)

    # --- entries / top-ups ---
    if equity < EQUITY_NO_BUY:
        print(" drawdown guard: no new buys")
        save_state(state)
        return 0
    held_notional = {}
    cluster_notional = {}
    for symbol, p in positions.items():
        cand = by_symbol.get(symbol)
        value = float(p["qty"]) * float(p.get("avg_cost", 0))
        held_notional[symbol] = value
        if cand:
            cluster_notional[cand[3]] = cluster_notional.get(cand[3], 0) + value
    deployed = sum(held_notional.values())

    # Resting buy orders from earlier ticks already claim their target;
    # stacking another order on top would overshoot the basket sizing
    # (and burn tagged-order budget) when both eventually fill.
    resting = set()
    orders_resp = venue.orders(limit=100)
    if isinstance(orders_resp, dict):
        for o in orders_resp.get("items", orders_resp.get("orders", [])):
            if o.get("side") == "buy" and o.get("status") in (
                    "accepted", "open", "partially_filled") and not str(
                    o.get("client_order_id", "")).startswith("mf1:"):
                # (the mf1:<nonce> bind order rests forever by design
                # and must not block its own symbol's basket entry)
                if float(o.get("filled_qty", 0)) < float(o.get("qty", 0)):
                    resting.add(o.get("symbol"))
    stopped = set(state.get("stopped", []))

    for symbol, slug, outcome, cluster, target, max_ask, tick in candidates:
        if placed >= MAX_ORDERS_PER_TICK:
            break
        if symbol in stopped or symbol in resting:
            continue
        held = held_notional.get(symbol, 0.0)
        if held >= TOPUP_FRACTION * target:
            continue
        quote = gamma_quote(slug, outcome)
        if quote is None:
            print(" no quote", slug)
            continue
        bid, ask, end_iso, closed = quote
        if closed or (end_iso and end_iso > DEADLINE and now_iso() < LATE_FROM):
            continue
        if ask < MIN_ASK or ask > max_ask or (ask - bid) > MAX_SPREAD:
            print(f" skip {symbol[:40]} ask={ask:.3f} bid={bid:.3f} max_ask={max_ask}")
            continue
        want = target - held
        cap = CLUSTER_CAPS.get(cluster)
        if cap is not None:
            want = min(want, cap - cluster_notional.get(cluster, 0.0))
        want = min(want, MAX_DEPLOYED - deployed)
        if want < 25:
            continue
        qty = math.floor(want / ask)
        if qty < 5:
            continue
        limit = round_tick(ask, tick, "up")
        if limit > max_ask + tick:
            continue
        order = {
            "client_order_id": next_id(),
            "symbol": symbol,
            "asset_class": "prediction",
            "side": "buy",
            "qty": str(qty),
            "type": "limit",
            "limit_price": fmt(limit),
            "time_in_force": "gtc",
        }
        resp = venue.place(order)
        placed += 1
        notional = qty * limit
        deployed += notional
        cluster_notional[cluster] = cluster_notional.get(cluster, 0.0) + notional
        print(f" BUY {symbol[:48]} qty={qty} @ {limit} (${notional:.0f}) ->",
              json.dumps(resp)[:300])

    print(f" placed={placed} deployed~${deployed:.0f} counter={state['counter']}")
    save_state(state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
