"""Centrale configuratie voor chatgpthelp.nl — merk, bronnen, categorieën, poorten.

Alles wat de redactie-AI mag en niet mag staat hier, niet verspreid over de code.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
ARTICLES = CONTENT / "articles"
MEMES = CONTENT / "memes"
PROMPTS = CONTENT / "prompts"
LEDGER = CONTENT / "ledger.json"
SEEDS = CONTENT / "evergreen_seeds.json"
CLEANUP = CONTENT / "opschoning.json"  # wat sinds 26-12-2026 op noindex staat; gelezen door editorial.load_articles
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
DIST = ROOT / "dist"

SITE = {
    "name": "ChatGPT Help",
    "domain": "chatgpthelp.nl",
    "url": "https://chatgpthelp.nl",
    "tagline": "ChatGPT-uitleg, prompts en praktijkverhalen in gewoon Nederlands.",
    "description": (
        "ChatGPT Help is een Nederlandse uitlegsite van Adsvantage over ChatGPT en andere AI. "
        "Heldere uitleg bij vragen die mensen echt stellen, elke dag een prompt en een meme, en "
        "praktijkverhalen van Maxim. De site wordt volledig door AI gemaakt; bronnen staan onder "
        "elk nieuwsartikel."
    ),
    "email": "redactie@chatgpthelp.nl",
    "founded": "2026",
    "lang": "nl",
    "twitter": "",
    "bluesky": "https://bsky.app/profile/chatgpthelp.nl",
    # Meting: GA4 met analytics-cookies zonder banner (bewuste keuze Maxim 15-09); ads-opslag/signalen uit.
    "ga4": "G-68TBRXKHX0",
    # IndexNow (Bing, Yandex, Seznam; Bing voedt ook ChatGPT- en Copilot-zoeken). Sleutel is publiek by design:
    # hij staat als /<sleutel>.txt op de site. Google doet niet mee; die leest de sitemap.
    "indexnow_key": "d51e395866d5710100206fceebc473f9",
    # Uitgever. Sinds 26-12-2026 (Maxim: de site mag doorlinken naar zijn bedrijf) staat de naam in de voettekst
    # als gewone link en wijst het advertentieblok naar de ChatGPT Ads-dienst van Adsvantage. De tekst van het blok
    # noemt geen cijfers: die horen op de pagina van Adsvantage zelf, waar ze worden bijgehouden.
    "publisher": {"name": "Adsvantage", "url": "https://www.adsvantage.nl/", "kvk": "89424514"},
    "sponsor": {
        "label": "Adverteren in ChatGPT",
        "text": ("Wil je dat klanten je bedrijf in ChatGPT tegenkomen? Adsvantage, de uitgever van deze site, "
                 "zet ChatGPT Ads voor je op en beheert ze."),
        "cta": "Bekijk ChatGPT Ads bij Adsvantage",
        "url": "https://www.adsvantage.nl/chatgpt-ads/?utm_source=chatgpthelp&utm_medium=site&utm_campaign=sponsorblok",
    },
    # Tweede eigen dienst, alleen als link in de voettekst en op /over/.
    "training": {
        "label": "AI-training op locatie",
        "url": "https://aitrainingoplocatie.nl/?utm_source=chatgpthelp&utm_medium=site&utm_campaign=voettekst",
    },
}

# ------------------------------------------------------------------ kleine site sinds 26-12-2026 ----
# Op 22-11-2026 viel de site in één dag weg uit Google (4.998 vertoningen per twee weken naar 89, positie 16,7
# naar 70,3), midden in de core update van november. Geen handmatige actie, geen technische fout: een site-brede
# afwaardering op kwaliteit. De site had toen 723 AI-artikelen in tien weken, waarvan 661 herschreven nieuws,
# 8 tot 13 per dag. Daarom is de nieuwsmachine uit en is de site klein gemaakt: uitleg op zoekvraag,
# praktijkstukken uit echte lessen, en van het oude nieuws alleen wat aantoonbaar gezocht werd.
#
# NEWS_ENABLED: nieuws uit RSS schrijven. Niet aanzetten zonder Maxim; volume zonder eigen waarde is wat de
# afwaardering veroorzaakte. Met het nieuws vervallen ook de column (mening over het nieuws) en het weekoverzicht.
NEWS_ENABLED = os.getenv("NEWS_ENABLED", "0") == "1"
# De losse pagina per meme en per prompt van de dag is te dun om te laten indexeren (geen enkele haalde 2 klikken
# of 50 vertoningen). Ze blijven bestaan voor bezoekers en Bluesky, op noindex; de overzichten /memes/ en
# /prompts/ blijven wel vindbaar.
DAILY_PAGES_INDEX = False
DAILY_NOINDEX_SINCE = "2026-12-26"
# Tot deze datum bouwt de site /sitemap-opgeruimd.xml met alle pagina's die op noindex zijn gezet, zodat Google
# ze sneller opnieuw ophaalt en uit de index haalt. Daarna vervalt het bestand vanzelf.
CLEANUP_SITEMAP_UNTIL = "2027-04-30"

# Categorieën: slug -> (naam, omschrijving)
CATEGORIES = {
    "nieuws": ("Nieuwsarchief", "De AI-nieuwsstukken van deze site die het vaakst via Google zijn opgezocht."),
    "chatgpt": ("ChatGPT", "Alles over ChatGPT en OpenAI: updates, functies, abonnementen."),
    "tools": ("AI-tools", "Claude, Gemini, Copilot, Midjourney en andere AI-tools vergeleken en uitgelegd."),
    "uitleg": ("Uitleg", "Stap-voor-stap uitleg: zo gebruik je AI in werk en privé."),
    "bedrijven": ("Bedrijven", "AI op de werkvloer: wat betekent het voor Nederlandse bedrijven?"),
    "beleid": ("Beleid & wet", "EU AI Act, privacy, toezicht en politiek rond AI."),
    "mening": ("Maxims mening", "Columns, praktijkverhalen en eerlijke reviews van Maxim, ondernemer en performance-marketeer."),
}

# Onderwerp-hubs: de schrijf-AI kiest bijna altijd "nieuws" als rubriek (127 van 135 op 29-09), waardoor
# /chatgpt/ en /tools/ leeg bleven. Deze rubrieken tonen daarom ook elk artikel dat over het onderwerp
# gaat (titel, meta, tags, zoekwoord), ongeacht zijn eigen rubriek. Vullen zichzelf bij elke build.
HUB_MATCH = {
    "chatgpt": r"\b(chat ?gpt|openai|gpt[- ]?\d[\w.]*|sora|sam altman)\b",
    "tools": r"\b(claude|anthropic|gemini|copilot|midjourney|perplexity|mistral|deepseek|llama|grok|notebooklm|meta ai|muse ai)\b",
}

# RSS-bronnen: naam, url, taal, gewicht (hoger = eerder gekozen), betrouwbaar (primaire bron?)
SOURCES = [
    {"name": "OpenAI", "url": "https://openai.com/news/rss.xml", "lang": "en", "weight": 1.6, "primary": True, "ai_feed": True},
    {"name": "Google DeepMind", "url": "https://deepmind.google/blog/rss.xml", "lang": "en", "weight": 1.2, "primary": True, "ai_feed": True},
    {"name": "Google (The Keyword)", "url": "https://blog.google/technology/ai/rss/", "lang": "en", "weight": 1.2, "primary": True},
    {"name": "Hugging Face", "url": "https://huggingface.co/blog/feed.xml", "lang": "en", "weight": 0.6, "primary": True},
    {"name": "The Verge", "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "lang": "en", "weight": 1.3, "primary": False},
    {"name": "TechCrunch", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "lang": "en", "weight": 1.3, "primary": False},
    {"name": "Ars Technica", "url": "https://arstechnica.com/ai/feed/", "lang": "en", "weight": 1.2, "primary": False},
    {"name": "MIT Technology Review", "url": "https://www.technologyreview.com/topic/artificial-intelligence/feed", "lang": "en", "weight": 1.0, "primary": False},
    {"name": "Tweakers", "url": "https://feeds.feedburner.com/tweakers/mixed", "lang": "nl", "weight": 1.5, "primary": False},
    {"name": "NU.nl Tech", "url": "https://www.nu.nl/rss/Tech", "lang": "nl", "weight": 1.5, "primary": False},
    {"name": "Bright", "url": "https://www.bright.nl/rss", "lang": "nl", "weight": 1.2, "primary": False},
    {"name": "Autoriteit Persoonsgegevens", "url": "https://www.autoriteitpersoonsgegevens.nl/rss", "lang": "nl", "weight": 1.1, "primary": True},
]

# Relevantie. Bronnen met "ai_feed": True (de AI-labs zelf) gaan altijd door; de AI-rubrieken van Verge, Ars e.d. niet,
# want die bevatten ook koelkast- en datacenternieuws. Voor alle andere moet de TITEL een AI-term bevatten, of de
# samenvatting er minstens twee. Hele woorden, geen substrings: de oude lijst ("agent", "ai ", "nvidia") liet op
# 27 en 29-09 twee Kia EV2-autotests en een Odido-hack (FBI-agenten) door als AI-nieuws.
AI_PATTERN = (
    r"\b(chat ?gpt|openai|gpt-?\d[\w.]*|sora|dall-?e|claude|anthropic|gemini|deepmind|copilot|llms?|"
    r"large language models?|taalmodel\w*|kunstmatige intelligentie|artificial intelligence|a\.?i\.?|"
    r"ai-\w+|\w+-ai|generatiev\w*|generative|midjourney|stable diffusion|perplexity|mistral|deepseek|"
    r"meta ai|llama|grok|xai|machine learning|neura\w+ netw\w*|chatbots?|ai act|ai-wet|"
    r"ai[- ]agents?|ai[- ]agenten|agentic|coding agents?|codex|deepfakes?|algoritm\w*|superintelligen\w*|agi)\b"
)
AI_MIN_SUMMARY_HITS = 2

# Gevoelige onderwerpen: zonder menselijke eindredactie NIET automatisch publiceren.
HIGH_RISK_TERMS = [
    "zelfmoord", "suicide", "suïcide", "overleden", "dood", "death", "died", "killed",
    "rechtszaak", "lawsuit", "aangeklaagd", "sued", "arrest", "arrested", "veroordeeld",
    "misbruik", "abuse", "seksueel", "sexual", "csam", "kinderporno", "terrorist", "terreur",
    "verkrachting", "rape", "moord", "murder", "wapen", "weapon", "oorlog", "war ",
    "verkiezing", "election", "trump", "poetin", "putin", "israël", "gaza", "hamas",
    "medisch advies", "diagnose", "kanker", "cancer", "zwanger",
    "fraude", "fraud", "oplichting", "scam",
]

# Verboden frasen in de output (hol, hype, AI-clichés).
FORBIDDEN_PHRASES = [
    "in de snel veranderende wereld", "in het huidige digitale tijdperk", "het is belangrijk om op te merken",
    "revolutionair", "baanbrekend", "game-changer", "gamechanger", "delve", "duik in",
    "als ai-taalmodel", "als een ai-taalmodel", "ik kan niet", "laten we eens kijken", "in conclusie",
    "concluderend", "kortom,", "ontketen", "naadloos", "in dit artikel",
]

# Engelse lekkage: als te veel van deze woorden in de NL-tekst staan, faalt de poort.
ENGLISH_MARKERS = [" the ", " and ", " with ", " that ", " this ", " which ", " for ", " from ", " are ", " will "]

LIMITS = {
    "max_item_age_hours": 72,
    "articles_per_run": int(os.getenv("ARTICLES_PER_RUN", "3")),
    "min_words": 380,
    "max_words": 900,
    "title_max": 75,
    "meta_min": 60,
    "meta_max": 158,
    "dedupe_jaccard": 0.42,
    "max_copied_run": 12,  # max aaneengesloten woorden gelijk aan een bron
}

DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")

# De stijlpoort (gate.stijl_check): "meten" legt per artikel vast welke stijlregels het breekt (content/stijl_log.json)
# en houdt niets tegen; "blokkeren" maakt elke rode stijlregel een poortfout. Begonnen op "meten" (04-10-2026): van
# de 192 bestaande artikelen haalden er 2 de regels, dus eerst zien of de schrijver ze met de regels in de opdracht haalt.
STIJLPOORT = os.getenv("STIJLPOORT", "meten")
