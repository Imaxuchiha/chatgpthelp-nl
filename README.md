# chatgpthelp.nl: autonome uitlegsite over ChatGPT

Nederlandse uitlegsite over ChatGPT en AI die volledig door software wordt gemaakt en gepubliceerd.
Geen mens in de lus.

## Stand sinds 26-12-2026: kleine site, nieuws uit
Op 22-11-2026 viel de site in één dag weg uit Google (4.998 vertoningen per twee weken naar 89, positie 16,7
naar 70,3), midden in de core update van november. Geen handmatige actie en geen technische fout: een
site-brede afwaardering op kwaliteit, na 723 AI-artikelen in tien weken waarvan 661 herschreven nieuws.
Daarom:
- **Nieuws uit** (`NEWS_ENABLED` in `engine/config.py`, standaard uit). Daarmee vervallen ook de column over
  het nieuws en het weekoverzicht. De review is gestopt omdat alle elf tools besproken zijn.
- **Wat nog draait:** uitleg op zoekvraag (ma, wo, vr), een praktijkstuk per ongebruikte les (do), de SEO-lus
  (ma), en elke dag een meme en een prompt. Een stap zonder werk meldt "niets te doen" en geeft geen alarm.
- **Opgeschoond:** 693 nieuwsstukken en 5 dubbele uitlegstukken staan op noindex. Dat regelt één bestand,
  `content/opschoning.json`, dat `engine/editorial.py` bij het laden toepast; de artikelbestanden zelf zijn niet
  gewijzigd. Nieuws bleef vindbaar bij minstens 2 klikken of 50 vertoningen in Google over de hele looptijd;
  dat zijn er 31. De losse pagina per meme en per prompt staat ook op noindex.
- **`/sitemap-opgeruimd.xml`** somt alle noindex-pagina's op zodat Google ze snel opnieuw ophaalt. Vervalt
  vanzelf na `CLEANUP_SITEMAP_UNTIL`.
- **Uitgever:** de voettekst linkt naar Adsvantage en het advertentieblok onder artikelen wijst naar de
  ChatGPT Ads-pagina van Adsvantage.

Nieuws weer aanzetten kan met `NEWS_ENABLED=1`, maar volume zonder eigen waarde is wat de afwaardering
veroorzaakte. Niet doen zonder Maxim. De beschrijving hieronder geldt voor de motor met nieuws aan.

## Hoe het werkt
1. **GitHub Actions** (`.github/workflows/daily.yml`) draait 2x per dag (gepland 05:20 / 13:40 NL;
   GitHub start geplande runs vaak 3-5 uur later, daarom hangt niets af van het klokuur). Een push die
   `engine/`, `assets/` of de workflow raakt, bouwt en publiceert meteen.
2. `engine/fetch.py` leest ~14 RSS-bronnen, filtert op AI-relevantie, clustert tot verhalen en
   slaat alles wat al bekeken is over (`content/ledger.json`).
3. `engine/writer.py` laat DeepSeek (`deepseek-flash`, denken uit) een **origineel Nederlands**
   artikel schrijven op basis van alleen de bronnen. De **planner** (`STEPS` in `engine/run.py`, status in
   `content/schedule.json`) laat de eerste run van de dag meme + prompt maken, ma de SEO-lus, di column,
   wo + vr een uitleg-artikel (`content/evergreen_seeds.json`), do praktijk, za review, zo weekoverzicht.
   Mislukt een stap, dan probeert de volgende run het opnieuw (max 3x per dag); een weekstap die 8 dagen
   niet gelukt is wordt ingehaald (max 1 per run). De **waakhond** zet in de Slack-regel welke stap te
   lang niet gelukt is.
4. `engine/gate.py` keurt: lengte, titel/meta, Nederlands, geen kopieerrun (≥12 woorden), geen
   onbekende getallen, geen clichés, geen dubbel onderwerp. Faalt = niet publiceren.
   Gevoelige onderwerpen (`HIGH_RISK_TERMS` in `engine/config.py`) worden nooit automatisch gepubliceerd.
5. `engine/render.py` bouwt de statische site (`dist/`), incl. OG-kaarten en meme-beelden via Pillow,
   RSS, sitemap + news-sitemap, JSON-LD, AI-label op elke pagina (EU AI Act art. 50).
6. Publiceren naar GitHub Pages; DNS `chatgpthelp.nl` → Pages.
7. Elke run stuurt één regel naar Slack (ook bij "0 nieuws"): stilte = motor kapot.

## Maxim (personage)
Columns in de stem van Maxim, met zijn opvattingen en geanonimiseerde praktijkcijfers:
- `content/persona/maxim.json`: stem, opvattingen, tools die hij echt gebruikt, harde regels.
- `content/persona/lessen.json`: geanonimiseerde praktijklessen met cijfers (nooit klantnamen).
- Schema: di column over het nieuws, do "Uit de praktijk", za review, elke nieuwsrun "Maxims take".
- Poorten: cijfers alleen uit lessen/nieuws, geen vreemd schrift, geen AI-tics, geen herhaalde stopzinnen,
  en een feitencheck (DeepSeek-pro) die verzonnen persoonlijke claims laat herschrijven of afkeurt.
- Alles gelabeld als AI-geschreven in de stem van Maxim; uitleg op /maxim/.

## SEO-lus (maandag, `engine/seo.py`)
Leest Search Console (read-only, 28 dagen). Pagina's met vertoningen maar lage CTR of positie 8-20: nieuwe
title-tag + meta rond de echte zoektermen, plus een FAQ-vraag als het artikel die beantwoordt (H1/URL blijven, max 1x per 21 dagen).
Zoektermen zonder artikel (positie >20 of alleen voorpagina/rubriek): vooraan in `content/evergreen_seeds.json`,
woensdag geschreven. Log in `content/seo_log.json`. Handmatig: `python -m engine.run seo`.

## Lokaal
```
pip install -r requirements.txt
set DEEPSEEK_API_KEY=...
python -m engine.run dry      # bronnen bekijken
python -m engine.run run      # editie schrijven (FORCE_STEPS=meme,prompt forceert stappen)
python -m engine.run status   # content + planner: wat is wanneer gelukt, wat staat open
python -m engine.run build    # dist/ bouwen
```

## Secrets (repo → Settings → Secrets → Actions)
`DEEPSEEK_API_KEY` (verplicht) · `SLACK_WEBHOOK_URL` (aanbevolen) · `BSKY_HANDLE` + `BSKY_APP_PASSWORD` (optioneel, Bluesky) · `GSC_CLIENT_ID` + `GSC_CLIENT_SECRET` + `GSC_REFRESH_TOKEN` (optioneel, SEO-lus, scope webmasters.readonly).

## Kosten
DeepSeek ≈ $0,04 per run → < €4/maand. Hosting, build en beelden: €0.
