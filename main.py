"""
Login + scrape helper for https://acweb.gse.com.ge/acweb/ (ASP.NET WebForms).

pip install requests beautifulsoup4
Credentials are read from environment variables so they are not hardcoded:
    set ACWEB_USER=...   set ACWEB_PASS=...      (Windows)
    export ACWEB_USER=... ACWEB_PASS=...         (Linux/Mac)
"""
import os
import requests
from bs4 import BeautifulSoup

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

def parse_table(html: str, id: str) -> list[list[str]]:
    """Parse the main table from the report page."""
    soup = BeautifulSoup(html, "html.parser")
    main_table = soup.find("table", id = id)
    if not main_table:
        raise ValueError("Main table not found in HTML")

    list_table = []
    for i, tr in enumerate(main_table.find_all("tr", recursive=False)):
        if i == 0:
            continue  # skip header row
        row = [x.get_text(strip=True) for x in tr.find_all("td")]
        list_table.append(row)
    return list_table


if __name__ == "__main__":
    # The report URL from your HAR (change dates / station params as needed)
    urls = {
        "akhmeta": {
            "url": (
                
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=68&g=4"
            ),
            "id": "gvBalance"
            # "params": {
            #     "DatePeriodControl$dtStartCtrl": "11/12/2026"
            # }
        },
        "debeda": {
            # https://acweb.gse.com.ge/acweb/Reports/GR1/GRBalances.aspx?s=550&o=71&g=4
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=71&g=4"
            ),
            "id": "gvBalance"
            # "params": {
            #     "DatePeriodControl$dtStartCtrl": "11/12/2026",
            #     "cboTimePeriod": "30"
            # }
        },
        "kasleti_2": {
            # https://acweb.gse.com.ge/acweb/Reports/GR1/GRBalances.aspx?s=550&o=84&g=4
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=84&g=4"
            ),
            "id": "gvBalance"
            # "params": {
            #     "DatePeriodControl$dtStartCtrl": "11/12/2026",
            #     "cboTimePeriod": "30"
            # }
        },
        "mestiachala_1":{
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=93&g=4"
            ),
            "id": "gvBalance"
        },
        "mestiachala_2":{
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=92&g=4"
            ),
            "id": "gvBalance"
        },
        "wind_farm":{
            "url": (
                f"{BASE}/Reports/GR1/GRBalances.aspx"
                "?s=550&o=77&g=4"
            ),
            "id": "gvBalance"
        }
    }

    session = login("ggu", "qweasz")
    akhmeta_table = []
    debeda_table = []
    kasleti_2_table = []
    mestiachala_1_table = []
    mestiachala_2_table = []
    wind_farm_table = []

    for hesi in urls:
        r = session.get(urls[hesi]["url"], timeout=60)
        r.raise_for_status()
        table = parse_table(r.text, urls[hesi]["id"])
        if hesi == "akhmeta":
            akhmeta_table = table
        elif hesi == "debeda":
            debeda_table = table
        elif hesi == "kasleti_2":
            kasleti_2_table = table
        elif hesi == "mestiachala_1":
            mestiachala_1_table = table
        elif hesi == "mestiachala_2":
            mestiachala_2_table = table
        elif hesi == "wind_farm":
            wind_farm_table = table

    print ("list_table:", debeda_table)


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