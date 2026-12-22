"""One-off look at every operator's page from GitHub's servers. Test branch only."""
import csv, io, json, re, time, urllib.request, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("probe/out"); OUT.mkdir(parents=True, exist_ok=True)
def save(name, text): (OUT / name).write_text(text if isinstance(text, str) else json.dumps(text, ensure_ascii=False, indent=1))
def head(t): print("\n=====", t, flush=True)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MetroLiga/2.0 (+https://github.com/joelucadooley/metro-liga)"})
    with urllib.request.urlopen(req, timeout=30) as r: return r.status, r.read()

with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(locale="en-GB", extra_http_headers={"Accept-Language": "en-GB,en;q=0.9"})

    head("BARCELONA")
    try:
        page = ctx.new_page(); t = time.time()
        r = page.goto("https://www.tmb.cat/en/barcelona-transport/status-metro-network", wait_until="domcontentloaded", timeout=45000)
        print("status", r.status, "domcontentloaded %.1fs" % (time.time() - t))
        for i in range(40):
            d = page.evaluate("() => (document.querySelector('#current_date')||{}).textContent || ''").strip()
            if d: break
            page.wait_for_timeout(500)
        print("current_date", repr(d), "after %.1fs" % (time.time() - t))
        page.wait_for_timeout(1500)
        items = page.evaluate("""() => [...document.querySelectorAll('#network__lines-panel-vigents li.network__lines-item')].map(li => ({
            cls: li.className, line: (li.querySelector('.network__lines-item-link')||{dataset:{}}).dataset.line,
            text: li.innerText.replace(/\\s+/g,' ').slice(0,300)}))""")
        print(json.dumps(items, ensure_ascii=False, indent=1))
        save("barcelona.html", page.content()); page.close()
    except Exception as e: print("ERR", e)

    head("MADRID")
    page = ctx.new_page()
    for s in [f"linea-{n}" for n in (1,2,3,4,5)] + ["linea-6-circular"] + [f"linea-{n}" for n in (7,8,9,10,11)] + ["linea-12-metrosur", "ramal"]:
        try:
            r = page.goto(f"https://www.metromadrid.es/en/linea/{s}", wait_until="domcontentloaded", timeout=30000)
            info = page.evaluate("""() => ({title: document.title, state: (document.querySelector('.tit__line-state')||{}).textContent, cls: (document.querySelector('.tit__line-state')||{}).className,
              n: document.querySelectorAll('li.list-line__element.accordion-item').length, red: document.querySelectorAll('li.list-line__element.accordion-item .text__info-estacion--incidencias.color--red-state').length})""")
            print(s, r.status, json.dumps(info, ensure_ascii=False)); save(f"madrid_{s}.html", page.content())
        except Exception as e: print(s, "ERR", e)
    page.close()

    head("VALENCIA")
    try:
        page = ctx.new_page()
        r = page.goto("https://www.metrovalencia.es/en/", wait_until="domcontentloaded", timeout=45000); t = time.time()
        try:
            page.wait_for_selector(".feed-main-avisos--circulacion:not(.is-hidden), .feed-main-avisos--resto:not(.is-hidden)", timeout=25000, state="attached"); print("feed ready %.1fs" % (time.time() - t))
        except Exception as e: print("feed not ready", str(e)[:200])
        page.wait_for_timeout(1000)
        print(r.status, json.dumps(page.evaluate("""() => [...document.querySelectorAll('li.lista-avisos__item')].map(li => ({cat: li.dataset.categoria, lines: [...li.querySelectorAll('span.linea')].map(s=>s.className), text: li.innerText.replace(/\\s+/g,' ').slice(0,300)}))"""), ensure_ascii=False, indent=1))
        save("valencia_home.html", page.content())
        r = page.goto("https://www.metrovalencia.es/en/service-updates/", wait_until="domcontentloaded", timeout=45000)
        print(r.status, page.evaluate("() => (document.querySelector('section.post_content')||{innerText:''}).innerText.replace(/\\s+/g,' ').slice(0,900)"))
        save("valencia_updates.html", page.content()); page.close()
    except Exception as e: print("ERR", e)

    head("SEVILLA")
    try:
        page = ctx.new_page(); seen = {}
        def on(resp):
            if "incidenciasmetro" in resp.url or "estados-tce" in resp.url:
                try: seen[resp.url] = [resp.status, resp.text()]
                except Exception as e: seen[resp.url] = [resp.status, "ERR " + str(e)]
        page.on("response", on)
        r = page.goto("https://www.metro-sevilla.es/proximos", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(7000); print(r.status, page.title(), json.dumps(seen, ensure_ascii=False)[:800])
        print("visible:", page.evaluate("() => document.body.innerText.replace(/\\s+/g,' ').slice(0,700)"))
        save("sevilla_proximos.html", page.content())
        print("inputs:", page.evaluate("() => [...document.querySelectorAll('input,button')].map(e => e.tagName+'|'+(e.type||'')+'|'+(e.placeholder||'')+'|'+e.id+'|'+(e.textContent||'').trim().slice(0,40)+'|'+(!!e.offsetParent)).join('\\n')"))
        # walk the station picker the way a visitor would
        t = time.time(); found = []
        for st in ["Ciudad Expo", "Cavaleri", "Nervión"]:
            try:
                box = page.locator("input[placeholder='Selecciona estación']"); box.click(timeout=5000); box.fill(st)
                page.locator("[role=option]").filter(has_text=st).first.click(timeout=5000)
                with page.expect_response(lambda x: "estados-tce" in x.url, timeout=12000) as ri: page.get_by_role("button", name="Consultar").click()
                body = ri.value.json(); found.append([st, ri.value.url.split("/")[-2], len(body), [d["Dispositivo"] for d in body if d.get("Valor") != "true"], body[0].get("UpdatedAt") if body else None])
            except Exception as e: found.append([st, "ERR", str(e)[:300]])
        print("picker %.1fs" % (time.time() - t), json.dumps(found, ensure_ascii=False)); page.wait_for_timeout(1500)
        save("sevilla_station.html", page.content()); page.close()
    except Exception as e: print("ERR", e)

    head("GRANADA")
    try:
        page = ctx.new_page(); reqs = []
        page.on("response", lambda resp: reqs.append([resp.request.method, resp.status, resp.request.resource_type, resp.url]))
        r = page.goto("https://metropolitanogranada.es/horariosreal", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(12000); print(r.status, page.title())
        print(page.evaluate("() => document.body.innerText.replace(/\\s+/g,' ').slice(0,3500)"))
        for q in reqs:
            if q[2] in ("xhr", "fetch", "document", "script"): print("  ", q)
        save("granada.html", page.content()); page.close()
    except Exception as e: print("ERR", e)

    head("PALMA")
    try:
        page = ctx.new_page()
        r = page.goto("https://www.tib.org/en/linies-i-horaris/metro/-/linia/M1", wait_until="domcontentloaded", timeout=45000); t = time.time()
        page.wait_for_selector(".ctm-line-detail-header-info", timeout=25000); print("ready %.1fs" % (time.time() - t)); page.wait_for_timeout(1500)
        print(r.status, page.evaluate("() => document.querySelector('.ctm-line-detail-header-info').outerHTML.replace(/\\s+/g,' ')"))
        print(page.evaluate("() => { const a=[...document.querySelectorAll('a.ctm-line-list-item')]; return JSON.stringify({n:a.length, m1:a.filter(x=>x.pathname.endsWith('/metro/-/linia/M1')).map(x=>x.innerHTML.replace(/\\s+/g,' ')), noticed:a.filter(x=>x.querySelector('img[src*=\"warning.svg\"],img[src*=\"ALERTA\"]')).length}) }"))
        save("palma.html", page.content()); page.close()
    except Exception as e: print("ERR", e)
    browser.close()

head("BILBAO")
try:
    s, b = get("https://cms.metrobilbao.eus/es/get/open_data/json/avisos/en"); print(s, b.decode()[:1500]); save("bilbao_avisos.json", b.decode())
    s, b = get("https://cms.metrobilbao.eus/get/open_data/horarios/en"); print(s, len(b))
    z = zipfile.ZipFile(io.BytesIO(b)); print(z.namelist())
    rd = lambda n: list(csv.DictReader(io.StringIO(z.read(n).decode("utf-8-sig"))))
    routes, trips, stops = rd("routes.txt"), rd("trips.txt"), {x["stop_id"]: x for x in rd("stops.txt")}
    for x in routes: print({k: x.get(k) for k in ("route_id", "route_short_name", "route_long_name", "route_color", "route_text_color")})
    t2r = {x["trip_id"]: x["route_id"] for x in trips}; rs = {}
    for x in rd("stop_times.txt"): rs.setdefault(t2r[x["trip_id"]], set()).add(x["stop_id"])
    for k, v in rs.items(): print(k, len(v), sorted((s, stops[s]["stop_name"], stops[s].get("parent_station")) for s in v))
except Exception as e: print("ERR", repr(e))
