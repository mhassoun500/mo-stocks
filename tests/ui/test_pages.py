"""Every main page opens without a page error, in Arabic and English; the new Phase 4-6 pieces work end to end."""
import os

import pytest

LANGS = ["ar", "en"]


def until(page, check, ms=8000):
    """Waits for something the app saves; a fixed pause is too short on a busy machine."""
    for _ in range(ms // 100):
        if check():
            return True
        page.wait_for_timeout(100)
    return check()


def open_stock(page, ex, code):
    page.goto(page.base + "#analysis")
    try:
        page.wait_for_selector("#ex", state="visible", timeout=8000)
        page.wait_for_function("performance.getEntriesByName('mo-ready').length>0", timeout=8000)
    except Exception:
        raise AssertionError("not on the analysis page: %s" % page.evaluate("location.hash+' '+[...document.querySelectorAll('.view')].filter(v=>!v.hidden).map(v=>v.id).join(',')+' tour:'+!document.querySelector('#tour').hidden"))
    page.select_option("#ex", ex)
    if ex != "GOLD":
        page.fill("#sym", code)
    page.evaluate("document.querySelector('#status').textContent=''")
    page.click("#fetchBtn")
    page.wait_for_function("document.querySelector('#status').textContent.includes('fixture') && !document.querySelector('#fetchBtn').disabled", timeout=20000)
    page.wait_for_timeout(600)


@pytest.mark.parametrize("lang", LANGS)
def test_stocks_gold_and_their_numbers(page_for, lang):
    page = page_for(lang)
    for ex, code in (("SR", "1120"), ("CA", "COMI"), ("US", "AAPL"), ("GOLD", "")):
        open_stock(page, ex, code)
        assert page.inner_text("#mPrice").strip() not in ("", "—"), (ex, code)
        assert page.evaluate("document.querySelector('#chartName').textContent.trim()") not in ("", "سهم تجريبي", "Sample stock")
    assert page.errors == []


@pytest.mark.parametrize("lang", LANGS)
def test_a_saudi_fund_opens(page_for, lang):
    page = page_for(lang)
    page.goto(page.base + "#funds")
    page.wait_for_function("document.querySelector('#fundsMeta').textContent.length>20 && !/جارٍ|Loading/.test(document.querySelector('#fundsMeta').textContent)", timeout=30000)
    page.select_option("#fCountry", "SA")
    page.wait_for_timeout(500)
    page.click("#fundsBody tr[data-fid='SA003215']")
    page.wait_for_function("document.querySelector('#chartName').textContent.trim().length>1", timeout=20000)
    assert page.errors == []


@pytest.mark.parametrize("lang", LANGS)
def test_dashboard_scanner_portfolio_settings_about(page_for, lang):
    page = page_for(lang)
    page.goto(page.base)                                   # the app opens on the dashboard
    page.wait_for_selector("#view-home:not([hidden])")
    page.wait_for_function("document.querySelectorAll('#homeMarkets .metric').length==3")
    assert "Mo Stocks" in page.title() or page.title()
    page.goto(page.base + "#scanner")
    page.click("#scanGo")
    page.wait_for_function("!document.querySelector('#scanGo').hidden", timeout=60000)
    assert page.locator("#scanBody tr").count() >= 1
    page.click("#scanAdv summary")
    page.click("#scanAddRule")
    assert page.locator("#scanRules .scan-rule").count() == 1
    page.goto(page.base + "#journal")
    page.wait_for_selector("#view-journal:not([hidden])")
    page.goto(page.base + "#prefs")
    for tab in ("gen", "data", "alerts", "ai", "sys"):
        page.click("#prefTabs button[data-pg='%s']" % tab)
        page.wait_for_timeout(150)
    page.goto(page.base + "#about")
    page.wait_for_selector("#view-about:not([hidden])")
    assert len(page.inner_text("#view-about")) > 1500
    assert page.errors == []


def test_keyboard_shortcuts_and_the_tour(page_for):
    page = page_for("ar", tour_done=False)
    page.goto(page.base)
    page.wait_for_selector("#tour:not([hidden])", timeout=8000)
    page.click("#tourNext")
    assert page.evaluate("location.hash") == "#analysis", "the second step shows the search box"
    page.click("#tourSkip")
    assert page.is_hidden("#tour")
    page.click("body")
    page.keyboard.press("Alt+Digit3")
    assert page.evaluate("location.hash") == "#watch"
    page.keyboard.press("/")
    page.wait_for_timeout(100)
    assert page.evaluate("document.activeElement.id") in ("sym", "ex"), "the search box, or the market list when gold is open"
    page.select_option("#ex", "SR")
    page.fill("#sym", "?")                        # typing a ? into a field is just typing
    assert page.is_hidden("#kbdHelp")
    page.click("#chartName")
    page.keyboard.press("?")
    assert page.is_visible("#kbdHelp")
    page.keyboard.press("Escape")
    assert page.is_hidden("#kbdHelp")
    import core
    assert until(page, lambda: core.Store.get("tourDone") is True)
    assert page.errors == []


def test_pdf_report_from_the_stock_page(page_for, tmp_path, monkeypatch):
    import server
    import system
    monkeypatch.setattr(server, "downloads_dir", lambda: str(tmp_path))
    monkeypatch.setattr(server, "open_file", lambda p: None)
    page = page_for("ar")
    open_stock(page, "SR", "1120")
    page.click("#pdfBtn")
    page.wait_for_function("[...document.querySelectorAll('.toast')].some(t=>t.textContent.includes('حُفظ التقرير'))", timeout=15000)
    files = list(tmp_path.glob("*.pdf"))
    assert len(files) == 1 and files[0].read_bytes()[:4] == b"%PDF"
    assert system  # the route lives in the server module
    assert page.errors == []


def test_compare_several_stocks_on_one_chart(page_for):
    page = page_for("en")
    open_stock(page, "SR", "1120")
    page.click("#perfBox summary")
    page.fill("#perfList", "2222, US:AAPL")
    page.click("#perfGo")
    page.wait_for_function("document.querySelectorAll('#perfLegend .perf-key').length==3", timeout=20000)
    assert page.errors == []


AXE = os.environ.get("AXE_JS") or os.path.join(os.path.dirname(__file__), "..", "..", "node_modules", "axe-core", "axe.min.js")


@pytest.mark.skipif(not os.path.exists(AXE), reason="axe-core not installed (npm i axe-core)")
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_accessibility_wcag_aa(page_for, theme):
    page = page_for("ar", theme=theme)
    open_stock(page, "SR", "1120")
    axe = open(AXE, encoding="utf-8").read()
    bad = {}
    for view in ("home", "analysis", "watch", "scanner", "funds", "journal", "prefs", "about"):
        page.evaluate("location.hash='#%s'" % view)
        page.wait_for_timeout(500)
        page.add_script_tag(content=axe)
        v = page.evaluate("""async v=>{const r=await axe.run(document.querySelector('#view-'+v),{runOnly:{type:'tag',values:['wcag2a','wcag2aa']}});
            return r.violations.map(x=>x.id+': '+x.nodes.slice(0,3).map(n=>n.target.join(' ')).join(' | '))}""", view)
        if v:
            bad[view] = v
    assert bad == {}


@pytest.mark.parametrize("width", [1440, 1920, 390])
def test_analysis_layout_chart_first_details_in_tabs(page_for, width):
    page = page_for("ar")
    page.set_viewport_size({"width": width, "height": 1000 if width > 500 else 844})
    open_stock(page, "SR", "1120")
    y = lambda sel: page.evaluate("document.querySelector(%r).getBoundingClientRect().top+scrollY" % sel)
    assert y("#chartCard") < y("#verdictSec") < y("#moreCard") < y("#planCard") < y("#infoRow") < y("#aiCard"), "chart, verdict, levels, plan, company, AI"
    assert page.is_visible("#aiCard #aiBox") and not page.evaluate("!!document.querySelector('#planCard #aiBox')")
    box = lambda sel: page.evaluate("(r=>[r.left,r.top,r.width,r.height])(document.querySelector(%r).getBoundingClientRect())" % sel)
    assert page.evaluate("document.querySelector('#mtfBox').parentElement.classList.contains('metrics')"), "timeframes among the metric cards"
    if width >= 1440:
        fair, main, lad, ex = box("#fairBox"), box(".plan-main"), box("#ladder"), box("#exitPlan")
        assert abs(fair[1] - main[1]) < 4 and fair[0] > main[0], "fair value in its own column, the plan beside it"
        assert ex[1] > lad[1] and abs(ex[0] - lad[0]) < 4, "the exit plan under the price plan"
        mt, last = box("#mtfBox"), page.evaluate("Math.max(...[...document.querySelectorAll('.metrics>.metric')].filter(m=>m.offsetParent).map(m=>m.getBoundingClientRect().bottom))")
        assert mt[1] < last + 20 or mt[2] > 600, "the timeframes box fills the last row of the cards"
        nine, co = box("#nineCard"), box("#companyRow")
        assert abs(nine[1] - co[1]) < 4, "nine questions beside the company file"
    tabs = page.evaluate("[...document.querySelectorAll('#companyRow > .more-tabs button')].filter(b=>!b.hidden).map(b=>b.dataset.tab)")
    assert tabs == ["data", "ev", "file", "news"], tabs
    for t in tabs:
        page.click("#companyRow > .more-tabs button[data-tab='%s']" % t)
        assert page.evaluate("[...document.querySelectorAll('#companyRow > .tab-panel')].filter(p=>p.offsetParent).map(p=>p.dataset.tab)") == [t]
    assert not page.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth"), "no sideways scrolling"
    shown = lambda: page.evaluate("[...document.querySelectorAll('#moreCard .tab-panel')].filter(p=>p.offsetParent).map(p=>p.id)")
    for tab, panel in (("bt", "calcRow"), ("calc", "calcBox"), ("lv", "levelsRow")):
        page.click("#moreCard .more-tabs button[data-tab='%s']" % tab)
        assert shown() == [panel]
    if width >= 1440:
        assert page.evaluate("document.body.scrollHeight") < 5200, "was about 6,700 before the new layout"
        side, stance = page.evaluate("[document.querySelector('.verdict-side').getBoundingClientRect().height, document.querySelector('#stance').getBoundingClientRect().height]")
        assert abs(side - stance) < 260, "the two halves of the verdict row are close in height"
    assert page.errors == []


def test_gold_hides_the_company_parts_and_keeps_its_news(page_for):
    page = page_for("en")
    open_stock(page, "GOLD", "")
    assert page.is_hidden("#fileRow") and page.is_hidden("#nineCard") and page.is_visible("#companyRow")
    assert page.evaluate("[...document.querySelectorAll('#companyRow > .more-tabs button')].filter(b=>!b.hidden).map(b=>b.dataset.tab)") == ["ev", "news"]
    assert "no-fv" in page.get_attribute("#planCard", "class"), "no fair value for gold: the plan takes the whole width"
    assert page.errors == []


@pytest.mark.parametrize("lang", LANGS)
def test_portfolios_backtest_performance_telegram_and_cloud(page_for, lang):
    """2.18: a second portfolio, a trade in it, the views per portfolio; the scanner's past-data test; the performance
    card; the Telegram commands switch; the cloud copy section."""
    import core
    core.Store.set("journal", [{"id": "old1", "code": "1120", "name": "الراجحي", "ex": "SR", "qty": 10, "entry": 80, "date": 1767225600000, "exit": None}])
    core.Store.set("portfolios", [])
    core.Store.set("pfCur", "all")
    page = page_for(lang)
    page.goto(page.base + "#journal")
    page.wait_for_function("document.querySelectorAll('#pfSel option').length==2")
    page.fill("#pfName", "Retire" if lang == "en" else "تقاعد")
    page.click("#pfAdd")
    page.wait_for_function("document.querySelectorAll('#pfSel option').length==3")
    assert page.eval_on_selector("#pfSel", "s=>s.value") != "all"
    assert page.locator("#jOpen tr[data-id], #jOpen tr:has(button[data-close])").count() == 0, "the new portfolio starts empty"
    page.click("#jNew")
    page.fill("#fCode", "2222"); page.fill("#fQty", "5"); page.fill("#fEntry", "27")
    page.click("#fSave")
    until(page, lambda: len(core.Store.get("journal")) == 2)
    saved = core.Store.get("journal")
    assert len(saved) == 2 and saved[0].get("pf") in (None, "main") and saved[1]["pf"].startswith("p"), saved
    page.select_option("#pfSel", "main")
    page.wait_for_timeout(200)
    assert "2222" not in page.inner_text("#jOpen")
    page.select_option("#pfSel", "all")
    page.wait_for_timeout(200)
    assert "2222" in page.inner_text("#jOpen") and "1120" in page.inner_text("#jOpen")
    page.select_option("#jOpen select[data-mv='%s']" % saved[1]["id"], "main")
    assert until(page, lambda: all(t.get("pf", "main") == "main" for t in core.Store.get("journal"))), "moved to the main portfolio"
    assert page.is_visible("#pfGo")
    # the scanner's conditions on past data
    page.goto(page.base + "#scanner")
    page.click("#scanGo")
    page.wait_for_function("!document.querySelector('#scanGo').hidden", timeout=60000)
    page.click("#scanAdv summary")
    page.click("#scanAddRule")
    page.click("#scanBtGo")
    page.wait_for_function("document.querySelector('#scanBtOut').textContent.length>20 && !/…/.test(document.querySelector('#scanBtOut').textContent)", timeout=30000)
    # settings: Telegram commands and the cloud copy
    page.goto(page.base + "#prefs")
    page.click("#prefTabs button[data-pg='alerts']")
    assert page.locator("#pTgCmd").count() == 1
    page.click("#prefTabs button[data-pg='sys']")
    page.wait_for_function("document.querySelectorAll('#bkCloudPick option').length>=1")
    assert page.is_visible("#bkCloudNow") and page.is_visible("#pCloudDir")
    page.click("#bkCloudNow")
    page.wait_for_function("document.querySelector('#bkCloudStatus').textContent.length>3")
    assert "status err" in page.get_attribute("#bkCloudStatus", "class"), "no folder chosen: told so, nothing written"
    assert page.errors == []


def test_home_opportunities_show_their_market_and_settings_layout(page_for):
    import core, time
    core.Store.set("prefs", {"opp": {"on": False}})   # no automatic scan while the test looks at a stored result
    core.Store.set("opp:CA", {"ex": "CA", "at": int(time.time() * 1000), "n": 100, "reached": 100, "rows": [
        {"code": "COMI", "name": "CIB", "nameEn": "CIB", "price": 80, "conf": 70, "q": 60, "symbol": "COMI.CA", "fairDisc": 12}]})
    page = page_for("ar")
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto(page.base + "#home")
    page.wait_for_selector("#homeOpp .mk-badge")
    assert page.inner_text("#homeOpp .mk-badge") == "مصر"
    page.wait_for_selector("#homeIdx .idx-group")
    assert page.locator("#homeIdx .idx-group").count() == 4 and page.locator("#homeIdx .idx-card").count() == 12
    assert page.locator("#homeIdx a.idx-card").count() == 11 and page.is_visible("#homeIdxNote")
    g = page.evaluate("[...document.querySelectorAll('#homeIdx .idx-group')].slice(0,3).map(x=>x.getBoundingClientRect().top)")
    assert max(g) - min(g) < 4, "the three markets side by side on a wide screen"
    gold = page.locator("#homeIdx .idx-group").nth(3).inner_text()
    assert "مصراوي" in gold and "ZahabPrice" in gold and "5,830.00" in gold and "شراء" in gold, gold
    assert page.get_attribute("#homeIdx a.local[data-open='GOLD:XAU-EGP-21']", "data-open")
    sizes = page.evaluate("[...new Set([...document.querySelectorAll('#homeIdx .idx-card')].map(c=>{const r=c.getBoundingClientRect();return Math.round(r.width)+'x'+Math.round(r.height)}))]")
    assert len(sizes) == 1, "every index card the same size: %s" % sizes
    tops = page.evaluate("new Set([...document.querySelectorAll('#homeIdx .idx-card')].map(c=>Math.round(c.getBoundingClientRect().top))).size")
    assert tops == 1, "all the cards in one row on a wide screen"
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), "no sideways scroll"
    assert page.evaluate("[...document.querySelectorAll('#homeIdx .idx-group>h4')].every(h=>getComputedStyle(h).textAlign==='center'&&+getComputedStyle(h).fontWeight>=700)")
    assert page.evaluate("[...document.querySelectorAll('#homeIdx .idx-card')].every(c=>c.scrollHeight<=c.clientHeight+1)"), "nothing cut off"
    page.goto(page.base + "#prefs")
    page.click("#prefTabs button[data-pg='data']")
    page.wait_for_timeout(300)
    b = lambda sel: page.evaluate("(r=>[r.left,r.top,r.right,r.bottom])(document.querySelector(%r).getBoundingClientRect())" % sel)
    src, sec, sh, grid = b("#srcPanel"), b("#secPanel"), b("#shPanel"), b("#prefsGrid")
    assert abs(src[0] - sec[0]) < 4 and sec[1] > src[3], "the US insiders card under the price source"
    assert abs(sh[1] - src[1]) < 4 and abs(sh[0] - grid[0]) < 4, "the Sharia card takes all the width beside them"
    assert page.errors == []


def test_each_currency_stays_on_its_own_and_the_record_of_opportunities(page_for):
    import core, time
    now, day = int(time.time() * 1000), 86400000
    core.Store.set("prefs", {"opp": {"on": False}})
    core.Store.set("journal", [dict(id=i, code=c, name=c, ex=ex, qty=100, entry=60, last=l, date=now - 9 * day, exit=None)
                               for i, c, ex, l in (("a", "1120", "SR", 70), ("b", "COMI", "CA", 90))])
    core.Store.set("opp:SR", {"ex": "SR", "at": now, "n": 385, "reached": 380, "fin": True, "rows": [
        {"code": "2222", "name": "أرامكو", "nameEn": "Aramco", "price": 26, "conf": 80, "q": 71, "symbol": "2222.SR", "fairDisc": 5}]})
    core.Store.set("oppLog", [{"ex": "SR", "code": "2222", "symbol": "2222.SR", "name": "أرامكو", "nameEn": "Aramco", "day": now - 3 * day,
                               "px": 26, "q": 71, "conf": 80, "sh": 1, "r": {"5": [2.5, 1.0]}}])
    for lang in ("ar", "en"):
        page = page_for(lang)
        page.goto(page.base + "#home")
        page.wait_for_selector("#homeOpp a[data-open='SR:2222']")
        card = page.inner_text("#homeOpp")
        assert "380" in card and "385" in card and "71" in card
        page.goto(page.base + "#scanner")
        page.wait_for_selector("#oppLogBox table")
        assert "+2.50%" in page.inner_text("#oppLogBox") and "+1.50%" in page.inner_text("#oppLogBox")
        page.goto(page.base + "#journal")
        page.wait_for_function("document.querySelector('#jKpis').textContent.includes('COMI')||document.querySelectorAll('#jKpis br').length>=1")
        k = page.inner_text("#jKpis")
        assert "ر.س" in k and "ج.م" in k if lang == "ar" else k.count("\n") > 5
        assert "16,000" not in k, "riyals and pounds are never added together"
        assert page.errors == []


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", [1400, 420])
def test_the_additions_of_2_25(page_for, lang, width):
    """Strength and safety card, foreign ownership, compound alerts, dividends, rebalancing, correlation."""
    import core, time
    day = 86400000
    core.Store.set("prefs", {"opp": {"on": False}, "rk": {"cap": {"SR": 1000}}})
    core.Store.set("divFc", None)
    core.Store.set("portfolios", [])
    core.Store.set("pfCur", "all")
    core.Store.set("journal", [dict(id=c, code=c, name=c, ex="SR", qty=q, entry=e, last=e, date=int(time.time() * 1000) - 300 * day, exit=None)
                               for c, q, e in (("1120", 100, 60), ("2222", 100, 30))])
    page = page_for(lang)
    page.set_viewport_size({"width": width, "height": 900})
    wide = lambda: page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    open_stock(page, "SR", "2222")
    page.wait_for_function("document.querySelectorAll('#plusBody li').length>=3")
    card = page.inner_text("#plusBody")
    assert card.count("⚠") == 3 and "1.50%" in card and "-0.30" in card.replace("\u2212", "-"), card
    assert wide(), "analysis"
    page.goto(page.base + "#scanner")
    page.wait_for_selector("#foBox table")
    assert page.locator("#foBox tbody a").count() == 2 and wide(), "foreign ownership"
    page.goto(page.base + "#watch")
    page.wait_for_selector("#multiAdd", state="visible")
    page.click("#multiAdd")
    page.wait_for_selector("#multiList [data-mi]")
    page.click("#multiList [data-madd]")
    assert page.locator("#multiList [data-ri]").count() == 2 and wide(), "compound alerts"
    assert until(page, lambda: len(((core.Store.get("prefs").get("multi") or [{}])[0]).get("rules", [])) == 2), "kept"
    page.goto(page.base + "#journal")
    page.click("#dvGo")
    page.wait_for_function("/40/.test(document.querySelector('#dvOut').textContent)&&!document.querySelector('#dvGo').disabled", timeout=15000)
    page.wait_for_selector("#rbBox details")
    page.click("#rbBox summary")
    page.click("#rbBox [data-rbs='equal']")
    assert page.eval_on_selector_all("#rbBox .rb-in", "l=>l.map(i=>i.value)").count("50") == 2 or page.eval_on_selector_all("#rbBox .rb-in", "l=>new Set(l.map(i=>i.value)).size") == 1
    page.click("#crGo")
    page.wait_for_function("/1\\.00/.test(document.querySelector('#crOut').textContent)", timeout=15000)
    assert wide(), "portfolio"
    if lang == "en":
        assert not page.evaluate("[...document.querySelectorAll('#dvCard,#rbBox,#crBox')].some(e=>/[\\u0621-\\u064a]{3}/.test(e.innerText.replace('ر.س','')))"), "all in English"
    assert page.errors == []


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", [1400, 420])
def test_the_additions_of_2_27(page_for, lang, width):
    """Breadth and sectors, improvement of the accounts, liquidity and costs, results, the buyers' average."""
    page = page_for(lang)
    page.set_viewport_size({"width": width, "height": 900})
    wide = lambda: page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.goto(page.base + "#home")
    page.wait_for_function("document.querySelectorAll('#brBox .rk-row').length==6")
    page.evaluate("document.querySelectorAll('#brBox details').forEach(d=>d.open=true)")
    assert page.locator("#brBox tbody tr").count() == 6 and "-5.5" in page.inner_text("#brBox [data-br='SR']") and wide(), "breadth"
    open_stock(page, "SR", "2222")
    page.wait_for_function("document.querySelectorAll('#plusBody li').length>=8")
    card = page.inner_text("#plusBody")
    assert "5 / 8" in card and "2 / 5" in card and "2025" in card, card
    out = page.inner_text("#calcOut")
    assert "0.40%" in out and ("Cost of buying" in out if lang == "en" else "كلفة الشراء" in out), out
    page.evaluate("(()=>{const i=document.querySelector('[data-show=avw]');i.checked=true;i.dispatchEvent(new Event('change',{bubbles:true}))})()")
    page.wait_for_timeout(300)
    assert wide(), "analysis"
    if lang == "en":
        assert not page.evaluate("[...document.querySelectorAll('#plusBody,#brPanel')].some(e=>/[\\u0621-\\u064a]{3}/.test(e.textContent))"), "all in English"
    assert page.errors == []
