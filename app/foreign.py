# -*- coding: utf-8 -*-
"""Foreign ownership of Saudi companies (2.25).

Argaam publishes, as a free daily news item, the table of the companies whose foreign ownership changed that day. The app
reads that one item (found through the site's public news sitemap), at most a few times a day, and names the source with a
link. Argaam's own foreign-ownership tool is for its subscribers and is not touched. Its terms allow individuals personal,
non-commercial use with the source named, so the figures stay on this computer and are never part of the program's files."""
import html
import re
import threading
import time

from core import UA, cache_get, cache_put, record  # noqa: F401
import urllib.request

SITEMAP = "https://www.argaam.com/sitemapnews-ar.xml"
TITLE = "تغيرات ملكية المستثمرين الأجانب بالسوق السعودي"
MONTHS = {m: i + 1 for i, m in enumerate("يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split())}
EVERY = 4 * 3600
KEEP_DAYS = 60
BUSY = threading.Lock()


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xml,*/*"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", errors="replace")


def find_items(xml):
    """[(url, title, session day 'YYYY-MM-DD')] of the daily items, newest first."""
    out = []
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        t = re.search(r"<news:title>(.*?)</news:title>", block, re.S)
        u = re.search(r"<loc>\s*(https://www\.argaam\.com/[^<\s]+)\s*</loc>", block)
        p = re.search(r"<news:publication_date>\s*(\d{4})-(\d\d)", block)
        title = html.unescape(t.group(1)).strip() if t else ""
        if not (u and p and title.startswith(TITLE)):
            continue
        d = re.search(r"(\d{1,2})\s+(%s)" % "|".join(MONTHS), title)
        if not d:
            continue
        month, year = MONTHS[d.group(2)], int(p.group(1))
        if month == 12 and int(p.group(2)) == 1:      # the item of the last session of December, published in January
            year -= 1
        out.append((html.unescape(u.group(1)), title, "%04d-%02d-%02d" % (year, month, int(d.group(1)))))
    return sorted(out, key=lambda x: x[2], reverse=True)


def parse_table(page):
    """{code: [name, before %, now %]}. The table links companies by the site's own number; the page's company list
    gives the trading code of each number."""
    codes = dict(re.findall(r'id="(\d+)_companylist"\s+relf-Stocksymbol="(\w+)"', page))
    rows = {}
    for cid, name, a, b in re.findall(r'companyid/(\d+)"[^>]*>\s*([^<]*?)\s*</a>\s*</td>\s*<td[^>]*>\s*([\d.]+)\s*%\s*</td>'
                                      r'\s*<td[^>]*>\s*([\d.]+)\s*%', page):
        if cid in codes and float(a) <= 100 and float(b) <= 100:
            rows[codes[cid]] = [html.unescape(name).replace("\xa0", " ").strip(), float(a), float(b)]
    return rows


def refresh(get=None):
    get = get or _get
    items = find_items(get(SITEMAP))
    hist = cache_get("fown|hist")[0] or {}
    if not items and not hist:
        raise ValueError("no foreign-ownership item in the news sitemap")
    for url, title, day in reversed(items[:3]):
        if day in hist:
            continue
        rows = parse_table(get(url))
        if len(rows) < 30:
            raise ValueError("the foreign-ownership table looks incomplete (%d rows)" % len(rows))
        hist[day] = {"url": url, "rows": rows}
    hist = {d: hist[d] for d in sorted(hist)[-KEEP_DAYS:]}
    cache_put("fown|hist", hist)
    return hist


def summary(hist):
    """Every company's newest share, its change on the newest day and over the last five days that were read."""
    if not hist:
        return {"ok": False, "error": "لم تصل بيانات ملكية الأجانب بعد."}
    days = sorted(hist)
    last, week, rows = days[-1], days[-5:], {}
    for d in days:
        for code, (name, a, b) in hist[d]["rows"].items():
            r = rows.setdefault(code, {"n": name, "own": b, "day": 0.0, "first": None})
            r["own"], r["n"] = b, name
            if d in week and r["first"] is None:
                r["first"] = a
            if d == last:
                r["day"] = round(b - a, 2)
    out = {c: {"n": r["n"], "own": r["own"], "day": r["day"], "week": round(r["own"] - r["first"], 2) if r["first"] is not None else 0.0}
           for c, r in rows.items()}
    return {"ok": True, "date": last, "days": len(week), "url": hist[last]["url"], "source": "أرقام", "rows": out}


def ownership():
    """The saved figures at once; a new reading starts in the background when they are old."""
    hist, _ = cache_get("fown|hist")
    tried, _ = cache_get("fown|try", max_age=EVERY)
    if not tried and BUSY.acquire(False):
        cache_put("fown|try", {"at": time.time()})

        def work():
            try:
                refresh()
            except Exception as e:
                record("WARN", "foreign.refresh", e)
            finally:
                BUSY.release()
        t = threading.Thread(target=work, daemon=True)
        t.start()
        if not hist:
            t.join(45)
            hist, _ = cache_get("fown|hist")
    return summary(hist or {})
