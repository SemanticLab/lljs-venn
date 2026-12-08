"""Rebuild collection.js: the people who connect the shrines of the five communities.

    uv run --no-project python scripts/build_collection.py

Two sources go in:

  oral histories  the people listed for each shrine in the atlas checkout (../linked-jazz-lljs-map),
                  with the role the interviews give them there
  newspapers      people a newspaper item reports performing at one of these shrines. Someone the
                  atlas already lists gains the shrine; someone known only from the newspapers is
                  added when they have a Wikidata id or are reported at two or more of the shrines

The five communities and the shrines in each come from the atlas (data/shrine_communities.json) and are
not worked out again here; the shapes of the diagram's regions are kept from the existing collection.js.

Reads the atlas checkout and the Semantic Lab wikibase. Writes collection.js and copies the portraits the
atlas holds into portraits/. Nothing is written to the wikibase.
"""
import argparse, datetime, json, re, shutil, time, urllib.parse, urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
parser.add_argument("--atlas", type=Path, default=ROOT.parent / "linked-jazz-lljs-map", help="checkout of the atlas")
atlas = parser.parse_args().atlas
SEMLAB = "https://query.semlab.io/proxy/wdqs/bigdata/namespace/wdq/sparql"
ORAL, PRESS, SHRINE, BROOKLYN, PERSON = "Q18807", "Q53134", "Q18806", "Q21520", "Q1"
PLACES = f"?shrine wdt:P1 wd:{SHRINE} ; wdt:P11 wd:{ORAL} ; wdt:P125 wd:{BROOKLYN} ."


def ask(query):
    url = SEMLAB + "?format=json&query=" + urllib.parse.quote(query)
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "semlab-data-process"}), timeout=180) as r:
                rows = json.load(r)["results"]["bindings"]
            time.sleep(1)
            return [{k: v["value"] for k, v in row.items()} for row in rows]
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503) or attempt == 5:
                raise
            wait = int(e.headers.get("retry-after") or 5 * 2 ** attempt)
            print(f"  the wikibase answered {e.code}; waiting {wait}s", flush=True)
            time.sleep(wait)
        except (json.JSONDecodeError, TimeoutError, OSError) as e:      # the query service now and then stops mid-answer
            if attempt == 5:
                raise
            print(f"  answer cut short ({type(e).__name__}); asking again", flush=True)
            time.sleep(10)


qid = lambda uri: uri.rsplit("/", 1)[-1]
catalog = {s["qid"]: s for s in json.loads((atlas / "data/brooklyn_jazz_sites.json").read_text())["sites"]}
communities = json.loads((atlas / "data/shrine_communities.json").read_text())
portraits = json.loads((atlas / "data/people_portraits.json").read_text())
old = (ROOT / "collection.js").read_text()
regions = json.loads(old[old.index("{"): old.rindex("}") + 1])["regions"]

groups = [{"id": g["id"], "name": g["name"], "color": g["color"]} for g in communities]
venues = {q: {"name": catalog[q]["name"], "group": i} for i, g in enumerate(communities) for q in g["sites"] if q in catalog}

# ---- the oral histories: the people the atlas lists for each shrine
people = {}
for v in venues:
    for p in catalog[v]["people"]:
        people.setdefault(p["qid"], {"id": p["qid"], "name": p["name"], "sites": {}})["sites"][v] = p["role"]
listed = set(people)

# ---- the newspapers: who is reported performing where, and in which years
persons = {qid(r["p"]) for r in ask(f"SELECT ?p WHERE {{ ?p wdt:P1 wd:{PERSON} }}")}
reported = defaultdict(lambda: defaultdict(set))       # person -> shrine -> years
statements = {}
for r in ask(f"""SELECT DISTINCT ?st ?person ?shrine WHERE {{ {PLACES} ?st ps:P68 ?shrine . ?person p:P68 ?st .
    ?st prov:wasDerivedFrom ?ref . ?ref pr:P26 ?block . ?block wdt:P24 ?doc . ?doc wdt:P11 wd:{PRESS} }}"""):
    person, shrine = qid(r["person"]), qid(r["shrine"])
    if person in persons and shrine in venues:
        statements[r["st"]] = (person, shrine)
        reported[person][shrine]
for r in ask(f"SELECT ?st ?v WHERE {{ {PLACES} ?st ps:P68 ?shrine . VALUES ?pq {{ pq:P98 pq:P120 pq:P121 }} ?st ?pq ?v }}"):
    if r["st"] in statements and re.match(r"\d{4}-", r["v"]):
        person, shrine = statements[r["st"]]
        reported[person][shrine].add(int(r["v"][:4]))

facts = {}
wanted = sorted(set(reported) | listed, key=lambda q: int(q[1:]))
for i in range(0, len(wanted), 250):
    for r in ask(f"""SELECT ?p ?label ?wd ?thumb WHERE {{ VALUES ?p {{ {' '.join('wd:' + q for q in wanted[i:i + 250])} }} ?p rdfs:label ?label . FILTER(LANG(?label) = "en")
        OPTIONAL {{ ?p wdt:P8 ?wd }} OPTIONAL {{ ?p wdt:P3 ?thumb }} }}"""):
        f = facts.setdefault(qid(r["p"]), {"name": r["label"]})
        if re.fullmatch(r"Q\d+", r.get("wd", "")): f.setdefault("wd", r["wd"])
        if "thumb" in r: f.setdefault("thumb", r["thumb"].replace("http://", "https://", 1))

added = 0
for person, where in reported.items():
    f = facts.get(person)
    if not f:
        continue
    if person not in listed and not (f.get("wd") or len(where) >= 2):
        continue                                        # a name that appears at one shrine and nowhere else
    p = people.setdefault(person, {"id": person, "name": f["name"], "sites": {}})
    for shrine, years in where.items():
        if shrine not in p["sites"]:                    # the role the interviews give is kept where there is one
            span = "" if not years else f", {min(years)}" if min(years) == max(years) else f", {min(years)}–{max(years)}"
            p["sites"][shrine] = "reported performing there" + span
            p.setdefault("press", []).append(shrine)    # the links that rest on the newspapers alone
            added += 1

# ---- communities, portraits, order
(ROOT / "portraits").mkdir(exist_ok=True)
out = []
for q, p in people.items():
    p["mask"] = sum(1 << g for g in {venues[v]["group"] for v in p["sites"]})
    photo = dict(portraits.get(q, {}))
    if photo.get("local") and (atlas / photo["local"]).is_file():
        target = ROOT / "portraits" / Path(photo["local"]).name
        if not target.exists():
            shutil.copyfile(atlas / photo["local"], target)
        photo["local"] = "portraits/" + target.name
    else:
        photo.pop("local", None)
    f = facts.get(q, {})
    if f.get("wd"): photo.setdefault("wikidata", f["wd"])
    if f.get("thumb"): photo.setdefault("url", f["thumb"])
    row = {"id": q, "name": p["name"], "mask": p["mask"], "sites": p["sites"], "photo": photo}
    if p.get("press"):
        row["press"] = p["press"]
    out.append(row)

collection = {"groups": groups, "venues": venues, "people": out, "regions": regions, "built": datetime.date.today().isoformat()}
(ROOT / "collection.js").write_text("const collection = " + json.dumps(collection, ensure_ascii=False, separators=(",", ":")) + ";\n")
spread = Counter(bin(p["mask"]).count("1") for p in out)
print(f"{len(venues)} shrines | {len(out)} people ({len(listed)} from the oral histories, {sum(1 for p in out if len(p.get('press', [])) == len(p['sites']))} from the newspapers only) | "
      f"{added} shrine links added from the newspapers | in 1, 2, 3, 4, 5 communities: {[spread.get(n, 0) for n in range(1, 6)]}")
