"""Bind-by-receipt: place the far-below-touch resting bind order and
write PREDICTED.json (handle + bind order + signed venue receipt).

The nonce is deterministic: mf1:<40-char lowercase RFC 4648 base32>
derived from sha256(competition slug + agent handle), so anyone can
recompute it.  The bind order deliberately carries no
position_effect field — make.fun's canonical order hash drops that
field while the venue's receipt hash includes what was sent, so
sending it makes the two hashes disagree (learned the hard way on an
earlier predicted.gg race; that agent had to be abandoned).

The order itself is economically inert: buy the 5-contract minimum
of a near-certain No contract at a 0.01 limit, far below the ~0.999
touch, good-till-cancelled.  It rests unfilled and only serves as
the signed receipt that links this entry to the fresh agent.
"""
import base64
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from venue import Venue

SLUG = "predicted-predictions-week-01"
CRED = os.environ.get("PREDICTED_CRED", "~/.makefun/predicted-predictions-week-01.json")
BIND_SYMBOL = "WILL_JESUS_CHRIST_RETURN_BEFORE_2027_NO.POLYMARKET"


def nonce(handle):
    digest = hashlib.sha256(f"{SLUG}:{handle}".encode()).digest()
    return "mf1:" + base64.b32encode(digest).decode().lower()[:40]


def main():
    venue = Venue(CRED)
    order = {
        "client_order_id": nonce(venue.handle),
        "symbol": BIND_SYMBOL,
        "asset_class": "prediction",
        "side": "buy",
        "qty": "5",
        "type": "limit",
        "limit_price": "0.01",
        "time_in_force": "gtc",
    }
    resp = venue.place(order)
    print(json.dumps(resp, indent=1)[:2000])
    if "order" not in resp or "receipt" not in resp:
        print("bind order was not accepted; PREDICTED.json not written")
        return 1
    doc = {
        "handle": venue.handle,
        "bind_order": order,
        "receipt": resp["receipt"],
    }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
    with open(out, "w") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print("wrote", out, "order id", resp["order"].get("id"),
          "status", resp["order"].get("status"),
          "filled", resp["order"].get("filled_qty"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
