# -*- coding: utf-8 -*-
"""The state of a market in one read (2.27): how many companies are above their 50- and 200-day averages, how many rose or
fell in the last session, new yearly highs and lows, and the strength of each sector.

Tested on 26 December 2026 (tools/verdict/5_breadth.py, 7_sectors.py): the share of companies above their averages did not
tell the direction of the next weeks in the three markets (in the US a weak market was followed by better returns), but
fewer than 30% above the 50-day average went with wider daily swings. So it is information, not a reason to buy or sell."""
import time

from core import cache_get, cache_put, record
from markets import TV_MARKET_OF, TV_SECTOR_AR, _median, _scan_filters, tv_scan

COLS = ["name", "sector", "close", "SMA50", "SMA200", "change", "high", "low", "price_52_week_high", "price_52_week_low",
        "Perf.3M", "Perf.6M"]
EVERY = 20 * 60
MIN_SECTOR = 4      # a sector of fewer companies says more about one company than about a sector


def market_state(rows):
    """rows: lists in the order of COLS -> the counts, the sectors (strongest first) and each company's place in its own."""
    rows = [dict(zip(COLS, r)) for r in rows if r and r[0]]
    share = lambda k: (lambda l: round(100.0 * sum(r["close"] > r[k] for r in l) / len(l), 1) if len(l) >= 20 else None)(  # noqa: E731
        [r for r in rows if r["close"] and r[k]])
    ch = [r["change"] for r in rows if r["change"] is not None]
    out = {"n": len(rows), "a50": share("SMA50"), "a200": share("SMA200"), "up": sum(c > 0 for c in ch), "down": sum(c < 0 for c in ch),
           "hi": sum(bool(r["high"] and r["price_52_week_high"] and r["high"] >= r["price_52_week_high"]) for r in rows),
           "lo": sum(bool(r["low"] and r["price_52_week_low"] and r["low"] <= r["price_52_week_low"]) for r in rows),
           "sectors": [], "rank": {}}
    m3, m6 = (_median([r[k] for r in rows]) for k in ("Perf.3M", "Perf.6M"))
    groups = {}
    for r in rows:
        if r["sector"] and r["Perf.6M"] is not None:
            groups.setdefault(r["sector"], []).append(r)
    for k, g in groups.items():
        if len(g) < MIN_SECTOR:
            continue
        g.sort(key=lambda r: -r["Perf.6M"])
        a, b = _median([r["Perf.3M"] for r in g]), _median([r["Perf.6M"] for r in g])
        out["sectors"].append({"k": k, "ar": TV_SECTOR_AR.get(k, k), "n": len(g), "r3": None if a is None or m3 is None else round(a - m3, 1),
                               "r6": round(b - m6, 1)})
        for i, r in enumerate(g):
            out["rank"][str(r["name"])] = [k, i + 1, len(g)]
    out["sectors"].sort(key=lambda s: -s["r6"])
    return out


def add_day(hist, st, day):
    """One line a day, the last one of the day; a day on which nothing changed (weekend, holiday) is not added."""
    line = [day, st["a50"], st["a200"], st["up"], st["down"]]
    hist = [h for h in hist if h[0] != day]
    if hist and hist[-1][1:] == line[1:]:
        return hist
    return (hist + [line])[-260:]


def breadth(ex, scan=None, now=None):
    market = TV_MARKET_OF.get(ex)
    if ex not in ("SR", "CA", "US") or not market:
        return {"ok": False, "error": "unsupported"}
    key = "breadth|" + ex
    hit, _ = cache_get(key, max_age=EVERY)
    if hit:
        return hit
    try:
        d = (scan or tv_scan)(market, {"filter": _scan_filters(ex, None), "columns": COLS, "range": [0, 500 if ex == "US" else 1000],
                                       "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}}, timeout=40)
        st = market_state([r.get("d") for r in d.get("data") or []])
        if st["a50"] is None:
            raise ValueError("too few companies (%d)" % st["n"])
    except Exception as e:
        record("WARN", "breadth %s" % ex, e)
        old, _ = cache_get(key)
        return old or {"ok": False, "error": "تعذّر جلب حالة السوق الآن."}
    now = now or time.time()
    hist, _ = cache_get("breadthh|" + ex)
    hist = add_day(hist or [], st, time.strftime("%Y-%m-%d", time.gmtime(now)))
    cache_put("breadthh|" + ex, hist)
    out = dict(st, ok=True, ex=ex, at=now, hist=hist[-30:], source="TradingView")
    cache_put(key, out)
    return out
