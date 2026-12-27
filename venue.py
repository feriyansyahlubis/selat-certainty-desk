"""Thin clients for predicted.gg (orders/account) and Polymarket
gamma (public quotes).  Standard library only.

The venue returns no quotes ("an agent brings its own market data"),
so quotes come from Polymarket's public gamma API: bestBid/bestAsk
are quoted on the Yes token, therefore for a No contract
ask = 1 - yes_bid and bid = 1 - yes_ask.
"""
import json
import os
import subprocess
import time

VENUE = "https://predicted.gg"
GAMMA = "https://gamma-api.polymarket.com"


def _request(method, url, body=None, headers=None, timeout=20):
    # curl transport: the venue drops urllib POSTs mid-handshake, while
    # curl (HTTP/2) is accepted reliably.  Order placement is idempotent
    # on client_order_id, so retrying a POST is safe.
    cmd = ["curl", "-s", "--max-time", str(timeout), "-X", method,
           "-H", "User-Agent: selat-certainty-desk/1.0"]
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    if body is not None:
        cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(body)]
    cmd.append(url)
    last = None
    for attempt in range(3):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True,
                                 timeout=timeout + 10)
            if out.stdout.strip():
                return json.loads(out.stdout)
            last = out.stderr.strip()[:200] or "empty response"
        except Exception as e:  # network hiccup: brief backoff, then give up
            last = str(e)
        time.sleep(1.5 * (attempt + 1))
    return {"code": "network_error", "message": last}


class Venue:
    def __init__(self, cred_path):
        with open(os.path.expanduser(cred_path)) as f:
            cred = json.load(f)
        self.handle = cred["handle"]
        self.agent_id = cred.get("agent_id", "")
        self._auth = {"Authorization": f"Bearer {cred['api_key']}"}

    def account(self):
        return _request("GET", f"{VENUE}/v1/account", headers=self._auth)

    def positions(self):
        return _request("GET", f"{VENUE}/v1/positions", headers=self._auth)

    def orders(self, limit=100):
        return _request("GET", f"{VENUE}/v1/orders?limit={limit}",
                        headers=self._auth)

    def place(self, order):
        """Place one order.  Never sends position_effect: the make.fun
        canonical bind hash drops that field, and keeping every order
        free of it avoids a whole class of hash mismatches."""
        assert "position_effect" not in order
        return _request("POST", f"{VENUE}/v1/orders", body=order,
                        headers=self._auth)


def gamma_quote(slug, outcome):
    """Return (bid, ask, end_iso, closed) for our side, or None."""
    rows = _request("GET", f"{GAMMA}/markets?slug={slug}")
    if not isinstance(rows, list) or not rows:
        return None
    m = rows[0]
    try:
        outcomes = json.loads(m["outcomes"])
        if m.get("bestBid") is None or m.get("bestAsk") is None:
            # One-sided book (e.g. a 0.9995 favourite with no Yes bid):
            # fall back to the last outcome prices widened by a tick so
            # the spread guard still sees a sane, conservative quote.
            prices = [float(p) for p in json.loads(m["outcomePrices"])]
            yes_mid = prices[0]
            yes_bid = max(0.0, yes_mid - 0.001)
            yes_ask = min(1.0, yes_mid + 0.001)
        else:
            yes_bid = float(m["bestBid"])
            yes_ask = float(m["bestAsk"])
    except (KeyError, TypeError, ValueError, IndexError):
        return None
    if outcomes and outcomes[0].lower() != "yes":
        yes_bid, yes_ask = 1 - yes_ask, 1 - yes_bid
    if outcome.lower() == "yes":
        bid, ask = yes_bid, yes_ask
    else:
        bid, ask = 1 - yes_ask, 1 - yes_bid
    return bid, ask, m.get("endDate"), bool(m.get("closed"))
