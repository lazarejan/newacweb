import os
from flask import Flask, Response
from scrape import login, parse_table, to_num, build_page, urls

app = Flask(__name__)

@app.route("/")
def index():
    session = login(os.environ["ACWEB_USER"], os.environ["ACWEB_PASS"])
    tables = {}
    for name, cfg in urls.items():
        r = session.get(cfg["url"], timeout=30)
        r.raise_for_status()
        raw = parse_table(r.text, cfg["id"])
        tables[name] = [[to_num(c) for c in row] for row in raw]
    # your modifications go here
    return Response(
        build_page(tables),
        mimetype="text/html",
        headers={"Cache-Control": "public, s-maxage=900, stale-while-revalidate=60"},
    )