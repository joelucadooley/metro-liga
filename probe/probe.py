"""One-off look at every operator's page from GitHub's servers. Test branch only."""
import base64, gzip, json, time
from playwright.sync_api import sync_playwright

def head(t): print("\n=====", t, flush=True)
def dump(name, text):
    b = base64.b64encode(gzip.compress(text.encode(), 9)).decode()
    print(f"@@BEGIN {name}")
    for i in range(0, len(b), 4000): print("@@" + b[i:i + 4000])
    print(f"@@END {name}")
OUTER = "(sel) => [...document.querySelectorAll(sel)].map(e => e.outerHTML).join('\\n')"

with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(locale="en-GB", extra_http_headers={"Accept-Language": "en-GB,en;q=0.9"})

    head("SEVILLA")
    try:
        page = ctx.new_page()
        page.goto("https://www.metro-sevilla.es/proximos", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(4000)
        dump("sevilla_form.html", page.evaluate(OUTER, "form") or page.evaluate("() => document.querySelector('#container')?.outerHTML || ''"))
        t = time.time(); found = {}
        page.evaluate("() => { const d=document.querySelector('#CybotCookiebotDialog'); if (d) d.remove(); }")
        page.locator(".MuiSelect-root").first.click(timeout=8000)
        names = page.locator("li[role=option]").all_inner_texts(); print("options", names)
        page.keyboard.press("Escape"); page.wait_for_timeout(400)
        for st in names:
            try:
                page.locator(".MuiSelect-root").first.click(timeout=8000)
                page.locator("li[role=option]").filter(has_text=st).first.click(timeout=5000)
                with page.expect_response(lambda x: "estados-tce" in x.url, timeout=12000) as ri: page.get_by_role("button", name="Consultar").click()
                body = ri.value.json()
                found[st] = [ri.value.url.split("/")[-2], len(body), [(d["Dispositivo"], d.get("Valor"), d.get("Estado"), d.get("OpMode"), d.get("Anden")) for d in body if d.get("Valor") != "true"], body[0].get("UpdatedAt") if body else None]
            except Exception as e: found[st] = ["ERR", str(e)[:300]]
        print("picker %.1fs" % (time.time() - t))
        for k, v in found.items(): print("  ", k, json.dumps(v, ensure_ascii=False))
        page.wait_for_timeout(1500); print("text:", page.evaluate("() => document.body.innerText.replace(/\\s+/g,' ')")[600:2200]); page.close()
    except Exception as e: print("ERR", e)

    head("GRANADA")
    try:
        page = ctx.new_page(); bodies = []
        page.on("response", lambda r: bodies.append([r.request.post_data, r.status, r.headers.get("content-type"), r.text()]) if "MGhorariosreal" in r.url else None)
        page.goto("https://metropolitanogranada.es/horariosreal", wait_until="domcontentloaded", timeout=45000); t = time.time()
        page.wait_for_function("() => /Albolote/.test(document.body.innerText)", timeout=25000); print("ready %.1fs" % (time.time() - t)); page.wait_for_timeout(1500)
        print("n bodies", len(bodies)); 
        if bodies: print(bodies[0][:3]); dump("granada_response.txt", bodies[0][3])
        dump("granada_main.html", page.evaluate(OUTER, "[role=main], .region-content"))
        js = page.evaluate("() => fetch('/modules/custom/aopja/js/aopja.js?v=1.x').then(r => r.text())"); dump("granada_aopja.js", js); page.close()
    except Exception as e: print("ERR", e)

    head("VALENCIA")
    try:
        page = ctx.new_page(); got = []
        page.on("response", lambda r: got.append([r.request.post_data, r.status, r.text()]) if "ajax-no-wp" in r.url else None)
        t = time.time(); page.goto("https://www.metrovalencia.es/en/", wait_until="domcontentloaded", timeout=45000); print("dcl %.1fs" % (time.time() - t))
        for _ in range(40):
            if got: break
            page.wait_for_timeout(250)
        print("ajax after %.1fs" % (time.time() - t), [(g[0], g[1], len(g[2])) for g in got])
        if got: dump("valencia_ajax.json", got[0][2])
        page.wait_for_timeout(800); dump("valencia_home_lists.html", page.evaluate(OUTER, ".feed-main-avisos"))
        page.goto("https://www.metrovalencia.es/en/service-updates/", wait_until="domcontentloaded", timeout=45000); dump("valencia_updates.html", page.evaluate(OUTER, "article")); page.close()
    except Exception as e: print("ERR", e)

    head("BARCELONA")
    try:
        page = ctx.new_page(); page.goto("https://www.tmb.cat/en/barcelona-transport/status-metro-network", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_function("() => (document.querySelector('#current_date')||{textContent:''}).textContent.trim()", timeout=25000); page.wait_for_timeout(1000)
        dump("barcelona.html", page.evaluate(OUTER, "#current_date, #network__lines-panel-vigents, #network__lines-panel-proxim")); page.close()
    except Exception as e: print("ERR", e)

    head("MADRID")
    try:
        page = ctx.new_page()
        for s in ("linea-6-circular", "linea-10", "linea-12-metrosur", "ramal"):
            page.goto(f"https://www.metromadrid.es/en/linea/{s}", wait_until="domcontentloaded", timeout=30000)
            dump(f"madrid_{s}.html", page.evaluate("() => { const m=document.querySelector('main')||document.body; const c=m.cloneNode(true); c.querySelectorAll('script,style,svg,noscript').forEach(e=>e.remove()); return c.outerHTML; }"))
        page.close()
    except Exception as e: print("ERR", e)

    head("PALMA (a bus route that has a notice, same template)")
    try:
        page = ctx.new_page(); page.goto("https://www.tib.org/en/linies-i-horaris/metro/-/linia/M1", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_selector(".ctm-line-detail-header-info", timeout=25000); page.wait_for_timeout(1500); dump("palma_m1.html", page.evaluate(OUTER, ".ctm-line-detail-header-info, .ctm-line-detail-alerts"))
        page.goto("https://www.tib.org/en/linies-i-horaris/autobus/-/linia/101", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_selector(".ctm-line-detail-header-info", timeout=25000); page.wait_for_timeout(1500); dump("palma_101.html", page.evaluate(OUTER, ".ctm-line-detail-header-info, .ctm-line-detail-alerts"))
        page.close()
    except Exception as e: print("ERR", e)
    browser.close()
