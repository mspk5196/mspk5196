"""Builds assets/{grades,contributions,languages}.svg from the GitHub GraphQL API."""
import json, os, urllib.request
from collections import Counter
from html import escape

USER = os.environ.get("GH_USER", "mspk5196")
QUERY = """query($u:String!){user(login:$u){
 pullRequests{totalCount}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount
  nodes{languages(first:10){edges{size node{name color}}}}}
 contributionsCollection{contributionCalendar{totalContributions
  weeks{contributionDays{date contributionCount}}}}}}"""

def fetch():
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        {"Authorization": "bearer " + os.environ["GH_TOKEN"]})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in res: raise SystemExit(res["errors"])
    return res["data"]["user"]

def text(x, y, s, size=13, color="#c9d1d9", anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(str(s))}</text>'

def card(name, h, title, body):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="820" height="{h}" viewBox="0 0 820 {h}" '
           f'font-family="Segoe UI,Arial,sans-serif"><rect width="820" height="{h}" rx="10" fill="#0d1117"/>'
           + text(20, 30, title, 16, "#58a6ff") + "".join(body) + "</svg>")
    os.makedirs("assets", exist_ok=True)
    open(f"assets/{name}.svg", "w").write(svg)

def grade(v, cuts):
    for g, c in zip(("S", "A", "B"), cuts):
        if v >= c: return g
    return "C"

def build(u):
    cal = u["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)

    # Grade thresholds are our own; edit them here.
    stats = [("Contributions (1 yr)", cal["totalContributions"], (1000, 500, 200)),
             ("Longest streak", best, (60, 30, 10)),
             ("Public repos", u["repositories"]["totalCount"], (30, 20, 10)),
             ("Pull requests", u["pullRequests"]["totalCount"], (100, 40, 10))]
    body = []
    for i, (label, v, cuts) in enumerate(stats):
        x = 20 + i * 198
        body += [f'<rect x="{x}" y="45" width="186" height="100" rx="8" fill="#161b22" stroke="#30363d"/>',
                 text(x + 93, 85, grade(v, cuts), 32, "#f2cc60", "middle"),
                 text(x + 93, 110, v, 18, anchor="middle"),
                 text(x + 93, 130, label, 12, "#8b949e", "middle")]
    card("grades", 165, "Grades", body)

    colors = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
    top = max([d["contributionCount"] for d in days] + [1])
    body = []
    for i, w in enumerate(weeks):
        for j, d in enumerate(w["contributionDays"]):
            n = d["contributionCount"]
            level = 0 if not n else min(4, 1 + int(3 * n / top + 0.5))
            body.append(f'<rect x="{20 + i * 14.6:.1f}" y="{45 + j * 14}" width="11" height="11" rx="2" fill="{colors[level]}"/>')
    months = Counter()
    for d in days: months[d["date"][:7]] += d["contributionCount"]
    last = sorted(months.items())[-12:]
    peak = max([v for _, v in last] + [1])
    body.append(text(20, 170, "Monthly contributions", 13, "#8b949e"))
    for i, (m, v) in enumerate(last):
        x, h = 30 + i * 65, 90 * v / peak
        body += [f'<rect x="{x}" y="{290 - h:.1f}" width="36" height="{h:.1f}" rx="3" fill="#26a641"/>',
                 text(x + 18, 283 - h, v, 11, anchor="middle"),
                 text(x + 18, 308, m[5:] + "/" + m[2:4], 11, "#8b949e", "middle")]
    card("contributions", 325, f"{cal['totalContributions']} contributions in the last year", body)

    size, color = Counter(), {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            size[n] += e["size"]; color[n] = e["node"]["color"] or "#8b949e"
    total = sum(size.values()) or 1
    body = []
    for i, (n, s) in enumerate(size.most_common(6)):
        y = 58 + i * 26
        body += [text(20, y + 10, n),
                 f'<rect x="150" y="{y}" width="{max(2, 560 * s / total):.1f}" height="12" rx="4" fill="{color[n]}"/>',
                 text(800, y + 10, f"{100 * s / total:.1f}%", anchor="end")]
    card("languages", 220, "Top languages (public repos)", body)

if __name__ == "__main__":
    build(fetch())
