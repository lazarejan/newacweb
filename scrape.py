# from with AI
from html import escape
from operator import truediv
from flask.cli import load_dotenv
import os
import requests
from bs4 import BeautifulSoup
from pprint import pprint
from datetime import date, datetime
from zoneinfo import ZoneInfo

TBILISI_TZ = ZoneInfo("Asia/Tbilisi")

def to_num(s):
    s = s.strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return s or None

def table_html(rows, headers=None, decimals=4):
    def cell(v):
        if v is None:
            return "<td></td>"
        if isinstance(v, float):
            return f'<td class="num">{v:,.{decimals}f}</td>'
        return f"<td>{escape(str(v))}</td>"

    out = ['<table class="data-table">']
    if headers:
        out.append("<thead><tr>" + "".join(f"<th>{escape(h)}</th>" for h in headers) + "</tr></thead>")
    out.append("<tbody>")
    out += ["<tr>" + "".join(cell(v) for v in r) + "</tr>" for r in rows]
    out.append("</tbody></table>")
    return "\n".join(out)

def build_page(tables: dict, headers=None, title="Balances"):
    """tables = {"akhmeta": rows, "debeda": rows, ...} (rows already converted with to_num)"""
    buttons = "\n".join(
        f'<button class="tab" data-tab="{k}">{escape(k.replace("_", " ").title())}</button>'
        for k in tables
    )
    panels = "\n".join(
        f'<section class="panel" id="{k}">{table_html(rows, headers)}</section>'
        for k, rows in tables.items()
    )
    first = next(iter(tables))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>
  body {{ font-family: sans-serif; margin: 20px; }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 4px; border-bottom: 2px solid #ccc; }}
  .tab {{ padding: 8px 16px; border: 1px solid #ccc; border-bottom: none; background: #f3f3f3;
         cursor: pointer; border-radius: 6px 6px 0 0; font-size: 14px; }}
  .tab.active {{ background: #fff; font-weight: bold; border-color: #888; }}
  .panel {{ display: none; padding-top: 12px; overflow-x: auto; }}
  .panel.active {{ display: block; }}
  .data-table {{ border-collapse: collapse; }}
  .data-table th, .data-table td {{ border: 1px solid #ccc; padding: 4px 10px; }}
  .data-table td.num {{ text-align: right; }}
  .data-table tbody tr:last-child {{ font-weight: bold; background: #f3f3f3; }}
</style></head>
<body>
<div class="tabs">
{buttons}
</div>
{panels}
<script>
  const tabs = document.querySelectorAll('.tab');
  const panels = document.querySelectorAll('.panel');
  function show(id) {{
    if (!document.getElementById(id)) id = '{first}';
    tabs.forEach(t => t.classList.toggle('active', t.dataset.tab === id));
    panels.forEach(p => p.classList.toggle('active', p.id === id));
  }}
  tabs.forEach(t => t.addEventListener('click', () => {{ location.hash = t.dataset.tab; }}));
  window.addEventListener('hashchange', () => show(location.hash.slice(1)));
  show(location.hash.slice(1));
</script>
</body></html>"""
# to with AI

"""
Login + scrape helper for https://acweb.gse.com.ge/acweb/ (ASP.NET WebForms).

pip install requests beautifulsoup4
Credentials are read from environment variables so they are not hardcoded:
    set ACWEB_USER=...   set ACWEB_PASS=...      (Windows)
    export ACWEB_USER=... ACWEB_PASS=...         (Linux/Mac)
"""

BASE = "https://acweb.gse.com.ge/acweb"
LOGIN_URL = f"{BASE}/Login.aspx"

# Form field names, taken from the HAR
F_USER = "ctl00$ContentPlaceHolder1$MainLogin$UserName"
F_PASS = "ctl00$ContentPlaceHolder1$MainLogin$Password"
F_BTN = "ctl00$ContentPlaceHolder1$MainLogin$LoginButton"
F_LANG = "ctl00$ContentPlaceHolder1$cboLang"


def hidden_fields(html: str) -> dict:
    """Collect every hidden <input> (__VIEWSTATE, __EVENTVALIDATION, ...)."""
    soup = BeautifulSoup(html, "html.parser")
    return {
        i["name"]: i.get("value", "")
        for i in soup.find_all("input", type="hidden")
        if i.get("name")
    }


def login(username: str, password: str, return_url: str | None = None) -> requests.Session:
    s = requests.Session()  # keeps cookies (ASP.NET_SessionId, .ASPXAUTH) automatically
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.8",
    })

    params = {"ReturnUrl": return_url} if return_url else None

    # 1) GET login page -> fresh __VIEWSTATE / __EVENTVALIDATION (they change every time)
    r = s.get(LOGIN_URL, params = params, timeout=30)
    r.raise_for_status()
    data = hidden_fields(r.text)

    # 2) POST credentials + hidden fields
    data.update({
        "__EVENTTARGET": "",
        "__EVENTARGUMENT": "",
        "__LASTFOCUS": "",
        F_LANG: "ru-RU",
        F_USER: username,
        F_PASS: password,
        F_BTN + ".x": "39",   # it's an <input type="image">, so click coords are sent
        F_BTN + ".y": "9",
    })
    r = s.post(r.url, data=data, timeout=30)   # r.url keeps the ?ReturnUrl=... query string
    print("Login POST returned", r.status_code, "URL:", r.url, )
    r.raise_for_status()

    # 3) Verify. Failed login = login form comes back (200) with an error and no auth cookie
    return s

def form_fields(html: str) -> dict:
    """Collect the CURRENT value of every submittable form field: hidden
    inputs, text inputs, selected <option> in each <select>, and checked
    checkboxes. Buttons (image/submit) are skipped -- they're only sent
    if you explicitly 'click' them, same as in a real browser."""
    soup = BeautifulSoup(html, "html.parser")
    form = soup.find("form")
    data = {}

    for inp in form.find_all("input"):
        name = inp.get("name")
        if not name:
            continue
        itype = (inp.get("type") or "text").lower()
        if itype in ("submit", "image", "button", "reset"):
            continue
        if itype == "checkbox":
            if inp.has_attr("checked"):
                data[name] = inp.get("value", "on")
            continue
        data[name] = inp.get("value", "")

    for sel in form.find_all("select"):
        name = sel.get("name")
        if not name:
            continue
        opt = sel.find("option", selected=True) or sel.find("option")
        if opt:
            data[name] = opt.get("value", opt.get_text(strip=True))

    return data


def fetch_report(session: requests.Session, cfg: dict) -> requests.Response:
    """GET the report page, then POST the full form state (with your
    date params overridden) while 'clicking' the Run button, so the
    server actually executes the query instead of just redisplaying
    the form."""
    r = session.get(cfg["url"], timeout=30)
    r.raise_for_status()

    params = cfg.get("params")
    if params:
        data = form_fields(r.text)
        data.update(params)
        data["btRun.x"] = "10"      # simulate clicking the "Run" image button
        data["btRun.y"] = "10"
        r = session.post(r.url, data=data, timeout=30)
        r.raise_for_status()

    return r

def parse_row_dt(raw_str: str) -> datetime:
    raw_str = raw_str.strip()

    # Formats that already include a date
    for fmt in ("%m/%d/%Y %I:%M %p", "%m/%d/%Y"):
        try:
            dt = datetime.strptime(raw_str, fmt)
            return dt.replace(tzinfo=TBILISI_TZ)
        except ValueError:
            continue

    # Format with time only: '1:00 AM' (attaches today's date in Tbilisi)
    t = datetime.strptime(raw_str, "%I:%M %p").time()
    today_tbilisi = datetime.now(TBILISI_TZ).date()
    return datetime.combine(today_tbilisi, t, tzinfo=TBILISI_TZ)


def parse_table(html: str, id: str, is_today: bool = False) -> list[list[str]]:
    """Parse the main table from the report page."""
    soup = BeautifulSoup(html, "html.parser")

    main_table = soup.find("table", id = id)

    if not main_table:
        raise ValueError("Main table not found in HTML")
    main_table = main_table.find_all("tr", recursive=False)
    list_table = []
    for i, tr in enumerate(main_table):
        if i == 0:
            continue  # skip header row
        row = [x.get_text(strip=True) for x in tr.find_all("td")]
        if row[1] == '':
            list_table.append(row)
            break
        if is_today and datetime.now(TBILISI_TZ) < parse_row_dt(row[0]): # es imushavebs mxolod grup 1is 4 reportebze
            last_total_row = [x.get_text(strip=True) for x in main_table[-1].find_all("td")]
            list_table.append(last_total_row)
            break
        list_table.append(row)
    return list_table

def take_last_period(table: list[list[str]]) -> float:
    """in last hours, minutes (hour, 30 minute) generated in megawatts"""
    return table[-2][2] if table else 0.0

def take_long_period_sum(table: list[list[str]]) -> float:
    """total generated in long period (day, month, period) in gigawatts"""
    return table[-1][2] / 1000 if table else 1.0

def html_table(html: str, id: str) -> str:
    """Return the HTML of the main table from the report page."""
    soup = BeautifulSoup(html, "html.parser")
    main_table = soup.find("table", id = id)
    if not main_table:
        raise ValueError("Main table not found in HTML")
    return str(main_table)

urls = {
        "akhmeta": {
            "url": (
                
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=68&g=4"
            ),
            "id": "gvBalance",
            "params": {
                "DatePeriodControl$dtStartCtrl": "12/10/2026",
                "cboAverage": "60", # ramdenxanshi ertxel unda daabrunos reportshi, 60 = 1 hour, 30 = 30 min, 15 = 15 min
                "DatePeriodControl$dtEndCtrl": "11/25/2026",
                "DatePeriodControl$cboTimeType": "0"
            }
        },
        "debeda": {
            # https://acweb.gse.com.ge/acweb/Reports/GR1/GRBalances.aspx?s=550&o=71&g=4
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=71&g=4"
            ),
            "id": "gvBalance"
            ,"params": {
                "DatePeriodControl$dtStartCtrl": "11/15/2026",
                "cboAverage": "60", # ramdenxanshi ertxel unda daabrunos reportshi, 60 = 1 hour, 30 = 30 min, 15 = 15 min
                "DatePeriodControl$dtEndCtrl": "11/25/2026",
                "DatePeriodControl$cboTimeType": "1"
            }
        },
        "kasleti_2": {
            # https://acweb.gse.com.ge/acweb/Reports/GR1/GRBalances.aspx?s=550&o=84&g=4
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=84&g=4"
            ),
            "id": "gvBalance"
            ,"params": {
                "DatePeriodControl$dtStartCtrl": "12/10/2026",
                "cboAverage": "30", # ramdenxanshi ertxel unda daabrunos reportshi, 60 = 1 hour, 30 = 30 min, 15 = 15 min
                "DatePeriodControl$dtEndCtrl": "12/10/2026",
                "DatePeriodControl$cboTimeType": "0"
            }
        },
        "mestiachala_1":{
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=93&g=4"
            ),
            "id": "gvBalance"
            ,"params": {
                "DatePeriodControl$dtStartCtrl": "11/13/2026",
                "cboAverage": "60", # ramdenxanshi ertxel unda daabrunos reportshi, 60 = 1 hour, 30 = 30 min, 15 = 15 min
                "DatePeriodControl$dtEndCtrl": "11/25/2026",
                "DatePeriodControl$cboTimeType": "1"
            }
        },
        "mestiachala_2":{
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=92&g=4"
            ),
            "id": "gvBalance"
            ,"params": {
                "DatePeriodControl$dtStartCtrl": "12/10/2026",
                "cboAverage": "30", # ramdenxanshi ertxel unda daabrunos reportshi, 60 = 1 hour, 30 = 30 min, 15 = 15 min
                "DatePeriodControl$dtEndCtrl": "12/10/2026",
                "DatePeriodControl$cboTimeType": "0"
            }
        },
        "wind_farm":{
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=77&g=4"
            ),
            "id": "gvBalance"
            ,"params": {
                "DatePeriodControl$dtStartCtrl": "11/13/2026",
                "cboAverage": "60", # ramdenxanshi ertxel unda daabrunos reportshi, 60 = 1 hour, 30 = 30 min, 15 = 15 min
                "DatePeriodControl$dtEndCtrl": "11/25/2026",
                "DatePeriodControl$cboTimeType": "1"
            }
        }
    }

if __name__ == "__main__":
    # The report URL from your HAR (change dates / station params as needed)
    load_dotenv()
    session = login(os.environ.get("USER"), os.environ.get("PASS"))
    akhmeta_table = []
    debeda_table = []
    kasleti_2_table = []
    mestiachala_1_table = []
    mestiachala_2_table = []
    wind_farm_table = []

    tables = {}
    for name, cfg in urls.items():
        merged_cfg = {**cfg, "params": {**cfg.get("params", {})}}
        r = fetch_report(session, merged_cfg)
        r.raise_for_status()
        raw = parse_table(r.text, merged_cfg["id"], datetime.today(TBILISI_TZ).date() == datetime.strptime(cfg["params"]["DatePeriodControl$dtStartCtrl"], "%m/%d/%Y").date())
        tables[name] = [[to_num(c) for c in row] for row in raw]
        
    pprint(tables["kasleti_2"])
    pprint(tables["mestiachala_2"])

    ## this code generates index.html for webpage
    # with open("index.html", "w", encoding="utf-8") as f:
    #     f.write(build_page(tables))
# to with AI


# cbotimeperiod values
# {"12:30 AM": 30,
# "1:00 AM": 60,
# "1:30 AM": 90,
# "2:00 AM": 120,
# "2:30 AM": 150,
# "3:00 AM": 180,
# "3:30 AM": 210,
# "4:00 AM": 240,
# "4:30 AM": 270,
# "5:00 AM": 300,
# "5:30 AM": 330,
# "6:00 AM": 360,
# "6:30 AM": 390,
# "7:00 AM": 420,
# "7:30 AM": 450,
# "8:00 AM": 480,
# "8:30 AM": 510,
# "9:00 AM": 540,
# "9:30 AM": 570,
# "10:00 AM": 600,
# "10:30 AM": 630,
# "11:00 AM": 660,
# "11:30 AM": 690,
# "12:00 PM": 720,
# "12:30 PM": 750,
# "1:00 PM": 780,
# "1:30 PM": 810,
# "2:00 PM": 840,
# "2:30 PM": 870,
# "3:00 PM": 900,
# "3:30 PM": 930,
# "4:00 PM": 960,
# "4:30 PM": 990,
# "5:00 PM": 1020,
# "5:30 PM": 1050,
# "6:00 PM": 1080,
# "6:30 PM": 1110,
# "7:00 PM": 1140,
# "7:30 PM": 1170,
# "8:00 PM": 1200,
# "8:30 PM": 1230,
# "9:00 PM": 1260,
# "9:30 PM": 1290,
# "10:00 PM": 1320,
# "10:30 PM": 1350,
# "11:00 PM": 1380,
# "11:30 PM": 1410,
# "12:00 AM": 0
# }

# DatePeriodControl$cboTimeType 
# day: 0, aprioritetebs DatePeriodControl$dtStartCtrl
# period: 1, 
# month: 2