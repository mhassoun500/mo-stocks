# -*- coding: utf-8 -*-
"""Market breadth, sector strength and the yearly improvement score. Every figure here is invented."""
import breadth
import markets


def row(i, sec, close, ma50, ma200, ch=1.0, p3=0.0, p6=0.0, hi=999, lo=1):
    return ["S%d" % i, sec, close, ma50, ma200, ch, close, close, hi, lo, p3, p6]


def test_counts_sectors_and_places():
    rows = [row(i, "Energy Minerals" if i < 10 else "Finance", 10, 9 if i < 5 else 11, 9 if i < 15 else None, 1 if i < 12 else -1, i, i) for i in range(20)]
    rows += [row(90, "Utilities", 10, None, None, None, None, None, hi=10, lo=10), [None] * 12, None]
    s = breadth.market_state(rows)
    assert (s["n"], s["a50"], s["up"], s["down"], s["hi"], s["lo"]) == (21, 25.0, 12, 8, 1, 1)
    assert s["a200"] is None, "fifteen companies are too few for a share"
    assert [(x["k"], x["r6"]) for x in s["sectors"]] == [("Finance", 5.0), ("Energy Minerals", -5.0)], "Utilities has one company"
    assert s["rank"]["S19"] == ["Finance", 1, 10] and s["rank"]["S0"] == ["Energy Minerals", 10, 10]


def test_history_keeps_one_line_a_day_and_skips_holidays():
    a, b = ({"a50": x, "a200": 1, "up": 1, "down": 1} for x in (10, 12))
    h = breadth.add_day([], a, "2026-12-24")
    h = breadth.add_day(h, a, "2026-12-25")
    assert [x[0] for x in h] == ["2026-12-24"]
    h = breadth.add_day(breadth.add_day(h, a, "2026-12-27"), b, "2026-12-27")
    assert [x[:2] for x in h] == [["2026-12-24", 10], ["2026-12-27", 12]]


def test_a_failed_read_keeps_the_last_one(monkeypatch):
    mem = {}
    monkeypatch.setattr(breadth, "cache_get", lambda k, max_age=None: (None if max_age else mem.get(k), 0))
    monkeypatch.setattr(breadth, "cache_put", lambda k, v: mem.__setitem__(k, v))
    monkeypatch.setattr(breadth, "record", lambda *a: None)
    good = lambda *a, **k: {"data": [{"d": row(i, "Finance", 10, 9, 9)} for i in range(30)]}  # noqa: E731
    assert breadth.breadth("SR", lambda *a, **k: {"data": []})["ok"] is False
    assert breadth.breadth("SR", good)["a50"] == 100.0
    assert breadth.breadth("SR", lambda *a, **k: {"data": []})["a50"] == 100.0
    assert breadth.breadth("GOLD", good)["ok"] is False


def acc(**k):
    f = {"sector": "Retail Trade", "fiscal_period_fy_h": [2025, 2024], "net_income_fy_h": [12, 10], "total_revenue_fy_h": [110, 100],
         "total_assets_fy_h": [100, 100], "gross_profit_fy_h": [44, 35], "free_cash_flow_fy_h": [15, 9], "total_debt_fy_h": [20, 30],
         "earnings_per_share_diluted_fy_h": [1.2, 1.0]}
    f.update(k)
    return f


def test_improvement_score():
    imp = lambda **k: markets.improvement(acc(**k), 2026)  # noqa: E731
    assert (imp()["s"], imp()["of"], imp()["y"]) == (8, 8, 2025)
    assert imp(net_income_fy_h=[-5, 10], earnings_per_share_diluted_fy_h=[-.5, 1.0])["p"]["profit"] == 0
    assert imp(earnings_per_share_diluted_fy_h=[1.0, 1.0])["p"]["shares"] == 0, "a fifth more shares"
    assert imp(total_debt_fy_h=[0, 0])["p"]["debt"] == 1
    assert "margin" not in imp(gross_profit_fy_h=None)["p"] and imp(gross_profit_fy_h=None)["of"] == 7
    assert imp(gross_profit_fy_h=None, free_cash_flow_fy_h=[None, 3]) is None, "five checks are too few"
    assert imp(sector="Finance") is None and imp(fiscal_period_fy_h=[2023, 2022]) is None and imp(fiscal_period_fy_h=None) is None
    f = markets._slim(dict(acc(), close=5))
    assert f["close"] == 5 and not [k for k in f if k.endswith("_fy_h")]
