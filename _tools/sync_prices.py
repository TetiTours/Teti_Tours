"""Copy the current admin prices (Supabase) into the static price text of the site.

Runs on GitHub Actions. If Supabase cannot be reached, it changes nothing.
Set SYNC_NOW (ISO date) only for testing.
"""
import json, math, os, re, sys, glob, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
idx = open("index.html", encoding="utf-8").read()

url = re.search(r'SUPABASE_URL="([^"]+)"', idx).group(1)
key = re.search(r'SUPABASE_KEY="([^"]+)"', idx).group(1)
m = re.search(r'TETI_OFFER=\{pct:(\d+),end:"([^"]+)",skip:\[([^\]]*)\]\}', idx)
pct, end = int(m.group(1)), datetime.fromisoformat(m.group(2))
skip = [s.strip().strip('"').lower() for s in m.group(3).split(",") if s.strip()]
now = datetime.fromisoformat(os.environ["SYNC_NOW"]) if os.environ.get("SYNC_NOW") else datetime.now(timezone.utc)

def get(path):
    req = urllib.request.Request(url + "/rest/v1/" + path,
        headers={"apikey": key, "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

try:
    prices = get("tour_prices?select=*")
    packages = get("tour_packages?select=*")
except Exception as e:
    print("Supabase not reachable, nothing changed:", e)
    sys.exit(0)
if not prices and not packages:
    print("No data returned, nothing changed."); sys.exit(0)

def num(v):
    try:
        return None if v in (None, "") else float(v)
    except (TypeError, ValueError):
        return None
def fmt(v):
    return str(int(v)) if float(v).is_integer() else f"{v:.2f}"
def jsround(x):
    return math.floor(x + 0.5)

def card(tid):
    t = tid.strip().lower()
    pk = [p for p in packages if str(p.get("tour_id", "")).strip().lower() == t]
    a = None
    for p in pk:
        v = num(p.get("price_1_2"))
        if v is not None and (a is None or v < a):
            a = v
    if a is None:
        row = next((p for p in prices if str(p.get("Tour_id", "")).strip().lower() == t), None)
        a = num(row.get("price_1_2")) if row else None
    if a is None:
        return None
    on = now <= end and t not in skip
    n = jsround(a * (100 - pct)) / 100 if on else a
    return a, n, bool(pk)

def badge_html(a, n, per):
    sx = " / person" if per else ""
    if n < a:
        return (f'<span class="pfrom">from <s>${fmt(a)}</s></span> <span class="pnow">${fmt(n)}</span>'
                f'<span class="pper">{sx}</span> <span class="psave">Save ${fmt(jsround((a-n)*100)/100)}</span>')
    return f'<span class="pfrom">from</span> <span class="pnow">${fmt(a)}</span><span class="pper">{sx}</span>'

def from_line(a, n, per):
    unit = " per person" if per else " for 1-2 guests"
    small = "<small>Pay cash on arrival &middot; Free cancellation up to 48h</small>"
    if n < a:
        return f'<s>From ${fmt(a)}</s> ${fmt(n)}{unit}<span class="offer-tag">{pct}% OFF until 31 Dec</span>{small}'
    return f"From ${fmt(a)}{unit}{small}"


def badge_html_it(a, n, per):
    sx = " / persona" if per else ""
    if n < a:
        return (f'<span class="pfrom">da <s>${fmt(a)}</s></span> <span class="pnow">${fmt(n)}</span>'
                f'<span class="pper">{sx}</span> <span class="psave">Risparmia ${fmt(jsround((a-n)*100)/100)}</span>')
    return f'<span class="pfrom">da</span> <span class="pnow">${fmt(a)}</span><span class="pper">{sx}</span>'

def from_line_it(a, n, per):
    unit = " a persona" if per else " per 1-2 persone"
    small = "<small>Pagamento in contanti all'arrivo &middot; Cancellazione gratuita fino a 48 ore prima</small>"
    if n < a:
        return f'<s>Da ${fmt(a)}</s> ${fmt(n)}{unit}<span class="offer-tag">{pct}% di sconto fino al 31 dic</span>{small}'
    return f"Da ${fmt(a)}{unit}{small}"

ids = dict(re.findall(r'data-tour-id="([^"]+)">.*?href="(tours/[^"]+)"', idx, re.S))
vals = {tid: card(tid) for tid in ids}
changed = []
for f in ["index.html"] + sorted(glob.glob("tours/*.html")) + ["it/index.html"] + sorted(glob.glob("it/tours/*.html")):
    it = f.startswith("it/"); bh = badge_html_it if it else badge_html; fl = from_line_it if it else from_line; fp = f[3:] if it else f
    if not os.path.exists(f): continue
    s = open(f, encoding="utf-8").read(); o = s
    def rep(mm):
        v = vals.get(mm.group(2))
        return mm.group(1) + bh(*v) + mm.group(4) if v else mm.group(0)
    s = re.sub(r'(<div class="tour-price-badge" data-tour-id="([^"]+)">)(.*?)(</div>)', rep, s)
    if fp.startswith("tours/"):
        tid = next((k for k, p in ids.items() if p == fp), None)
        v = vals.get(tid)
        if v:
            s = re.sub(r'(<div id="fromPriceLine" class="from-price-line" aria-live="polite">)(.*?)(</div>)',
                       lambda mm: mm.group(1) + fl(*v) + mm.group(3), s, count=1, flags=re.S)
    if s != o:
        open(f, "w", encoding="utf-8").write(s); changed.append(f)
print("Changed files:", changed if changed else "none")
