#!/usr/bin/env python3
"""Builds the static site into the repo root from config.json + data/*.json."""
import json, os, html, math, datetime, re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8"))
D = os.path.join(ROOT, "data")
def load(n, default):
    p = os.path.join(D, n)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default
PAP = load("papers.json", {"updated": "", "papers": []})
INS = load("insights.json", {})
CHK = load("foundations_check.json", {})
VEN = load("venues.json", {})
ANN = {k.lower(): v for k, v in load("annotations.json", {}).items()}
try:
    import reportlab  # noqa
    HAVE_PDF = True
except ImportError:
    HAVE_PDF = False
PACKET = "reading-packet.pdf"
sections = []
BASE = CFG["base_url"]; E = html.escape
HOME = "https://bdlund.github.io/"
CL = {c["id"]: c for c in CFG["clusters"]}; CL["other"] = {"id": "other", "name": "Other related work", "desc": "Recent work that matches the search but does not fall clearly into one cluster."}

def score(p):
    s = (40 if p.get("core") else 0) + (30 if p["status"] == "published" else 0)
    s += min(20, 4 * math.log1p(p["cited_by"])) + ((p["year"] or 2020) - 2020) * 1.5
    return s + (100 if p.get("pinned") else 0)

papers = sorted(PAP["papers"], key=score, reverse=True)
pub = [p for p in papers if p["status"] != "preprint"][:CFG["page_limit_published"]]
pre = [p for p in papers if p["status"] == "preprint"][:CFG["page_limit_preprints"]]

CSS = """:root{--ink:#1d2433;--mut:#566074;--acc:#0b5d8a;--bg:#fff;--soft:#f3f6fa;--line:#dbe2ea}
*{box-sizing:border-box}body{margin:0;font:17px/1.65 Georgia,'Times New Roman',serif;color:var(--ink);background:var(--bg)}
a{color:var(--acc)}header{border-bottom:1px solid var(--line);background:var(--soft)}
.wrap{max-width:920px;margin:0 auto;padding:0 20px}nav{display:flex;gap:18px;flex-wrap:wrap;padding:14px 0;font:15px system-ui,sans-serif}
nav a{text-decoration:none;font-weight:600}nav .t{margin-right:auto;color:var(--ink)}
h1{font-size:2rem;line-height:1.25;margin:32px 0 8px}h2{font-size:1.4rem;margin:40px 0 10px;border-bottom:1px solid var(--line);padding-bottom:6px}h3{font-size:1.1rem;margin:22px 0 6px}
.lede{font-size:1.15rem;color:var(--mut)}.box{background:var(--soft);border-left:4px solid var(--acc);padding:12px 18px;margin:18px 0;font-size:.97rem}
.card{border:1px solid var(--line);border-radius:8px;padding:12px 16px;margin:12px 0}.card .m{font:14px system-ui,sans-serif;color:var(--mut)}
.tag{display:inline-block;font:12px system-ui,sans-serif;padding:1px 8px;border-radius:10px;background:#e4f1e8;color:#1e5b32;margin-right:6px}
.tag.pre{background:#fdeed5;color:#7a4a05}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}
footer{margin:60px 0 30px;font:14px system-ui,sans-serif;color:var(--mut);border-top:1px solid var(--line);padding-top:16px}
ol.f li{margin:14px 0}
.layout{display:grid;grid-template-columns:minmax(0,1fr) 270px;gap:32px;align-items:start}
.side{position:sticky;top:16px;margin-top:32px;font:14px/1.45 system-ui,sans-serif}.sbox{border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin-bottom:14px;background:var(--soft)}
.sbox h3{margin:0 0 8px;font-size:1rem}.sbox ol{margin:0;padding-left:20px}.sbox li{margin:3px 0}.sbox li span{color:var(--mut);float:right;margin-left:8px}
.pbar{margin-top:8px}.pbar button{font:14px system-ui,sans-serif;padding:5px 10px;margin:3px 4px 3px 0;border:1px solid var(--acc);background:#fff;color:var(--acc);border-radius:6px;cursor:pointer}.pbar button:hover{background:var(--acc);color:#fff}.pk{margin-right:6px}
.cloud span{display:inline-block;margin:0 6px 2px 0;color:var(--acc);line-height:1.25}
@media(max-width:820px){.layout{grid-template-columns:1fr}.side{position:static}}\n.cloud .tw{font:inherit;background:none;border:0;padding:0;margin:0 6px 2px 0;color:var(--acc);cursor:pointer;line-height:1.25}.cloud .tw:hover,.cloud .tw.on{text-decoration:underline;font-weight:700}.tpanel{margin-top:10px;padding:8px 10px;background:#fff;border:1px solid var(--line);border-radius:6px}.tpanel ol{padding-left:18px;margin:6px 0 0}.tpanel li{margin:6px 0}.btn{display:inline-block;background:var(--acc);color:#fff;padding:8px 16px;border-radius:6px;text-decoration:none;font:600 15px system-ui,sans-serif;margin-right:8px}"""

def page(path, title, desc, body, ld=None, rel=""):
    nav = [("Research", "research.html"), ("Reading list", "reading-list.html"), ("Foundations", "foundations.html"), ("Method", "method.html")]
    links = "".join('<a href="%s%s">%s</a>' % (rel, h, n) for n, h in nav)
    ldj = '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False) if ld else ""
    out = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{BASE}/{path}">
<link rel="stylesheet" href="{rel}style.css?v={PAP['updated'] or '1'}">{ldj}</head><body>
<header><div class="wrap"><nav><a class="t" href="{rel}index.html">{E(CFG['site_title'])}</a>{links}<a href="{HOME}">Brady D. Lund</a></nav></div></header>
<main class="wrap">{body}</main>
<footer class="wrap">Maintained by <a href="{HOME}">Brady D. Lund</a>, University of North Texas. Reading-list entries are collected automatically from <a href="https://openalex.org">OpenAlex</a> and have not been individually reviewed. Last updated {E(PAP['updated'] or 'not yet')}.</footer></body></html>"""
    open(os.path.join(ROOT, path), "w", encoding="utf-8").write(out)

def authors(p):
    a = ", ".join(p["authors"][:6]);  return a + (" et al." if (len(p["authors"]) > 6 or p.get("more_authors")) else "")

def card(p, pick=False):
    tag = '<span class="tag pre">Preprint</span>' if p["status"] == "preprint" else '<span class="tag">Published</span>'
    link = '<a href="%s">%s</a>' % (E(p["url"]), E(p["title"])) if p["url"] else E(p["title"])
    ven = E(p["venue"]) if p["venue"] else ""
    ft = ""
    if p.get("oa"):
        ft = ' · <a href="%s" rel="noopener">Free full text%s</a>' % (E(p["oa"]), " (PDF)" if p.get("oa_pdf") else "")
    box = f'<input type="checkbox" class="pk" data-id="{E(p["id"])}" aria-label="Add to readings packet"> ' if (pick and p.get("oa")) else ""
    note = ANN.get((p.get("doi") or "").lower(), "")
    note = f"<div>{E(note)}</div>" if note else ""
    return f'<div class="card"><div>{box}{tag}<strong>{link}</strong></div><div class="m">{E(authors(p))} ({p["year"]}). {ven}{ft}</div>{note}</div>'

def own_card(o):
    return (f'<div class="card"><div><span class="tag">Published</span><strong><a href="{E(o["page"])}">{E(o["title"])}</a></strong></div>'
            f'<div class="m">{E(o["venue"])}, {E(o["year"])} · <a href="https://doi.org/{E(o["doi"])}">DOI</a></div><div>{E(o["blurb"])}</div></div>')

def review_card(o):
    return (f'<div class="card"><div><span class="tag pre">Pre-print</span><strong>{E(o["title"])}</strong></div>'
            f'{"<div class=m>" + E(o["venue"]) + "</div>" if o["venue"] else ""}<div>{E(o["blurb"])}</div></div>')


# ---------- sidebar: word cloud, top authors, top journals ----------
STOP = set(CFG.get("cloud_stopwords", []))
def stem(w): return w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w
TWJS = '''<script>
(function(){var D=%s,P=document.getElementById('tw-panel');if(!P)return;var cur=null;
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
document.querySelectorAll('.tw').forEach(function(b){b.addEventListener('click',function(){
var k=b.getAttribute('data-k');document.querySelectorAll('.tw').forEach(function(o){o.setAttribute('aria-expanded','false');o.classList.remove('on')});
if(cur===k){cur=null;P.hidden=true;return}cur=k;b.setAttribute('aria-expanded','true');b.classList.add('on');
var d=D[k];P.textContent='';P.appendChild(el('strong',null,'Top articles with \u201c'+d.w+'\u201d in the title ('+d.n+' total)'));
var ol=el('ol');d.items.forEach(function(i){var li=el('li');if(i.u){var a=el('a',null,i.t);a.href=i.u;a.rel='noopener';li.appendChild(a)}else{li.appendChild(el('span',null,i.t))}
li.appendChild(el('div','m',i.a+' ('+i.y+'). '+(i.v||'')));ol.appendChild(li)});P.appendChild(ol);P.hidden=false})})})();
</script>'''
def sidebar():
    allp = [p for p in papers if p["status"] == "published" and p.get("stype", "journal") == "journal"]
    if not allp: return ""
    terms, forms, idx = Counter(), {}, {}
    for p in allp:
        seen = set()
        for w in re.findall(r"[a-z][a-z\-]{2,}", p["title"].lower()):
            if w in STOP: continue
            k = stem(w)
            if k in STOP or k in seen: continue
            seen.add(k); terms[k] += 1; forms.setdefault(k, Counter())[w] += 1; idx.setdefault(k, []).append(p)
    top = [(k, forms[k].most_common(1)[0][0], n) for k, n in terms.most_common(CFG.get("cloud_n", 40)) if n >= 2]
    cloud, tdata = "", {}
    if top:
        lo, hi = min(n for _, _, n in top), max(n for _, _, n in top)
        for k, w, n in sorted(top, key=lambda x: x[1]):
            size = 0.85 + (1.0 * (n - lo) / (hi - lo) if hi > lo else 0.4)
            cloud += f'<button type="button" class="tw" data-k="{E(k)}" style="font-size:{size:.2f}rem" title="{n} articles; click to see the top ones" aria-expanded="false">{E(w)}</button> '
            tdata[k] = {"w": w, "n": n, "items": [{"t": q["title"], "u": q["url"], "a": authors(q), "y": q["year"], "v": q["venue"]} for q in idx[k][:5]]}
    ac, names = Counter(), {}
    for p in allp:
        ids = p.get("aids") or []
        for i, a in enumerate(p["authors"]):
            k = ids[i] if i < len(ids) and ids[i] else a
            ac[k] += 1; names.setdefault(k, a)
    n_top = CFG.get("sidebar_top_n", 10)
    au = "".join(f"<li>{E(names[k])} <span>{n}</span></li>" for k, n in ac.most_common(n_top) if n >= 2)
    jc, sids = Counter(p["venue"] for p in allp if p["venue"]), {}
    for p in allp:
        if p["venue"] and p.get("sid"): sids.setdefault(p["venue"], p["sid"])
    def vlink(v):
        u = VEN.get(sids.get(v, ""), "")
        if not u and sids.get(v): u = "https://openalex.org/sources/" + sids[v]
        return f'<a href="{E(u)}" rel="noopener">{E(v)}</a>' if u.startswith("http") else E(v)
    jo = "".join(f"<li>{vlink(v)} <span>{n}</span></li>" for v, n in jc.most_common(n_top) if n >= 2)
    out = '<aside class="side">'
    if cloud: out += (f'<div class="sbox"><h3>Common title terms</h3><div class="cloud">{cloud}</div>'
                          '<div id="tw-panel" class="tpanel" aria-live="polite" hidden></div><p class="m">Click a term to see the top journal articles with it in the title.</p></div>' + TWJS % json.dumps(tdata, ensure_ascii=False).replace("</", "<\\/"))
    if au: out += f'<div class="sbox"><h3>Most frequent authors</h3><ol>{au}</ol></div>'
    if jo: out += f'<div class="sbox"><h3>Most frequent journals</h3><ol>{jo}</ol></div>'
    return out + f'<p class="m">Based on the {len(allp)} journal articles in this automatically collected list (preprints and conference papers are not counted), not the whole field. Counts are numbers of articles.</p></aside>'
SIDE = sidebar()
def withside(main): return f'<div class="layout"><div>{main}</div>{SIDE}</div>' if SIDE else main

# ---------- home ----------
newest = sorted([p for p in papers if p["status"] != "other"], key=lambda p: (p["first_seen"], score(p)), reverse=True)[:6]
cl_cards = "".join(f'<div class="card"><h3><a href="reading-list.html#{c["id"]}">{E(c["name"])}</a></h3><div>{E(c["desc"])}</div></div>' for c in CFG["clusters"])
body = f"""<h1>AI and information seeking</h1>
<p class="lede">How people look for, evaluate, and use information when generative AI, chatbots, and conversational search are part of the process, and what that means for libraries, education, and design.</p>
<div class="box"><strong>AI-mediated information seeking</strong> is the term used on this site for information seeking in which an AI system stands between the person and the information: it interprets the question, selects and summarizes sources, and often returns a single synthesized answer. It is a sub-area of information behaviour, as framed by <a href="foundations.html">Wilson</a>, and it differs from conventional search in ways that established models, such as berrypicking, were not built to describe.</div>
<h2>What this site does</h2>
<p>It brings together three things: the <a href="research.html">research of Brady D. Lund and collaborators</a>; a <a href="reading-list.html">reading list of work by others</a> published since 2020, updated automatically every week; and the <a href="foundations.html">foundational models</a> of information behaviour that this work builds on.</p>
<h2>Themes</h2><div class="grid">{cl_cards}</div>
<h2>Our research</h2>{''.join(own_card(o) for o in CFG['own_papers'])}{''.join(review_card(o) for o in CFG.get('in_review', []))}
<h2>Recently added to the reading list</h2><p class="m">Collected automatically; not individually reviewed.</p>{''.join(card(p) for p in newest) or '<p>The first automatic update has not run yet.</p>'}
<p><a href="reading-list.html">See the full reading list</a></p>"""
ld = {"@context": "https://schema.org", "@type": "WebSite", "name": CFG["site_title"], "url": BASE + "/",
      "description": "Research and reading list on AI and information seeking, including AI-mediated information seeking.",
      "author": {"@type": "Person", "name": "Brady D. Lund", "url": HOME}}
page("index.html", "AI and Information Seeking: research and reading list", "Research and an automatically updated reading list on AI and information seeking (AI-mediated information seeking), with the foundational models of information behaviour.", body, ld)

DL = (f'<p><a class="btn" href="{PACKET}">Download annotated reading packet (PDF)</a> '
      '<span class="m">Titles, summaries where available, and links for every item listed here and in the themes.</span></p>') if HAVE_PDF else ""
# ---------- research (own work + synthesis by cluster) ----------
sec = ""
for c in CFG["clusters"] + [CL["other"]]:
    items = [p for p in pub if p["cluster"] == c["id"]][:8]
    if not items and c["id"] == "other": continue
    ins = INS.get(c["id"], "")
    insight = f'<div class="box"><strong>Key insights.</strong> {E(ins)}</div>' if ins else '<p class="m">Synthesis for this theme is being written from the papers below and will appear here after review.</p>'
    sec += f'<h2 id="{c["id"]}">{E(c["name"])}</h2><p>{E(c["desc"])}</p>{insight}' + "".join(card(p) for p in items)
page("research.html", "Research on AI and information seeking", "Research by Brady D. Lund and collaborators on AI and information seeking.",
     f'<h1>Research</h1><p class="lede">Studies by Brady D. Lund and collaborators on how people seek and evaluate information when AI is involved. Related work by others is organized by theme on the <a href="reading-list.html">reading list</a>.</p>{DL}{"".join(own_card(o) for o in CFG["own_papers"])}{"".join(review_card(o) for o in CFG.get("in_review", []))}',
     {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Research on AI and information seeking", "url": BASE + "/research.html"})

# ---------- reading list ----------
PICK = [p for p in pub + pre if p.get("oa")]
PDATA = json.dumps([{k: p.get(k, "") for k in ("id", "title", "authors", "year", "venue", "doi", "oa", "status", "license")} for p in PICK], ensure_ascii=False).replace("</", "<\\/")
packet = f'''<div class="box" id="packet"><strong>Readings packet.</strong> Tick the articles you want (only those with a free full-text version can be selected), then download the packet. It contains citations and direct links to the free full texts, as a printable page or a citation file for Zotero, EndNote, or similar. The articles themselves are not copied, and some links lead to a publisher's page for the open version.
<div class="pbar"><button type="button" id="pk-all">Select all free full text ({len(PICK)})</button> <button type="button" id="pk-none">Clear</button> <span id="pk-n">0 selected</span><br>
<button type="button" id="pk-html">Download packet (.html)</button> <button type="button" id="pk-ris">Download citations (.ris)</button> <button type="button" id="pk-txt">Download links (.txt)</button></div></div>'''
JS = r"""<script>
(function(){var D=%s,M={};D.forEach(function(p){M[p.id]=p});
function sel(){return Array.prototype.slice.call(document.querySelectorAll('.pk:checked')).map(function(c){return M[c.dataset.id]}).filter(Boolean)}
function upd(){document.getElementById('pk-n').textContent=sel().length+' selected'}
function cite(p){var a=(p.authors||[]).slice(0,6).join(', ')+((p.authors||[]).length>6?' et al.':'');return a+' ('+p.year+'). '+p.title+'. '+(p.venue||'')+(p.doi?' https://doi.org/'+p.doi:'')}
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
function save(name,type,text){var a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:type+';charset=utf-8'}));a.download=name;document.body.appendChild(a);a.click();a.remove()}
function need(){var s=sel();if(!s.length){alert('Tick at least one article first.');}return s}
document.addEventListener('change',function(e){if(e.target.classList.contains('pk'))upd()});
document.getElementById('pk-all').onclick=function(){document.querySelectorAll('.pk').forEach(function(c){c.checked=true});upd()};
document.getElementById('pk-none').onclick=function(){document.querySelectorAll('.pk').forEach(function(c){c.checked=false});upd()};
document.getElementById('pk-html').onclick=function(){var s=need();if(!s.length)return;var h='<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Readings packet</title><body style="font:16px/1.6 Georgia,serif;max-width:760px;margin:30px auto;padding:0 16px"><h1>Readings packet: AI and information seeking</h1><p>Compiled '+new Date().toISOString().slice(0,10)+' from %s. Links lead to free full-text versions.</p><ol>';s.forEach(function(p){h+='<li style="margin:12px 0">'+esc(cite(p))+(p.status==='preprint'?' [preprint]':'')+'<br><a href="'+esc(p.oa)+'">Free full text</a>'+(p.license?' ('+esc(p.license)+')':'')+'</li>'});save('readings-packet.html','text/html',h+'</ol></body></html>')};
document.getElementById('pk-ris').onclick=function(){var s=need();if(!s.length)return;var r='';s.forEach(function(p){r+='TY  - '+(p.status==='preprint'?'UNPB':'JOUR')+'\r\n';(p.authors||[]).forEach(function(a){r+='AU  - '+a+'\r\n'});r+='TI  - '+p.title+'\r\nPY  - '+p.year+'\r\n'+(p.venue?'JO  - '+p.venue+'\r\n':'')+(p.doi?'DO  - '+p.doi+'\r\n':'')+'UR  - '+p.oa+'\r\nER  - \r\n\r\n'});save('readings-packet.ris','application/x-research-info-systems',r)};
document.getElementById('pk-txt').onclick=function(){var s=need();if(!s.length)return;save('readings-packet-links.txt','text/plain',s.map(function(p){return cite(p)+'\n'+p.oa}).join('\n\n'))};
})();
</script>""" % (PDATA, BASE + "/reading-list.html")
sec = ""
for c in CFG["clusters"] + [CL["other"]]:
    items = [p for p in pub if p["cluster"] == c["id"]][:8]
    if not items and c["id"] == "other": continue
    sections.append((c, INS.get(c["id"], ""), items))
    ins = INS.get(c["id"], "")
    insight = f'<div class="box"><strong>Key insights.</strong> {E(ins)}</div>' if ins else '<p class="m">Synthesis for this theme is being written from the papers below and will appear here after review.</p>'
    sec += f'<h3 id="{c["id"]}">{E(c["name"])}</h3><p>{E(c["desc"])}</p>{insight}' + "".join(card(p) for p in items)
rl = f'<h1>Reading list</h1><div class="box">Collected automatically each week from OpenAlex: work published since {CFG["from_date"][:4]} on AI and information seeking, including work that cites the seed papers. Published articles are listed first; preprints are separate. Entries have not been individually reviewed. {len(pub)} published, {len(pre)} preprints shown.</div>'
rl += packet + '<h2>Themes</h2><p class="m">Highest-ranked published papers in each theme.</p>' + DL + sec
rl += '<h2>All published articles and conference papers</h2>' + ("".join(card(p, True) for p in pub) or "<p>No entries yet.</p>")
rl += "<h2>Preprints</h2>" + ("".join(card(p, True) for p in pre) or "<p>No entries yet.</p>") + JS
page("reading-list.html", "Reading list: AI and information seeking", "Automatically updated reading list of published articles and preprints on AI and information seeking since 2020.", withside(rl),
     {"@context": "https://schema.org", "@type": "ItemList", "name": "AI and information seeking reading list", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": p["title"], "url": p["url"]} for i, p in enumerate(pub[:50]) if p["url"]]})

# ---------- foundations ----------
fl = ""
for f in CFG["foundations"]:
    doi = ' · <a href="https://doi.org/%s">DOI</a>' % E(f["doi"]) if f.get("doi") else ' · <a href="https://scholar.google.com/scholar?q=%s">Find on Google Scholar</a>' % E(f["title"].replace(" ", "+"))
    fl += f'<li><strong>{E(f["model"])}</strong><br>{E(f["authors"])} ({f["year"]}). {E(f["title"])}. <em>{E(f["venue"])}</em>{doi}<br>{E(f["note"])}</li>'
page("foundations.html", "Foundations: models of information behaviour", "Foundational models of information behaviour behind research on AI and information seeking: Wilson, Kuhlthau, Bates, Dervin, sensemaking, and others.",
     f'<h1>Foundations</h1><p class="lede">Research on AI-mediated information seeking builds on, and sometimes tests the limits of, these models.</p><ol class="f">{fl}</ol>')

# ---------- method ----------
page("method.html", "Method: how the reading list is built", "How the AI and information seeking reading list is collected, filtered, and ranked.",
     f"""<h1>Method</h1><p>Each week a script queries <a href="https://openalex.org">OpenAlex</a> and rebuilds this site. Two channels feed the list.</p>
<ol><li><strong>Citing the seed papers.</strong> Works that cite any of {len(CFG['seeds'])} seed papers on AI and information seeking.</li>
<li><strong>Keyword search.</strong> Titles and abstracts that combine an information-seeking term ({E(', '.join(CFG['activity_terms'][:5]))}, and others) with an AI term ({E(', '.join(t.replace('*','') for t in CFG['tech_terms'][:5]))}, and others).</li></ol>
<p>Only English-language works published since {CFG['from_date'][:4]} with an abstract are kept; retracted works and titles that match engineering topics outside this field (such as retrieval-augmented generation) are removed. Ranking favors published articles over preprints, then works that cite the seeds, then citation count and recency. Only titles, authors, venues, and links are stored.</p>
<p>The list is automatic and can include off-topic items. Corrections are made through exclusion and pin lists in the repository.</p>""")


# ---------- downloadable annotated reading packet (PDF) ----------
def make_packet():
    import unicodedata
    from xml.sax.saxutils import escape as X
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether
    today = PAP["updated"] or datetime.date.today().isoformat()
    font, bold = "Helvetica", "Helvetica-Bold"
    fix = lambda t: unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        for d in ("/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/dejavu/"):
            if os.path.exists(d + "DejaVuSans.ttf"):
                pdfmetrics.registerFont(TTFont("DV", d + "DejaVuSans.ttf")); pdfmetrics.registerFont(TTFont("DVB", d + "DejaVuSans-Bold.ttf"))
                pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB"); font, bold, fix = "DV", "DVB", (lambda t: t); break
    except Exception:
        pass
    ss = getSampleStyleSheet()
    H1 = ParagraphStyle("h1", parent=ss["Title"], fontName=bold, fontSize=20, leading=24, alignment=0)
    H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName=bold, fontSize=14, spaceBefore=16, spaceAfter=4)
    B = ParagraphStyle("b", parent=ss["BodyText"], fontName=font, fontSize=10, leading=13.5)
    M = ParagraphStyle("m", parent=B, textColor="#555555", fontSize=9)
    T = ParagraphStyle("t", parent=B, fontName=bold, spaceBefore=8)
    def para(t, st): return Paragraph(fix(t), st)
    def link(u): return '<a href="%s" color="#0b5d8a">%s</a>' % (X(u, {'"': "&quot;"}), X(u))
    story = [para("Annotated reading packet: AI and information seeking", H1),
             para("Compiled from %s on %s." % (BASE, today), M),
             para("Items by the site author are described by the author. Other items were collected automatically from OpenAlex and were not individually reviewed; a summary appears only where one has been written. Published papers are listed before preprints.", M), Spacer(1, 8),
             para("Research by Brady D. Lund and collaborators", H2)]
    for o in CFG["own_papers"]:
        story.append(KeepTogether([para(X(o["title"]), T), para("%s, %s" % (X(o["venue"]), X(o["year"])), M), para(X(o["blurb"]), B),
            para("Paper: " + link("https://doi.org/" + o["doi"]) + "<br/>Page: " + link(o["page"]), M)]))
    for o in CFG.get("in_review", []):
        story.append(KeepTogether([para(X(o["title"]), T), para("Pre-print", M), para(X(o["blurb"]), B)]))
    for c, ins, items in sections:
        if not items: continue
        story.append(para(X(c["name"]), H2)); story.append(para(X(c["desc"]), B))
        if ins: story.append(para("<b>Key insights.</b> " + X(ins), B))
        for p in items:
            bits = [para(X(p["title"]), T), para("%s (%s). %s%s" % (X(authors(p)), p["year"], X(p["venue"]), " [preprint]" if p["status"] == "preprint" else ""), M)]
            note = ANN.get((p.get("doi") or "").lower())
            if note: bits.append(para(X(note), B))
            if p["url"]: bits.append(para(link(p["url"]), M))
            story.append(KeepTogether(bits))
    SimpleDocTemplate(os.path.join(ROOT, PACKET), pagesize=letter, leftMargin=inch, rightMargin=inch, topMargin=0.9 * inch, bottomMargin=0.9 * inch,
                      title="Annotated reading packet: AI and information seeking", author="Brady D. Lund").build(story)

if HAVE_PDF:
    make_packet()
open(os.path.join(ROOT, "style.css"), "w").write(CSS)
open(os.path.join(ROOT, ".nojekyll"), "w").write("")
open(os.path.join(ROOT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
today = PAP["updated"] or datetime.date.today().isoformat()
urls = ["", "research.html", "reading-list.html", "foundations.html", "method.html"]
open(os.path.join(ROOT, "sitemap.xml"), "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{BASE}/{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
print("Built:", len(pub), "published,", len(pre), "preprints")
