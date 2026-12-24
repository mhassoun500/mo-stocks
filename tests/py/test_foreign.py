# -*- coding: utf-8 -*-
"""Foreign ownership and the extra figures. Every name and number here is invented."""
import foreign
import markets

TITLE = foreign.TITLE + " يوم الأحد %s.. ارتفاع الملكية في 3 شركات"


def xml(*items):
    return "".join('<url><loc>https://www.argaam.com/ar/article/articledetail/id/%d</loc><news:news><news:publication_date>%s</news:publication_date>'
                   '<news:title>%s</news:title></news:news></url>' % i for i in items)


def page(rows):
    lst = "".join('<span id="%d_companylist" relf-Stocksymbol="%d">' % (i, 1000 + i) for i in range(1, 60))
    return lst + "".join('<tr><td> <a href="/ar/company/companyoverview/marketid/3/companyid/%d" target="_blank">شركة %d &nbsp;</a> </td>\n<td> %.2f %% </td><td> %.2f %% </td></tr>'
                         % (i, i, a, b) for i, a, b in rows)


def test_items_dates_and_year_end():
    got = foreign.find_items(xml((1, "2026-12-22T17:14:00", TITLE % "20 ديسمبر"), (2, "2027-01-03T17:00:00", TITLE % "31 ديسمبر"), (3, "2026-12-22T10:00:00", "خبر آخر")))
    assert [x[2] for x in got] == ["2026-12-31", "2026-12-20"]


def test_table_history_and_changes(monkeypatch):
    mem = {}
    monkeypatch.setattr(foreign, "cache_get", lambda k, max_age=None: (mem.get(k), 0))
    monkeypatch.setattr(foreign, "cache_put", lambda k, v: mem.__setitem__(k, v))
    many = [(i, 5.0, 5.1) for i in range(3, 50)]
    pages = {"1": page([(1, 4.0, 5.0), (2, 9.0, 8.5)] + many), "2": page([(1, 5.0, 5.25)] + many)}
    x = xml((1, "2026-12-21T17:00:00", TITLE % "20 ديسمبر"), (2, "2026-12-22T17:00:00", TITLE % "21 ديسمبر"))
    asked = []

    def get(u):
        asked.append(u)
        return x if "sitemap" in u else pages[u[-1]]
    s = foreign.summary(foreign.refresh(get))
    assert s["date"] == "2026-12-21" and s["rows"]["1001"] == {"n": "شركة 1", "own": 5.25, "day": 0.25, "week": 1.25}
    assert s["rows"]["1002"]["day"] == 0 and s["rows"]["1002"]["week"] == -0.5
    foreign.refresh(get)
    assert len(asked) == 4, "a day that was read is not read again"
    assert foreign.summary({})["ok"] is False


def test_extra_figures_are_kept_and_asked_once(monkeypatch):
    mem, asked = {}, []
    monkeypatch.setattr(markets, "cache_get", lambda k, max_age=None: (mem.get(k), 0))
    monkeypatch.setattr(markets, "cache_put", lambda k, v: mem.__setitem__(k, v))

    def scan(market, body, timeout=0):
        asked.append(body["filter"][-1]["right"])
        return {"data": [{"d": ["1120", "Finance", 5] + [None] * 30}]}
    assert markets.company_extra("SR", ["1120.SR", "9999", "bad code!"], scan)["f"] == {"1120": {"sector": "Finance", "market_cap_basic": 5}}
    assert markets.company_extra("SR", ["1120", "9999"], scan)["ok"] and asked == [["1120", "9999"]], "an unknown code is not asked again"
    assert markets.company_extra("XX", ["1"], scan)["ok"] is False
