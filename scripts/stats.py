"""Builds assets/{grades,contributions,rank}.svg from the GitHub GraphQL API."""
import json, os, urllib.request
from collections import Counter
from html import escape

USER = os.environ.get("GH_USER", "mspk5196")
QUERY = """query($u:String!){user(login:$u){
 followers{totalCount} pullRequests{totalCount} issues{totalCount}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount
  nodes{stargazerCount}}
 contributionsCollection{contributionYears contributionCalendar{totalContributions
  weeks{contributionDays{date contributionCount}}}}}}"""

def gql(query):
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": query, "variables": {"u": USER}}).encode(),
        {"Authorization": "bearer " + os.environ["GH_TOKEN"]})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in res: raise SystemExit(res["errors"])
    return res["data"]["user"]

def fetch():
    u = gql(QUERY)
    # GitHub only returns one year at a time, so ask for each year separately.
    years = u["contributionsCollection"]["contributionYears"]
    parts = " ".join(
        f'y{y}: contributionsCollection(from:"{y}-01-01T00:00:00Z", to:"{y}-12-31T23:59:59Z")'
        "{totalCommitContributions totalPullRequestReviewContributions contributionCalendar{totalContributions}}"
        for y in years)
    u["years"] = gql("query($u:String!){user(login:$u){" + parts + "}}")
    return u

def rank(u):
    """Our own estimate, modelled on the github-readme-stats formula. Not an official GitHub rank."""
    ys = u["years"].values()
    exp = lambda x: 1 - 2 ** -x
    lognorm = lambda x: x / (1 + x)
    parts = [  # (score, weight)
        (exp(sum(y["totalCommitContributions"] for y in ys) / 1000), 2),
        (exp(u["pullRequests"]["totalCount"] / 50), 3),
        (exp(u["issues"]["totalCount"] / 25), 1),
        (exp(sum(y["totalPullRequestReviewContributions"] for y in ys) / 2), 1),
        (lognorm(sum(r["stargazerCount"] for r in u["repositories"]["nodes"]) / 50), 4),
        (lognorm(u["followers"]["totalCount"] / 10), 1)]
    top = 100 * (1 - sum(s * w for s, w in parts) / sum(w for _, w in parts))
    levels = [(1, "S"), (12.5, "A+"), (25, "A"), (37.5, "A-"), (50, "B+"),
              (62.5, "B"), (75, "B-"), (87.5, "C+"), (100, "C")]
    return next(g for limit, g in levels if top <= limit), top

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

    # An empty today doesn't break the streak, because the day isn't over yet.
    current = 0
    recent = days if days[-1]["contributionCount"] else days[:-1]
    for d in reversed(recent):
        if not d["contributionCount"]:
            break
        current += 1

    # Rating thresholds are our own; edit them here.
    stats = [("Contributions", cal["totalContributions"], "", "in the last year", (1000, 500, 200)),
             ("Longest streak", best, " days", "in a row, last year", (60, 30, 10)),
             ("Public repos", u["repositories"]["totalCount"], "", "on GitHub", (30, 20, 10)),
             ("Current streak", current, " days", "up to today", (60, 30, 10))]
    words = {"S": "Excellent", "A": "Very good", "B": "Good", "C": "Growing"}
    body = []
    for i, (label, v, unit, note, cuts) in enumerate(stats):
        x = 20 + i * 198
        body += [f'<rect x="{x}" y="45" width="186" height="125" rx="8" fill="#161b22" stroke="#30363d"/>',
                 text(x + 93, 70, label, 14, anchor="middle"),
                 text(x + 93, 108, f"{v:,}{unit}", 30, "#f2cc60", "middle"),
                 text(x + 93, 130, note, 12, "#8b949e", "middle"),
                 text(x + 93, 155, words[grade(v, cuts)], 13, "#39d353", "middle")]
    card("grades", 190, "GitHub activity", body)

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

    level, top_pct = rank(u)
    total = sum(y["contributionCalendar"]["totalContributions"] for y in u["years"].values())
    first = min(u["contributionsCollection"]["contributionYears"])
    body = []
    for x, big, small in ((20, level, f"Estimated rank (top {top_pct:.0f}%)"),
                          (416, f"{total:,}", f"Total contributions since {first}")):
        body += [f'<rect x="{x}" y="45" width="384" height="100" rx="8" fill="#161b22" stroke="#30363d"/>',
                 text(x + 192, 100, big, 36, "#f2cc60", "middle"),
                 text(x + 192, 128, small, 13, "#8b949e", "middle")]
    card("rank", 165, "GitHub rank and contributions", body)

if __name__ == "__main__":
    build(fetch())
