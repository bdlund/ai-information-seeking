#!/usr/bin/env python3
"""Weekly OpenAlex pull for the AI and Information Seeking site.
Stores metadata only (title, authors, venue, year, link). Abstracts are used in memory
for topic clustering and are never written to disk. API key comes from OPENALEX_API_KEY."""
import json, os, sys, time, re, datetime, urllib.parse, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
DATA = os.path.join(ROOT, "data")
KEY = os.environ.get("OPENALEX_API_KEY", "")
BASE = "https://api.openalex.org"
SELECT = ("id,doi,title,publication_year,publication_date,type,cited_by_count,authorships,"
          "primary_location,primary_topic,abstract_inverted_index,is_retracted,open_access,best_oa_location")

def api(path, params):
    p = dict(params)
    if KEY:
        p["api_key"] = KEY
    url = BASE + path + "?" + urllib.parse.urlencode(p)
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ai-information-seeking-site"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503):
                time.sleep(5 * (attempt + 1)); continue
            if e.code == 404:
                return None
            raise
        except urllib.error.URLError:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("OpenAlex request failed: " + path)

def bare_doi(d):
    return (d or "").lower().replace("https://doi.org/", "").strip()

def abstract_text(inv):
    if not inv: return ""
    words = []
    for w, pos in inv.items():
        for i in pos: words.append((i, w))
    return " ".join(w for _, w in sorted(words))

def classify(title, abstract):
    text = (title + " " + abstract).lower()
    best, score = "other", 0
    for c in CFG["clusters"]:
        s = sum(text.count(t) for t in c["terms"])
        if s > score: best, score = c["id"], s
    return best

def normalize(w, core=False, seed=False):
    title = (w.get("title") or "").strip()
    loc = w.get("primary_location") or {}
    src = loc.get("source") or {}
    stype = src.get("type") or ""
    wtype = w.get("type") or ""
    preprint = wtype == "preprint" or stype == "repository"
    published = (not preprint) and stype in ("journal", "conference", "book series", "ebook platform", "book")
    auth = [(a.get("author") or {}).get("display_name", "") for a in (w.get("authorships") or [])]
    aids = [((a.get("author") or {}).get("id") or "").replace("https://openalex.org/", "") for a in (w.get("authorships") or []) if (a.get("author") or {}).get("display_name")]
    auth = [a for a in auth if a]
    doi = bare_doi(w.get("doi"))
    topic = ((w.get("primary_topic") or {}).get("display_name")) or ""
    oa = w.get("open_access") or {}
    best = w.get("best_oa_location") or {}
    oa_pdf = best.get("pdf_url") or ""
    oa_url = oa_pdf or oa.get("oa_url") or best.get("landing_page_url") or ""
    return {
        "oa": oa_url if (oa.get("is_oa") or best) else "", "oa_pdf": bool(oa_pdf), "license": best.get("license") or "",
        "id": (w.get("id") or "").replace("https://openalex.org/", ""),
        "doi": doi, "title": title, "authors": auth[:20], "aids": aids[:20], "more_authors": max(0, len(auth) - 20),
        "year": w.get("publication_year"), "date": w.get("publication_date"),
        "venue": src.get("display_name") or "", "sid": (src.get("id") or "").replace("https://openalex.org/", ""), "stype": stype, "status": "published" if published else ("preprint" if preprint else "other"),
        "cited_by": w.get("cited_by_count") or 0, "core": core, "seed": seed,
        "topic": topic, "cluster": classify(title, abstract_text(w.get("abstract_inverted_index"))),
        "url": ("https://doi.org/" + doi) if doi else (loc.get("landing_page_url") or ""),
    }

def relevant(w):
    """Local gate for the broad channel: an information-seeking term must be in the title,
    or appear at least min_abstract_hits times in the abstract; and the topic must not be on the deny list."""
    title = (w.get("title") or "").lower()
    ab = abstract_text(w.get("abstract_inverted_index")).lower()
    terms = [t.lower().replace("*", "") for t in CFG["activity_terms"]]
    in_title = any(t in title for t in terms)
    hits = sum(ab.count(t) for t in terms)
    if not (in_title or hits >= CFG.get("min_abstract_hits", 2)):
        return False
    topic = ((w.get("primary_topic") or {}).get("display_name") or "").lower()
    return not any(re.search(r, topic) for r in CFG.get("exclude_topic_regex", []))

def pages(path, params, cap):
    out, cursor = [], "*"
    while cursor and len(out) < cap:
        r = api(path, dict(params, cursor=cursor, **{"per-page": 100}))
        if not r: break
        out += r.get("results", [])
        cursor = (r.get("meta") or {}).get("next_cursor")
        time.sleep(0.3)
    return out[:cap]

def main():
    if not KEY:
        print("WARNING: OPENALEX_API_KEY not set; requests may be refused.", file=sys.stderr)
    base_filters = ["from_publication_date:" + CFG["from_date"], "has_abstract:true",
                    "is_retracted:false", "language:en"]
    old = {}
    p = os.path.join(DATA, "papers.json")
    if os.path.exists(p):
        old = {x["id"]: x for x in json.load(open(p, encoding="utf-8")).get("papers", [])}

    # 1. Resolve seeds
    seed_ids, seed_works = [], []
    for s in CFG["seeds"]:
        w = api("/works/doi:" + s["doi"], {"select": SELECT})
        if not w:
            print("Seed not found:", s["doi"], file=sys.stderr); continue
        seed_ids.append(w["id"].replace("https://openalex.org/", ""))
        seed_works.append((w, s))
        time.sleep(0.2)
    print("Seeds resolved:", len(seed_ids))

    found = {}
    for w, s in seed_works:
        if not s.get("own"):
            n = normalize(w, core=True, seed=True); found[n["id"]] = n

    for d in CFG.get("include_dois", []):
        w = api("/works/doi:" + d, {"select": SELECT})
        if w:
            n = normalize(w); found.setdefault(n["id"], n)
        else:
            print("Included DOI not found:", d, file=sys.stderr)
        time.sleep(0.2)

    # 2. Core channel: works citing any seed
    for i in range(0, len(seed_ids), 50):
        flt = ",".join(["cites:" + "|".join(seed_ids[i:i + 50])] + base_filters)
        for w in pages("/works", {"filter": flt, "select": SELECT, "sort": "publication_date:desc"}, CFG["max_core"]):
            n = normalize(w, core=True); found[n["id"]] = n
    print("After core channel:", len(found))

    # 3. Broad channel: boolean topic query, two passes (most cited, newest)
    q = lambda terms: " OR ".join('"%s"' % t.replace("*", "") for t in terms)
    search = "title_and_abstract.search:((%s) AND (%s))" % (q(CFG["activity_terms"]), q(CFG["tech_terms"]))
    dropped = 0
    for sort in ("cited_by_count:desc", "publication_date:desc"):
        for w in pages("/works", {"filter": ",".join([search] + base_filters), "select": SELECT, "sort": sort}, CFG["max_broad"] // 2):
            n = normalize(w)
            if n["id"] in found:
                continue
            if not relevant(w):
                dropped += 1
                continue
            found[n["id"]] = n
    print("After broad channel:", len(found), "(dropped by relevance gate: %d)" % dropped)

    # 4. Filters: exclusions, own papers, no title
    own = {bare_doi(x["doi"]) for x in CFG["own_papers"]} | {bare_doi(s["doi"]) for s in CFG["seeds"] if s.get("own")}
    ex = {bare_doi(d) for d in CFG["exclude_dois"]}
    rx = [re.compile(r, re.I) for r in CFG["exclude_title_regex"]]
    pins = {bare_doi(d) for d in CFG["pin_dois"]}
    keep = []
    for n in found.values():
        if not n["title"] or n["doi"] in own or n["doi"] in ex: continue
        if any(r.search(n["title"]) for r in rx) and n["doi"] not in pins: continue
        if (n["year"] or 0) < int(CFG["from_date"][:4]): continue
        n["pinned"] = n["doi"] in pins
        n["first_seen"] = old.get(n["id"], {}).get("first_seen") or datetime.date.today().isoformat()
        keep.append(n)

    # 5. Foundations check (log only)
    chk = {}
    for f in CFG["foundations"]:
        if not f.get("doi"): continue
        w = api("/works/doi:" + f["doi"], {"select": "title,publication_year"})
        ok = bool(w) and abs((w.get("publication_year") or 0) - f["year"]) <= 1
        chk[f["key"]] = {"ok": ok, "openalex_title": (w or {}).get("title", "")}
        if not ok: print("FOUNDATION CHECK FAILED:", f["key"], file=sys.stderr)
        time.sleep(0.2)

    # 5b. Homepages for journals (used to link the "frequent venues" list)
    from collections import Counter
    jc = Counter((n["sid"], n["venue"]) for n in keep if n["status"] == "published" and n["stype"] == "journal" and n["sid"])
    top = [sid for (sid, _), _n in jc.most_common(40)]
    venues = {}
    for i in range(0, len(top), 40):
        r = api("/sources", {"filter": "openalex:" + "|".join(top[i:i + 40]), "select": "id,display_name,homepage_url", "per-page": 50})
        for x in (r or {}).get("results", []):
            venues[x["id"].replace("https://openalex.org/", "")] = x.get("homepage_url") or ""
    json.dump(venues, open(os.path.join(DATA, "venues.json"), "w"), indent=1)

    json.dump({"updated": datetime.date.today().isoformat(), "count": len(keep), "papers": keep},
              open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(chk, open(os.path.join(DATA, "foundations_check.json"), "w"), indent=1)
    print("Wrote", len(keep), "papers")

if __name__ == "__main__":
    main()
