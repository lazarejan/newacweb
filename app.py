import os
from datetime import date, datetime
from flask import Flask, Response, request
from dotenv import load_dotenv
from scrape import fetch_report, login, parse_table, to_num, build_page, urls, take_last_period, take_long_period_sum, TBILISI_TZ
from datetime import datetime, timedelta


app = Flask(__name__)

def to_site_date(iso_date: str) -> str:
    """Convert YYYY-MM-DD (from <input type="date">) to MM/DD/YYYY (what the site expects)."""
    return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%m/%d/%Y")

@app.route("/")
def index():
    load_dotenv()
    session = login(os.environ.get("USER"), os.environ.get("PASS"))

    start_iso = request.args.get("start", (datetime.now(TBILISI_TZ)).strftime("%Y-%m-%d"))
    end_iso = request.args.get("end", (datetime.now(TBILISI_TZ)).strftime("%Y-%m-%d"))
    time_type = request.args.get("time_type", "0")
    average = request.args.get("average", "30")

    start_site = to_site_date(start_iso)

    user_params = {
        "DatePeriodControl$dtStartCtrl": start_site,
        "DatePeriodControl$cboTimeType": time_type,
        "cboAverage": average,
    }
    if time_type == "1":
        user_params["DatePeriodControl$dtEndCtrl"] = to_site_date(end_iso)
    
    header = ["Время / Time", "No", "Прием / Received", "Отдача / Delivered", "Разность / Difference", "Небаланс, % / Imbalance, %", "Есть / Available", "ДБ / DB", "Статус / Status", "События / Events"]
    tables = {}
    for name, cfg in urls.items():
        merged_cfg = {**cfg, "params": {**cfg.get("params", {}), **user_params}}
        r = fetch_report(session, merged_cfg)
        r.raise_for_status()
        raw = parse_table(r.text, merged_cfg["id"], end_iso == datetime.now(TBILISI_TZ).strftime("%Y-%m-%d"))
        tables[name] = [[to_num(c) for c in row] for row in raw]

    end_visible = time_type == "1"

    filter_form = f"""
    <div style="margin-bottom:12px;font-family:sans-serif;">
      <a href="/basic">View Basic Summary &rarr;</a>
    </div>
    <form method="get" style="margin-bottom:16px;font-family:sans-serif;">
      <label>Start: <input type="date" name="start" id="startInput" value="{start_iso}" onchange="syncEnd()"></label>
      <label id="endLabel" style="display:{'inline' if end_visible else 'none'}">
        End: <input type="date" name="end" value="{end_iso}" id="endInput">
      </label>
      <label>Type:
        <select name="time_type" id="timeType" onchange="toggleEnd()">
          <option value="0" {"selected" if time_type == "0" else ""}>Day</option>
          <option value="1" {"selected" if time_type == "1" else ""}>Period</option>
          <option value="2" {"selected" if time_type == "2" else ""}>Month</option>
        </select>
      </label>
      <label>Average:
        <select name="average">
          <option value="30" {"selected" if average == "30" else ""}>30 min</option>
          <option value="60" {"selected" if average == "60" else ""}>60 min</option>
          <option value="1440" {"selected" if average == "1440" else ""}>1 Day</option>
          <option value="43200" {"selected" if average == "43200" else ""}>1 Month</option>
        </select>
      </label>
      <button type="submit">Apply</button>
    </form>
    <script>
      function syncEnd() {{
        var tt = document.getElementById('timeType').value;
        if (tt !== '1') {{
          document.getElementById('endInput').value = document.getElementById('startInput').value;
        }}
      }}
      function toggleEnd() {{
        var tt = document.getElementById('timeType').value;
        var endLabel = document.getElementById('endLabel');
        endLabel.style.display = (tt === '1') ? 'inline' : 'none';
        syncEnd();
      }}
    </script>
    """

    page_html = build_page(tables, headers=header)
    page_html = page_html.replace("<body>", "<body>" + filter_form, 1)

    return Response(
        page_html,
        mimetype="text/html",
        headers={"Cache-Control": "no-store"},
    )


@app.route("/basic")
def basic():
    """aq unda davamato dajamebis bevrnairi variacia, ragaceebi dakomentarebuli rac maqvs egeni damWirdeba"""
    load_dotenv()
    session = login(os.environ.get("USER"), os.environ.get("PASS"))

    today_site = datetime.now(TBILISI_TZ).strftime("%m/%d/%Y")
    # yesterday_site = date.today() - timedelta(days=1)
    average = request.args.get("average", "30")   # user-selectable; 30/60/1440/43200 minutes

    basic_params = {
        "DatePeriodControl$dtStartCtrl": today_site,
        # "DatePeriodControl$dtEndCtrl": today_site,
        "DatePeriodControl$cboTimeType": "0",   # period
        "cboAverage": average,
        # no dtEndCtrl -- not needed/sent in Day mode
    }

    rows_html = []
    for name, cfg in urls.items():
        merged_cfg = {**cfg, "params": basic_params}
        r = fetch_report(session, merged_cfg)
        r.raise_for_status()
        raw = parse_table(r.text, merged_cfg["id"], True)
        table = [[to_num(c) for c in row] for row in raw]

        last_period = take_last_period(table)
        long_sum = take_long_period_sum(table)

        last_period_display = f"{last_period:,.2f} MW" if isinstance(last_period, float) else "N/A"
        long_sum_display = f"{long_sum:,.2f} GW"

        rows_html.append(
            f"<tr><td>{name.replace('_', ' ').title()}</td>"
            f"<td>{last_period_display}</td>"
            f"<td>{long_sum_display}</td></tr>"
        )

    average_form = f"""
      <form method="get" style="margin-bottom:16px;font-family:sans-serif;">
        <label>interval:
          <select name="average">
            <option value="30" {"selected" if average == "30" else ""}>30 min</option>
            <option value="60" {"selected" if average == "60" else ""}>60 min</option>
          </select>
        </label>
        <button type="submit">Apply</button>
      </form>
      """

    page = f"""<!doctype html>
      <html><head><meta charset="utf-8"><title>Basic Summary</title>
      <style>
        body {{ font-family: sans-serif; margin: 20px; }}
        table {{ border-collapse: collapse; }}
        th, td {{ border: 1px solid #ccc; padding: 6px 14px; text-align: right; }}
        th:first-child, td:first-child {{ text-align: left; }}
      </style></head>
      <body>
        <div style="margin-bottom:12px;">
          <a href="/">&larr; Back to Main Page</a>
        </div>
        <h2>Basic Summary &mdash; Today ({today_site})</h2>
        {average_form}
        <table>
          <thead><tr><th>Station</th><th>Generated in last {average} min</th><th>today Total</th></tr></thead>
          <tbody>{''.join(rows_html)}</tbody>
        </table>
      </body></html>"""

    return Response(page, mimetype="text/html", headers={"Cache-Control": "no-store"})
if __name__ == "__main__":
    app.run(debug=True)