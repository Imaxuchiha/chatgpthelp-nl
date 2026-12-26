"""Statische sitegenerator: content/*.json → dist/. Geen dependencies buiten Pillow (beelden).
Mobile-first, één CSS-bestand, JSON-LD, RSS, sitemap + news-sitemap, AI-label op elk artikel
(EU AI Act art. 50), bronnen onder elk artikel."""
from __future__ import annotations

import html
import json
import re
import shutil
from datetime import datetime, timedelta

from . import images
from .config import (ASSETS, CATEGORIES, CLEANUP_SITEMAP_UNTIL, DAILY_NOINDEX_SINCE, DAILY_PAGES_INDEX, DIST, HUB_MATCH,
                     NEWS_ENABLED, SITE)
from .editorial import load_articles, load_memes, load_prompts
from .fetch import jaccard, tokens

PER_PAGE = 36  # rubriekpagina's pagineren, anders groeit /nieuws/ met ~9 kaarten per dag onbeperkt door
HUB_RE = {slug: re.compile(rx, re.I) for slug, rx in HUB_MATCH.items()}
# Rubrieken met minstens één vindbaar artikel; build() vult dit. Een lege rubriek hoort niet in het menu
# ("Nog geen artikelen, kom morgen terug" klopt niet meer nu er geen dagelijks nieuws is).
ACTIVE_CATS: list[str] = list(CATEGORIES)


def in_rubric(a: dict, slug: str) -> bool:
    if a["category"] == slug:
        return True
    rx = HUB_RE.get(slug)
    return bool(rx and rx.search(" ".join([a["title"], a.get("meta", ""), a.get("keyword", "")] + a.get("tags", []))))


def related(a: dict, all_arts: list[dict], n: int = 4) -> list[dict]:
    """Interne links op inhoud: meeste overlap in titel + tags, liefst niet ouder dan de laatste 300 stukken."""
    me = tokens(" ".join([a["title"]] + a.get("tags", [])))
    scored = [(jaccard(me, tokens(" ".join([x["title"]] + x.get("tags", [])))), x) for x in all_arts[:300] if x["slug"] != a["slug"]]
    best = [x for s, x in sorted(scored, key=lambda sx: -sx[0]) if s > 0.05][:n]
    fill = [x for x in all_arts if x["category"] == a["category"] and x["slug"] != a["slug"] and x not in best]
    return (best + fill)[:n]


MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"]
E = html.escape


def nl_date(iso: str) -> str:
    d = datetime.fromisoformat(iso[:10])
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def rfc822(iso: str) -> str:
    d = datetime.fromisoformat(iso)
    return d.strftime("%a, %d %b %Y %H:%M:%S +0200")


def inline(text: str) -> str:
    t = E(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\w)\*(.+?)\*(?!\w)", r"<em>\1</em>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return t


def prose(body: str) -> str:
    out = []
    for block in re.split(r"\n\s*\n", (body or "").strip()):
        lines = [ln.rstrip() for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        if all(re.match(r"^\s*[-•*]\s+", ln) for ln in lines):
            out.append("<ul>" + "".join(f"<li>{inline(re.sub(r'^\s*[-•*]\s+', '', ln))}</li>" for ln in lines) + "</ul>")
        elif all(re.match(r"^\s*\d+[.)]\s+", ln) for ln in lines):
            out.append("<ol>" + "".join(f"<li>{inline(re.sub(r'^\s*\d+[.)]\s+', '', ln))}</li>" for ln in lines) + "</ol>")
        elif lines[0].startswith(">"):
            out.append("<blockquote>" + inline(" ".join(ln.lstrip("> ") for ln in lines)) + "</blockquote>")
        elif lines[0].startswith("### "):
            out.append(f"<h3>{inline(lines[0][4:])}</h3>" + (f"<p>{inline(' '.join(lines[1:]))}</p>" if len(lines) > 1 else ""))
        else:
            out.append(f"<p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)


def words(art: dict) -> int:
    t = " ".join([art.get("intro", "")] + [s.get("body", "") for s in art.get("sections", [])])
    return len(re.findall(r"\w+", t))


def page(title: str, desc: str, path: str, body: str, og: str = "/img/og-default.png", ldjson: list | None = None,
         kind: str = "website", extra_head: str = "", nav_on: str = "", noindex: bool = False) -> str:
    url = SITE["url"] + path
    ld = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ldjson or []))
    brand = f" | {SITE['name']}"
    full_title = title if SITE["name"] in title or len(title) + len(brand) > 62 else title + brand
    measure = ""
    if SITE.get("ga4"):
        measure = f"""<!-- GA4 met first-party analytics-cookies, zonder banner. Advertentie-opslag en -signalen staan uit. -->
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}
gtag('consent','default',{{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',analytics_storage:'granted',functionality_storage:'granted',personalization_storage:'denied',security_storage:'granted'}});
gtag('set','allow_google_signals',false);gtag('set','allow_ad_personalization_signals',false);</script>
<script async src="https://www.googletagmanager.com/gtag/js?id={SITE['ga4']}"></script>
<script>gtag('js',new Date());gtag('config','{SITE['ga4']}',{{anonymize_ip:true}});</script>"""
    nav = "".join(
        f'<a href="/{slug}/"{" class=on" if nav_on == slug else ""}>{E(CATEGORIES[slug][0])}</a>' for slug in ACTIVE_CATS
    ) + f'<a href="/prompts/"{" class=on" if nav_on == "prompts" else ""}>Prompts</a><a href="/memes/"{" class=on" if nav_on == "memes" else ""}>Memes</a>'
    return f"""<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{measure}
<title>{E(full_title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">{'<meta name="robots" content="noindex,follow">' if noindex else ''}
<meta property="og:type" content="{kind}"><meta property="og:site_name" content="{E(SITE['name'])}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE['url']}{og}"><meta property="og:locale" content="nl_NL">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/img/favicon.png" type="image/png"><link rel="apple-touch-icon" href="/img/logo.png">
<link rel="alternate" type="application/rss+xml" title="{E(SITE['name'])}" href="/feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Inter:wght@400;500;600&display=swap">
<link rel="stylesheet" href="/style.css?v=5">
{ld}{extra_head}
</head>
<body>
<div class="wrap">
<header class="topbar"><a class="logo" href="/"><i></i>ChatGPT<span style="color:var(--accent)">Help</span><small>.nl</small></a><span class="meta">Uitleg in gewoon Nederlands</span></header>
<nav class="main" aria-label="Rubrieken"><a href="/"{" class=on" if nav_on == "home" else ""}>Voorpagina</a>{nav}</nav>
<main>
{body}
</main>
<footer>
<div class="cols">
<div><strong>{E(SITE['name'])}</strong><br>{E(SITE['tagline'])}<br><br>Deze site wordt volledig door AI gemaakt en gepubliceerd, zonder menselijke eindredactie. Onder elk nieuwsartikel staan de bronnen. <a href="/over/">Hoe dat werkt</a>.</div>
<div><strong>Rubrieken</strong><br>{" · ".join(f'<a href="/{s}/">{E(CATEGORIES[s][0])}</a>' for s in ACTIVE_CATS)}<br><a href="/prompts/">Prompt van de dag</a> · <a href="/memes/">Meme van de dag</a></div>
<div><strong>Over</strong><br><a href="/over/">Over deze site</a> · <a href="/privacy/">Privacy</a> · <a href="/feed.xml">RSS</a> · <a href="{SITE['bluesky']}" rel="me noopener" target="_blank">Bluesky</a> · <a href="{SITE['training']['url']}" rel="noopener" target="_blank">{E(SITE['training']['label'])}</a><br><br>Niet verbonden aan OpenAI of een andere AI-aanbieder. Uitgegeven door <a href="{SITE['publisher']['url']}" rel="noopener" target="_blank">{E(SITE['publisher']['name'])}</a>, KvK {SITE['publisher']['kvk']}. ChatGPT is een merk van OpenAI.<br>© {datetime.now().year} {E(SITE['domain'])}</div>
</div>
</footer>
</div>
</body>
</html>"""


def card(a: dict, big=False, kop="h3") -> str:
    # kop: het niveau volgt de plek op de pagina. Onder een h2 een h3; direct onder de h1 (overzichtspagina's)
    # een h2. Een h1 gevolgd door een h3 slaat een niveau over; de tagpoort (seo_tags.py) keurt dat af.
    return (f'<a class="card" href="{a["path"]}"><img src="{a["og"]}" alt="" loading="lazy" width="1200" height="630">'
            f'<div class="b"><span class="kicker">{E(CATEGORIES[a["category"]][0])}</span><{kop}>{E(a["title"])}</{kop}>'
            f'<p>{E(a["meta"])}</p><div class="meta" style="margin-top:8px">{nl_date(a["published"])}</div></div></a>')


def sponsor() -> str:
    s = SITE["sponsor"]
    return (f'<aside class="sponsor"><strong>{E(s["label"])}.</strong> {E(s["text"])} '
            f'<a href="{s["url"]}" rel="sponsored noopener" target="_blank">{E(s["cta"])} →</a><small>Advertentie van de uitgever van deze site.</small></aside>')


KIND_LABEL = {"column": "Column", "practice": "Uit de praktijk", "review": "Review"}


def author_box() -> str:
    return ('<aside class="author"><div class="av">M</div><div><strong>Maxim</strong> · oprichter van Adsvantage, performance-marketeer<br>'
            '<span>Bouwt zijn eigen AI-agents, beheert Google Ads- en Shopify-accounts en test alles eerst in de praktijk. '
            '<a href="/maxim/">Meer over Maxim</a></span></div></aside>')


def ai_label(a: dict) -> str:
    """Kleine transparantieregel helemaal onderaan het artikel (EU AI Act art. 50)."""
    if a.get("kind") in KIND_LABEL:
        return '<p class="ai-note">Tekst en beeld gemaakt met AI in de stem van Maxim. <a href="/maxim/">Hoe dat werkt</a>.</p>'
    if a.get("take"):
        return '<p class="ai-note">Tekst en beeld gemaakt met AI op basis van de genoemde bronnen, de take in de stem van Maxim. <a href="/over/">Hoe dat werkt</a>.</p>'
    if not a.get("sources"):  # uitleg heeft geen bronnenlijst; dan ook niet naar "genoemde bronnen" verwijzen
        return '<p class="ai-note">Tekst en beeld gemaakt met AI. <a href="/over/">Hoe dat werkt</a>.</p>'
    return '<p class="ai-note">Tekst en beeld gemaakt met AI op basis van de genoemde bronnen. <a href="/over/">Hoe dat werkt</a>.</p>'


def article_page(a: dict, all_arts: list[dict]) -> str:
    cat_name = CATEGORIES[a["category"]][0]
    secs = "".join(f'<h2>{E(s.get("heading", ""))}</h2>{prose(s.get("body", ""))}' for s in a.get("sections", []))
    take = "".join(f"<li>{inline(t)}</li>" for t in a.get("takeaways", []))
    nl_head = "Wat moet je hiermee?" if a.get("kind") in KIND_LABEL else "Wat betekent dit voor Nederland?"
    nl = f'<div class="nl"><h3>{nl_head}</h3>{prose(a["nl_angle"])}</div>' if a.get("nl_angle") else ""
    take_box = (f'<div class="take"><div class="av">M</div><div><strong>Maxims take</strong><p>{inline(a["take"])}</p>'
            f'</div></div>') if a.get("take") else ""
    is_persona = a.get("kind") in KIND_LABEL
    faqs, seen_q = [], set()
    for f in a.get("faq", []):
        key = re.sub(r"\W+", " ", (f.get("q") or "").lower()).strip()
        if key and key not in seen_q:
            seen_q.add(key)
            faqs.append(f)
    faq = "".join(f'<details><summary>{E(f["q"])}</summary><p>{inline(f["a"])}</p></details>' for f in faqs)
    srcs = "".join(f'<li>{E(s["name"])}: <a href="{E(s["url"])}" rel="nofollow noopener" target="_blank">{E(s["title"])}</a></li>' for s in a.get("sources", []))
    tags = "".join(f'<a href="/{a["category"]}/">{E(t)}</a>' for t in a.get("tags", [])[:6])
    more = "".join(f'<a href="{x["path"]}">{E(x["title"])}</a>' for x in related(a, all_arts))
    rt = max(1, round(words(a) / 220))
    ld = [{
        "@context": "https://schema.org", "@type": "NewsArticle" if a.get("kind") != "evergreen" else "Article",
        "headline": a["title"], "description": a["meta"], "datePublished": a["published"] + ":00+02:00",
        "dateModified": (a["seo_updated"] + "T09:00:00+02:00") if a.get("seo_updated") else a["published"] + ":00+02:00", "inLanguage": "nl",
        "image": [SITE["url"] + a["og"]], "mainEntityOfPage": SITE["url"] + a["path"],
        "author": ({"@type": "Person", "name": "Maxim", "url": SITE["url"] + "/maxim/"} if a.get("kind") in KIND_LABEL
                   else {"@type": "Organization", "name": SITE["name"] + " (AI-redactie)", "url": SITE["url"] + "/over/"}),
        "publisher": {"@type": "Organization", "name": SITE["name"], "logo": {"@type": "ImageObject", "url": SITE["url"] + "/img/logo.png"}},
        "isBasedOn": [s["url"] for s in a.get("sources", [])][:5],
        "keywords": ", ".join(a.get("tags", [])),
    }, {
        "@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Voorpagina", "item": SITE["url"] + "/"},
            {"@type": "ListItem", "position": 2, "name": cat_name, "item": SITE["url"] + f"/{a['category']}/"},
            {"@type": "ListItem", "position": 3, "name": a["title"]}]}]
    if faqs:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]})
    body = f"""<article class="post">
<span class="kicker"><a href="/{a['category']}/" style="text-decoration:none">{E(KIND_LABEL.get(a.get('kind'), cat_name))}</a></span>
<h1>{E(a['title'])}</h1>
<div class="meta">{'Door Maxim · ' if is_persona else ''}{nl_date(a['published'])} · {rt} min lezen</div>
<img class="og" src="{a['og']}" alt="" width="1200" height="630">
<p class="intro">{inline(a.get('intro', ''))}</p>
<div class="takeaways"><h2>In het kort</h2><ul>{take}</ul></div>
{secs}
{nl}
{take_box}
{author_box() if is_persona else ''}
{f'<section class="faq"><h2>Veelgestelde vragen</h2>{faq}</section>' if faq else ''}
{sponsor()}
<div class="tags">{tags}</div>
{f'<div class="sources"><strong>Bronnen</strong><ul>{srcs}</ul></div>' if srcs else ''}
{f'<section class="block"><h2>Lees ook</h2><div class="more">{more}</div></section>' if more else ''}
{ai_label(a)}
</article>"""
    return page(a.get("seo_title") or a["title"], a["meta"], a["path"], body, a["og"], ld, kind="article", nav_on=a["category"],
                noindex=bool(a.get("noindex")))


def home(arts: list[dict], memes: list[dict], prompts: list[dict]) -> str:
    # Met nieuws: het laatste nieuws bovenaan. Zonder nieuws (kleine site): het nieuwste stuk, wat het ook is.
    news = ([a for a in arts if a.get("kind") != "evergreen"] or arts) if NEWS_ENABLED else arts
    lead = news[0] if news else None
    side = news[1:4]
    shown = {a["slug"] for a in ([lead] if lead else []) + side}
    rest = [a for a in arts if a["slug"] not in shown][:12]
    shown |= {a["slug"] for a in rest}  # elk stuk één keer op de voorpagina; de tagpoort telde dezelfde kop tot 4x
    h1 = "AI-nieuws en ChatGPT-uitleg in het Nederlands" if NEWS_ENABLED else "ChatGPT-uitleg in het Nederlands"
    body = f'<h1 class="home-h1">{h1}</h1><p class="home-indep">Uitleg van Adsvantage, niet verbonden aan OpenAI.</p>'
    if lead:
        body += f"""<section class="hero">
<a class="lead" href="{lead['path']}"><span class="blob" style="width:420px;height:420px;background:var(--violet);right:-120px;top:-160px"></span><span class="blob" style="width:300px;height:300px;background:var(--accent);left:-90px;bottom:-140px"></span>
<span class="kicker">{E(CATEGORIES[lead['category']][0])} · {nl_date(lead['published'])}</span><h2>{E(lead['title'])}</h2><p>{E(lead['meta'])}</p></a>
<div class="side">{"".join(f'<a class="item" href="{s["path"]}"><span class="kicker">{E(CATEGORIES[s["category"]][0])}</span><h3>{E(s["title"])}</h3><span>{nl_date(s["published"])}</span></a>' for s in side)}</div>
</section>"""
    day = ""
    if memes or prompts:
        m = memes[0] if memes else None
        p = prompts[0] if prompts else None
        day = '<section class="block"><div class="sec-head"><h2>Vandaag</h2></div><div class="dayrow">'
        if m:
            day += f'<a class="memebox" href="/memes/{m["date"]}/"><img src="{m["img"]}" alt="{E(m.get("alt", "AI-meme van de dag"))}" width="1080" height="1080"></a>'
        if p:
            day += prompt_box(p, link=True)
        day += "</div></section>"
    body += day
    if rest:
        body += f'<section class="block"><div class="sec-head"><h2>Laatste artikelen</h2><a href="/feed.xml">RSS</a></div><div class="grid">{"".join(card(a) for a in rest)}</div></section>'
    body += sponsor()
    for slug, (name, desc) in CATEGORIES.items():
        cat = [a for a in arts if in_rubric(a, slug) and a["slug"] not in shown][:4]
        shown |= {a["slug"] for a in cat}
        if cat:
            body += f'<section class="block"><div class="sec-head"><h2>{E(name)}</h2><a href="/{slug}/">Alles in {E(name)} →</a></div><div class="grid">{"".join(card(a) for a in cat)}</div></section>'
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": SITE["url"], "inLanguage": "nl",
           "description": SITE["description"]},
          {"@context": "https://schema.org", "@type": "Organization", "name": SITE["name"], "url": SITE["url"],
           "logo": SITE["url"] + "/img/logo.png", "email": SITE["email"]}]
    if NEWS_ENABLED:
        title, desc = (f"AI-nieuws en ChatGPT-uitleg in het Nederlands | {SITE['name']}",
                       "Dagelijks AI-nieuws in het Nederlands: ChatGPT, OpenAI, Gemini en Claude uitgelegd, plus gratis prompts, tools en wat AI betekent voor Nederland.")
    else:
        title, desc = (f"ChatGPT-uitleg in het Nederlands: zo werkt het | {SITE['name']}",
                       "Heldere Nederlandse uitleg over ChatGPT: abonnementen, storingen, prompts schrijven en slim gebruik op je werk. Elke dag een nieuwe prompt om te kopiëren.")
    return page(title, desc, "/", body, ldjson=ld, nav_on="home")


def prompt_box(p: dict, link=False, kop="h3") -> str:
    title = f'<a href="{p["path"]}" style="color:inherit;text-decoration:none">{E(p["title"])}</a>' if link else E(p["title"])
    return (f'<div class="promptbox"><span class="kicker">Prompt van de dag · {nl_date(p["date"])}</span><{kop}>{title}</{kop}>'
            f'<p style="color:#c9c8c0">{E(p.get("situation", ""))}</p><pre id="p-{p["date"]}">{E(p["prompt"])}</pre>'
            f'<button class="copy" data-for="p-{p["date"]}" onclick="navigator.clipboard.writeText(document.getElementById(this.dataset.for).innerText).then(()=>{{this.textContent=\'Gekopieerd ✓\'}})">Kopieer prompt</button>'
            f'<p class="tip" style="margin-top:12px">Tip: {E(p.get("tip", ""))}</p></div>')


# rubriek → (H1, title-tag, meta description)
CAT_SEO = {
    "nieuws": ("AI-nieuws: de meest opgezochte stukken", "AI-nieuws over ChatGPT: de meest opgezochte stukken",
               "De AI-nieuwsstukken van ChatGPT Help die het vaakst via Google zijn opgezocht: ChatGPT, Claude en Gemini, met wat het betekent voor Nederland."),
    "chatgpt": ("ChatGPT: uitleg en updates", "ChatGPT uitleg: functies, abonnementen en updates",
                "Alles over ChatGPT in het Nederlands: nieuwe functies, modellen, prijzen van Plus en Pro en wat je er in Nederland mee kunt."),
    "tools": ("AI-tools uitgelegd en vergeleken", "AI-tools vergelijken: Claude, Gemini, Copilot en meer",
              "Welke AI-tool past bij jou? Claude, Gemini, Copilot, Midjourney en andere AI-tools uitgelegd en vergeleken, in het Nederlands."),
    "uitleg": ("AI en ChatGPT uitgelegd", "ChatGPT uitleg: zo gebruik je AI, stap voor stap",
               "Heldere Nederlandse uitleg over ChatGPT en AI: hoe het werkt, hoe je betere prompts schrijft en hoe je AI slim inzet op werk en thuis."),
    "bedrijven": ("AI voor bedrijven", "AI voor bedrijven: toepassingen en nieuws voor het mkb",
                  "Hoe Nederlandse bedrijven AI inzetten: praktijkvoorbeelden, kosten, risico's en nieuws over AI op de werkvloer voor ondernemers en het mkb."),
    "beleid": ("AI-wetgeving en beleid", "AI-wetgeving: EU AI Act, privacy en toezicht",
               "Nieuws en uitleg over AI-wetgeving: de EU AI Act, privacy (AVG), toezicht door de AP en wat de regels betekenen voor Nederland."),
    "mening": ("Columns over AI, Google Ads en Shopify", "Columns over AI in marketing, Google Ads en Shopify",
               "Columns, praktijkverhalen en reviews over AI in marketing: wat werkt echt in Google Ads, Shopify en AI-tools, met cijfers uit de praktijk."),
}


def listing(title: str, desc: str, path: str, arts: list[dict], nav_on: str, pg: int = 1, pages: int = 1) -> str:
    """Rubriekpagina. Lege rubriek = noindex (dunne pagina) en niet in de sitemap; vanaf pagina 2 eigen URL
    /<rubriek>/pagina/N/ met eigen canonical, zodat oudere artikelen via gewone links vindbaar blijven."""
    h1, seo_title, seo_desc = CAT_SEO.get(nav_on, (title, title, desc))
    if pg > 1:
        h1, seo_title, seo_desc = f"{h1} (pagina {pg})", f"{seo_title} | pagina {pg}", f"Pagina {pg}: {seo_desc}"[:158]
    body = f'<section class="block"><h1>{E(h1)}</h1><p class="meta" style="max-width:640px">{E(desc)}</p><div class="grid" style="margin-top:22px">{"".join(card(a, kop="h2") for a in arts)}</div></section>'
    if not arts:
        body += "<p>Nog geen artikelen in deze rubriek.</p>"
    if pages > 1:
        base = f"/{nav_on}/"
        link = lambda n: base if n == 1 else f"{base}pagina/{n}/"  # noqa: E731
        nums = "".join(f'<a href="{link(n)}"{" class=on" if n == pg else ""}>{n}</a>' for n in range(1, pages + 1))
        prev = f'<a href="{link(pg - 1)}" rel="prev">← Nieuwer</a>' if pg > 1 else ""
        nxt = f'<a href="{link(pg + 1)}" rel="next">Ouder →</a>' if pg < pages else ""
        body += f'<nav class="pager" aria-label="Paginering">{prev}{nums}{nxt}</nav>'
    return page(seo_title, seo_desc, path, body, nav_on=nav_on, noindex=not arts)


def memes_page(memes: list[dict]) -> str:
    items = "".join(f'<a class="memebox" href="/memes/{m["date"]}/"><img src="{m["img"]}" alt="{E(m.get("alt", ""))}" loading="lazy" width="1080" height="1080"></a>' for m in memes)
    body = f'<section class="block"><h1>AI-memes over ChatGPT en AI</h1><p class="meta" style="max-width:640px">Elke ochtend een nieuwe. Herkenbaar voor iedereen die met ChatGPT werkt. Delen mag, met bronvermelding.</p><div class="grid" style="margin-top:22px">{items}</div></section>'
    return page("AI-memes: elke dag een nieuwe ChatGPT-meme", "Grappige AI- en ChatGPT-memes in het Nederlands, elke dag een nieuwe. Herkenbaar voor iedereen die met AI werkt. Delen mag.", "/memes/", body, nav_on="memes")


def meme_page(m: dict, memes: list[dict]) -> str:
    others = [x for x in memes if x["date"] != m["date"]][:6]
    body = (f'<article class="post"><span class="kicker">AI-meme van de dag</span><h1>{E(m["top"])} — {E(m["bottom"])}</h1>'
            f'<div class="meta">{nl_date(m["date"])}</div><div class="memebox" style="margin:18px 0"><img src="{m["img"]}" alt="{E(m.get("alt", ""))}" width="1080" height="1080"></div>'
            f'<p class="meta">Deel de link of sla de afbeelding op. {" ".join("#" + E(h.strip("#")) for h in m.get("hashtags", []))}</p>'
            + (f'<h2>English version</h2><div class="memebox" style="margin:18px 0;max-width:540px"><img src="{m["img_en"]}" alt="{E(m.get("alt_en", ""))}" width="1080" height="1080"></div>' if m.get("top_en") else "")
            + f'<div class="grid">{"".join(f"<a class=memebox href=/memes/{x['date']}/><img src={x['img']} alt=\"\" loading=lazy width=1080 height=1080></a>" for x in others)}</div></article>')
    return page(f"AI-meme: {m['top']}"[:58], (f"AI-meme van {nl_date(m['date'])}: {m['top']} {m['bottom']}. " + (m.get("alt") or ""))[:155].rsplit(" ", 1)[0], f"/memes/{m['date']}/", body, m["img"], nav_on="memes", noindex=not DAILY_PAGES_INDEX)


def prompts_page(prompts: list[dict]) -> str:
    items = "".join(f'<a href="{p["path"]}"><img src="/img/prompts/{p["date"]}.png" alt="" loading="lazy" width="1200" height="630"><div><strong>{E(p["title"])}</strong><br><span>{E(p.get("situation", ""))}</span><div class="d">{nl_date(p["date"])}</div></div></a>' for p in prompts)
    body = f'<section class="block"><h1>ChatGPT-prompts: elke dag een nieuwe</h1><p class="meta" style="max-width:640px">Elke dag één ChatGPT-prompt die je direct kunt gebruiken. Kopiëren, invullen, klaar.</p><div class="list" style="margin-top:22px">{items}</div></section>'
    return page("ChatGPT-prompts in het Nederlands (elke dag nieuw)", "Gratis Nederlandse ChatGPT-prompts om direct te kopiëren: elke dag een nieuwe prompt voor werk, studie en thuis, met uitleg en tip.", "/prompts/", body, nav_on="prompts")


def prompt_page(p: dict, prompts: list[dict]) -> str:
    others = [x for x in prompts if x["date"] != p["date"]][:6]
    body = (f'<article class="post"><span class="kicker">Prompt van de dag</span><h1>{E(p["title"])}</h1><div class="meta">{nl_date(p["date"])}</div>'
            f'{prompt_box(p, kop="h2")}'
            f'<section class="block"><h2>Meer prompts</h2><div class="more">{"".join(f"<a href={x['path']}>{E(x['title'])}</a>" for x in others)}</div></section></article>')
    return page(f"ChatGPT-prompt: {p['title']}", (f"ChatGPT-prompt om te kopiëren: {p['title']}. " + p.get("situation", ""))[:155].rsplit(" ", 1)[0], p["path"], body, f"/img/prompts/{p['date']}.png", nav_on="prompts", noindex=not DAILY_PAGES_INDEX)


def about() -> str:
    body = f"""<article class="post prose"><h1>Over {E(SITE['name'])}</h1>
<p class="intro">{E(SITE['name'])} is een Nederlandse uitlegsite over ChatGPT en andere AI, uitgegeven door marketingbureau <a href="{SITE['publisher']['url']}" rel="noopener" target="_blank">Adsvantage</a>. De site wordt volledig door AI gemaakt: van het kiezen van de onderwerpen tot het schrijven, de beelden en het publiceren.</p>
<h2>Hoe werkt het?</h2>
<p>De site begon in september 2026 als automatische nieuwssite met meerdere nieuwsartikelen per dag. Sinds 26 december 2026 schrijven we geen dagelijks nieuws meer. De oudere nieuwsartikelen blijven bereikbaar via hun link; in de rubriek Nieuwsarchief staan alleen de stukken die het vaakst via Google zijn opgezocht.</p>
<p>Wat er nu verschijnt: uitleg bij vragen die mensen echt over ChatGPT stellen, elke dag een prompt en een meme, en praktijkverhalen in de stem van Maxim. Een taalmodel schrijft elk stuk. Onder elk nieuwsartikel staan de bronnen waarop het is gebaseerd.</p>
<p>Elk artikel gaat door een automatische kwaliteitspoort: lengte, Nederlands, geen zinnen overgenomen uit bronnen, geen cijfers die niet in de bronnen staan, geen dubbele onderwerpen. Haalt een artikel de poort niet, dan verschijnt het niet.</p>
<h2>Transparantie (EU AI-verordening, artikel 50)</h2>
<p>Alle teksten en beelden op deze site zijn door AI gegenereerd en niet door een mens geredigeerd. Dat staat bij elk artikel. Onder elk nieuwsartikel staan de bronnen waarop het is gebaseerd, met link. Zie je een fout? Mail <a href="mailto:{E(SITE['email'])}">{E(SITE['email'])}</a>; correcties worden bij de volgende run verwerkt.</p>
<h2>Niet verbonden aan AI-aanbieders</h2>
<p>{E(SITE['domain'])} is niet verbonden aan OpenAI, Google, Anthropic, Microsoft of een andere AI-aanbieder. ChatGPT is een merk van OpenAI. Wij beschrijven, vergelijken en leggen uit; we verkopen geen AI-producten. De uitgever verdient wel aan zijn eigen diensten: onder artikelen staat een advertentie voor <a href="{SITE['sponsor']['url']}" rel="sponsored noopener" target="_blank">ChatGPT Ads van Adsvantage</a>, en artikelen kunnen Adsvantage of de <a href="{SITE['training']['url']}" rel="noopener" target="_blank">AI-training van de uitgever</a> noemen. Dat staat er dan altijd bij.</p>
<h2>Uitgever</h2>
<p>Deze site wordt uitgegeven door <a href="{SITE['publisher']['url']}" rel="noopener" target="_blank">Adsvantage</a> (Nederland), KvK {SITE['publisher']['kvk']}. Contact: <a href="mailto:{E(SITE['email'])}">{E(SITE['email'])}</a>.</p>
</article>"""
    return page("Over ChatGPT Help: hoe deze AI-site werkt", "Hoe chatgpthelp.nl werkt: een volledig door AI gemaakte uitlegsite over ChatGPT en AI, uitgegeven door Adsvantage, zonder menselijke eindredactie.", "/over/", body)


def maxim_page(arts: list[dict]) -> str:
    import json as _json
    from .config import CONTENT
    p = _json.loads((CONTENT / "persona" / "maxim.json").read_text(encoding="utf-8"))
    beliefs = "".join(f"<li>{E(b)}</li>" for b in p["beliefs"])
    tools = "".join(f"<li><strong>{E(x['tool'])}</strong>: {E(x['status'])}. {E(x['opinion'][0].upper() + x['opinion'][1:])}.</li>" for x in p["tools_used"])
    mine = [a for a in arts if a.get("kind") in KIND_LABEL][:12]
    body = f"""<article class="post prose"><span class="kicker">Columnist</span><h1>Maxim</h1>
{author_box()}
<p class="intro">{E(p['short_bio'])}</p>
<h2>Waar hij voor staat</h2><ul>{beliefs}</ul>
<h2>Tools die hij zelf gebruikt</h2><ul>{tools}</ul>
<h2>Hoe deze columns ontstaan</h2>
<p>De columns, praktijkverhalen, reviews en de korte "Maxims take" onder nieuwsartikelen worden door AI geschreven in de stem van Maxim. Het model krijgt zijn opvattingen, de tools die hij echt gebruikt en een verzameling praktijklessen uit zijn werk met Google Ads, Shopify, tracking en AI-automatisering. Cijfers in een column moeten letterlijk uit die lessen of uit het nieuws komen; een automatische poort keurt teksten met andere cijfers af. Klanten zijn altijd geanonimiseerd.</p>
<p>Maxim leest niet elke tekst vooraf. Zie je een fout, mail <a href="mailto:{E(SITE['email'])}">{E(SITE['email'])}</a>.</p>
{f'<h2>Recent van Maxim</h2><div class="grid">{"".join(card(a) for a in mine)}</div>' if mine else ''}
</article>"""
    ld = [{"@context": "https://schema.org", "@type": "ProfilePage", "mainEntity": {"@type": "Person", "name": "Maxim",
           "jobTitle": "Oprichter Adsvantage", "worksFor": {"@type": "Organization", "name": "Adsvantage", "url": "https://adsvantage.nl"},
           "url": SITE["url"] + "/maxim/"}}]
    return page("Maxim: columnist over AI, Google Ads en Shopify", "Wie is Maxim, waar staat hij voor en hoe ontstaan zijn columns over AI, Google Ads en Shopify op ChatGPT Help.", "/maxim/", body, ldjson=ld, nav_on="mening")


def privacy() -> str:
    body = f"""<article class="post prose"><h1>Privacy</h1>
<p class="intro">Kort: alleen analytische cookies, geen advertentiecookies, geen profilering.</p>
<p>We gebruiken Google Analytics 4 om te zien welke artikelen gelezen worden. Daarvoor plaatst Google Analytics analytische cookies (_ga, _ga_*) die tot 14 maanden bewaard blijven. Je IP-adres wordt geanonimiseerd, Google-signalen en advertentiepersonalisatie staan uit, en we delen geen gegevens met Google voor andere doeleinden. Er worden geen advertentie- of trackingcookies van derden geplaatst. Wil je niet gemeten worden, dan kun je cookies blokkeren in je browser of de <a href="https://tools.google.com/dlpage/gaoptout" rel="noopener" target="_blank">Google Analytics opt-out</a> gebruiken.</p>
<p>Geen advertentienetwerken, geen profilering. De site wordt gehost op GitHub Pages; GitHub kan voor de werking van de dienst tijdelijk IP-adressen in serverlogs bewaren (zie het privacybeleid van GitHub). Lettertypen worden geladen via Google Fonts; daarbij ziet Google je IP-adres. Verder verwerken we geen persoonsgegevens, tenzij je ons zelf mailt.</p>
<p>De knop "Kopieer prompt" werkt volledig in je browser. Links naar externe sites (bronnen, sponsor) vallen onder het beleid van die sites.</p>
<p>Vragen: <a href="mailto:{E(SITE['email'])}">{E(SITE['email'])}</a>.</p></article>"""
    return page("Privacy en cookies op chatgpthelp.nl", "Alleen analytische cookies, geen advertentiecookies en geen profilering. Zo gaat chatgpthelp.nl met je gegevens om.", "/privacy/", body)


def feed(arts: list[dict]) -> str:
    items = "".join(f"""<item><title>{E(a['title'])}</title><link>{SITE['url']}{a['path']}</link><guid>{SITE['url']}{a['path']}</guid>
<pubDate>{rfc822(a['published'])}</pubDate><description>{E(a['meta'])}</description><category>{E(CATEGORIES[a['category']][0])}</category>
<enclosure url="{SITE['url']}{a['og']}" type="image/png" length="0"/></item>""" for a in arts[:40])
    return f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>{E(SITE['name'])}</title><link>{SITE['url']}</link><description>{E(SITE['tagline'])}</description><language>nl</language><atom:link href="{SITE['url']}/feed.xml" rel="self" type="application/rss+xml"/>{items}</channel></rss>"""


def sitemaps(arts, memes, prompts):
    # lastmod = de dag dat de inhoud echt veranderde (publicatie of SEO-lus); Google gebruikt lastmod, niet priority.
    def newest(items):
        return max((x.get("seo_updated") or x["date"] for x in items), default=None)
    urls = [("/", 1.0, "hourly", newest(arts))]
    for s in CATEGORIES:
        mine = [a for a in arts if in_rubric(a, s)]
        if mine:  # lege rubriek staat op noindex en hoort niet in de sitemap
            urls.append((f"/{s}/", 0.8, "daily", newest(mine)))
            urls += [(f"/{s}/pagina/{pg}/", 0.4, "daily", None) for pg in range(2, -(-len(mine) // PER_PAGE) + 1)]
    urls += [("/prompts/", 0.7, "daily", newest(prompts)), ("/memes/", 0.6, "daily", newest(memes)), ("/over/", 0.3, "monthly", None),
             ("/maxim/", 0.5, "weekly", newest([a for a in arts if a.get("kind") in ("column", "practice", "review")])), ("/privacy/", 0.1, "yearly", None)]
    urls += [(a["path"], 0.7, "weekly", a.get("seo_updated") or a["date"]) for a in arts]
    if DAILY_PAGES_INDEX:
        urls += [(p["path"], 0.5, "monthly", p["date"]) for p in prompts] + [(f"/memes/{m['date']}/", 0.3, "monthly", m["date"]) for m in memes]
    sm = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(
        f"<url><loc>{SITE['url']}{u}</loc>{f'<lastmod>{lm}</lastmod>' if lm else ''}<priority>{p}</priority><changefreq>{c}</changefreq></url>"
        for u, p, c, lm in urls) + "</urlset>"
    cutoff = (datetime.now() - timedelta(hours=48)).isoformat()
    recent = [a for a in arts if a["published"] >= cutoff and a.get("kind") == "news"][:100]
    news = ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">'
            + "".join(f"<url><loc>{SITE['url']}{a['path']}</loc><news:news><news:publication><news:name>{E(SITE['name'])}</news:name><news:language>nl</news:language></news:publication>"
                      f"<news:publication_date>{a['published']}:00+02:00</news:publication_date><news:title>{E(a['title'])}</news:title></news:news></url>" for a in recent) + "</urlset>")
    return sm, news


def cleanup_sitemap(gone: list[dict], memes: list[dict], prompts: list[dict]) -> str:
    """Alle pagina's die op noindex staan, met als lastmod de dag dat dat gebeurde. Een sitemap met noindex-pagina's
    is de bedoeling: zo haalt Google ze snel opnieuw op en verdwijnen ze uit de index. Tijdelijk, zie
    config.CLEANUP_SITEMAP_UNTIL."""
    urls = [(a["path"], a.get("noindex_at") or a["date"]) for a in gone]
    if not DAILY_PAGES_INDEX:
        urls += [(p["path"], max(p["date"], DAILY_NOINDEX_SINCE)) for p in prompts]
        urls += [(f"/memes/{m['date']}/", max(m["date"], DAILY_NOINDEX_SINCE)) for m in memes]
    urls += [(f"/{slug}/", DAILY_NOINDEX_SINCE) for slug in CATEGORIES if slug not in ACTIVE_CATS]  # lege rubriek
    return ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<url><loc>{SITE['url']}{u}</loc><lastmod>{lm}</lastmod></url>" for u, lm in urls) + "</urlset>")


def write(path: str, content: str) -> None:
    p = DIST / path.lstrip("/")
    if path.endswith("/"):
        p = p / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def build() -> int:
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    all_arts, memes, prompts = load_articles(), load_memes(), load_prompts()
    # "noindex": true in een artikel (bv. off-topic dat door het oude filter glipte): de pagina blijft bereikbaar
    # voor wie de link heeft, maar staat op noindex en valt uit voorpagina, rubrieken, sitemap, RSS en "Lees ook"
    arts = [a for a in all_arts if not a.get("noindex")]
    ACTIVE_CATS[:] = [slug for slug in CATEGORIES if any(in_rubric(a, slug) for a in arts)]
    shutil.copy(ASSETS / "style.css", DIST / "style.css")
    (DIST / "img").mkdir()
    images.logo_png(DIST / "img" / "logo.png")
    images.logo_png(DIST / "img" / "favicon.png", 64)
    images.og_card(SITE["tagline"], SITE["name"], DIST / "img" / "og-default.png", "default")
    for a in all_arts:
        label = {"column": "Column · Maxim", "practice": "Uit de praktijk · Maxim", "review": "Review · Maxim"}.get(a.get("kind"), CATEGORIES[a["category"]][0])
        images.og_card(a["title"], label, DIST / a["og"].lstrip("/"), a["slug"])
    for m in memes:
        images.meme_card(m["top"], m["bottom"], DIST / m["img"].lstrip("/"), m["date"])
        if m.get("top_en"):
            images.meme_card(m["top_en"], m["bottom_en"], DIST / m["img_en"].lstrip("/"), m["date"] + "en", "AI MEME OF THE DAY")
    for p in prompts:
        images.prompt_card(p["title"], p["prompt"], DIST / "img" / "prompts" / f"{p['date']}.png")
    n = 0
    write("/", home(arts, memes, prompts)); n += 1
    for a in all_arts:
        write(a["path"], article_page(a, arts)); n += 1
    for slug, (name, desc) in CATEGORIES.items():
        mine = [a for a in arts if in_rubric(a, slug)]
        pages = max(1, -(-len(mine) // PER_PAGE))
        for pg in range(1, pages + 1):
            path = f"/{slug}/" if pg == 1 else f"/{slug}/pagina/{pg}/"
            write(path, listing(name, desc, path, mine[(pg - 1) * PER_PAGE:pg * PER_PAGE], slug, pg, pages)); n += 1
    write("/memes/", memes_page(memes)); n += 1
    for m in memes:
        write(f"/memes/{m['date']}/", meme_page(m, memes)); n += 1
    write("/prompts/", prompts_page(prompts)); n += 1
    for p in prompts:
        write(p["path"], prompt_page(p, prompts)); n += 1
    write("/over/", about()); write("/privacy/", privacy()); write("/maxim/", maxim_page(arts)); n += 3
    write("/404.html", page("Pagina niet gevonden", "Deze pagina bestaat niet.", "/404.html", '<article class="post"><h1>Pagina niet gevonden</h1><p>Ga naar de <a href="/">voorpagina</a>.</p></article>'))
    write("/feed.xml", feed(arts))
    sm, ns = sitemaps(arts, memes, prompts)
    maps = ["/sitemap.xml"]
    write("/sitemap.xml", sm)
    if NEWS_ENABLED:  # zonder nieuws is de news-sitemap altijd leeg; een lege sitemap geeft een foutmelding in Search Console
        write("/news-sitemap.xml", ns)
        maps.append("/news-sitemap.xml")
    if datetime.now().strftime("%Y-%m-%d") <= CLEANUP_SITEMAP_UNTIL:
        write("/sitemap-opgeruimd.xml", cleanup_sitemap([a for a in all_arts if a.get("noindex")], memes, prompts))
        maps.append("/sitemap-opgeruimd.xml")
    write("/robots.txt", "User-agent: *\nAllow: /\n" + "".join(f"Sitemap: {SITE['url']}{m}\n" for m in maps))
    write("/CNAME", SITE["domain"] + "\n")
    if SITE.get("indexnow_key"):
        write(f"/{SITE['indexnow_key']}.txt", SITE["indexnow_key"])
    (DIST / ".nojekyll").write_text("")
    return n
