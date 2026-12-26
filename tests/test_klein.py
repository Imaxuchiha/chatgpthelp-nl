"""Tests voor de kleine site (26-12-2026): nieuws uit, geen herhaling, opschoning via content/opschoning.json,
geen dubbele uitleg uit de SEO-lus. Zonder netwerk en zonder iets weg te schrijven in content/.
Draaien vanuit de repo: python tests/test_klein.py
"""
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import config, editorial, notify, persona, run, seo  # noqa: E402
from engine.fetch import tokens  # noqa: E402

fails, n = [], 0


def ok(c, m):
    global n
    n += 1
    if not c:
        fails.append(m)


# ---- planner: geen nieuws, geen column, review of weekoverzicht meer
ok(not config.NEWS_ENABLED, "nieuws hoort standaard uit te staan")
namen = [s[0] for s in run.STEPS]
ok(namen == ["seo", "meme", "prompt", "uitleg", "praktijk"], f"STEPS is {namen}")
ok("nieuws" not in run.MAX_AGE and "column" not in run.MAX_AGE, "waakhond let nog op nieuws of column")
maandag = datetime(2026, 12, 28, 9, 0)
# maandag: meme + prompt + uitleg van vandaag, plus de praktijkstap als inhaler (nog nooit gelukt in een lege status)
ok(run.due_steps({}, maandag) == ["meme", "prompt", "uitleg", "praktijk"], f"maandag: {run.due_steps({}, maandag)}")
klaar = {k: {"ok": "2026-12-28"} for k in ("meme", "prompt", "uitleg", "praktijk")}
ok(run.due_steps(klaar, maandag) == [], "een dag waarop alles gelukt is, heeft niets meer te doen")

# ---- een stap zonder werk geeft NIETS en telt als gelukt
with tempfile.TemporaryDirectory() as tmp:
    leeg = Path(tmp) / "seeds.json"
    leeg.write_text("[]", encoding="utf-8")
    oud = editorial.SEEDS
    editorial.SEEDS = leeg
    ok(editorial.evergreen([], maandag) == editorial.NIETS, "lege uitleg-wachtrij moet NIETS geven")
    editorial.SEEDS = oud

echte_lessen, echt_gebruikt, echt_opslaan = persona.lessons, persona.used, persona.save_used
persona.lessons = lambda: [{"id": "a", "text": "x", "topics": []}]
persona.used = lambda: {"lessen": ["a"], "tools": [], "columns": []}
persona.save_used = lambda u: fails.append("praktijk schreef gebruikt.json terwijl er niets te doen was")
ok(editorial.practice([], maandag) == editorial.NIETS, "praktijk zonder ongebruikte les moet NIETS geven, niet opnieuw beginnen")
persona.lessons, persona.used, persona.save_used = echte_lessen, echt_gebruikt, echt_opslaan

# ---- een hele run zonder netwerk: geen fout op het pad zonder nieuws, NIETS komt in de Slack-regel
regels = []
bewaar = (editorial.meme, editorial.prompt_of_day, editorial.evergreen, run.post_memes, run.save_schedule, notify.slack,
          run.load_schedule)
editorial.meme = lambda existing, stamp: {"date": "x"}
editorial.prompt_of_day = lambda stamp: {"date": "x"}
editorial.evergreen = lambda existing, stamp: editorial.NIETS
run.post_memes = lambda: 0
run.save_schedule = lambda state: None
run.load_schedule = lambda arts: {}
notify.slack = regels.append
import os  # noqa: E402

os.environ["FORCE_STEPS"] = "meme,prompt,uitleg"
try:
    ok(run.cmd_run() == 0, "cmd_run gaf geen 0")
except Exception as e:  # noqa: BLE001
    fails.append(f"cmd_run crasht zonder nieuws: {e!r}")
finally:
    del os.environ["FORCE_STEPS"]
    (editorial.meme, editorial.prompt_of_day, editorial.evergreen, run.post_memes, run.save_schedule, notify.slack,
     run.load_schedule) = bewaar
ok(len(regels) == 1 and "meme, prompt" in regels[0], f"Slack-regel: {regels}")
ok(regels and "niets te doen (wachtrij leeg): uitleg" in regels[0], f"NIETS staat niet in de Slack-regel: {regels}")
ok(regels and "nieuws" not in regels[0] and "niet gelukt" not in regels[0], f"Slack-regel noemt nieuws of een fout: {regels}")

# ---- opschoning: oud nieuws buiten de lijst en dubbele uitleg op noindex, de rest niet
with tempfile.TemporaryDirectory() as tmp:
    lijst = Path(tmp) / "opschoning.json"
    lijst.write_text(json.dumps({"datum": "2026-12-26", "nieuws_tot": "2026-12-26", "nieuws_blijft": ["blijft"],
                                 "dubbel": {"dubbel-stuk": "origineel"}}), encoding="utf-8")
    oud = editorial.CLEANUP
    editorial.CLEANUP = lijst
    arts = [
        {"slug": "weg", "kind": "news", "date": "2026-11-01"},
        {"slug": "blijft", "kind": "news", "date": "2026-11-01"},
        {"slug": "nieuw-nieuws", "kind": "news", "date": "2027-01-05"},
        {"slug": "dubbel-stuk", "kind": "evergreen", "date": "2026-12-21"},
        {"slug": "origineel", "kind": "evergreen", "date": "2026-11-04"},
        {"slug": "column", "kind": "column", "date": "2026-10-01"},
        {"slug": "week", "kind": "week", "date": "2026-11-22"},
    ]
    editorial._apply_cleanup(arts)
    uit = {a["slug"] for a in arts if a.get("noindex")}
    ok(uit == {"weg", "dubbel-stuk", "week"}, f"op noindex: {sorted(uit)}")
    ok(all(a.get("noindex_at") == "2026-12-26" for a in arts if a.get("noindex")), "noindex_at ontbreekt")
    editorial.CLEANUP = Path(tmp) / "bestaat-niet.json"
    schoon = [{"slug": "weg", "kind": "news", "date": "2026-11-01"}]
    editorial._apply_cleanup(schoon)
    ok(not schoon[0].get("noindex"), "zonder opschoning.json mag er niets op noindex gaan")
    editorial.CLEANUP = oud

# de echte lijst: elke slug bestaat, en wat blijft is nieuws
echt = json.loads(config.CLEANUP.read_text(encoding="utf-8"))
alle = {a["slug"]: a for a in editorial.load_articles()}
ok(all(s in alle for s in echt["nieuws_blijft"]), "slug in nieuws_blijft bestaat niet")
ok(all(k in alle and v in alle for k, v in echt["dubbel"].items()), "slug in dubbel bestaat niet")
ok(all(not alle[s].get("noindex") for s in echt["nieuws_blijft"]), "een stuk uit nieuws_blijft staat toch op noindex")
ok(all(alle[k].get("noindex") and not alle[v].get("noindex") for k, v in echt["dubbel"].items()), "dubbel: verkeerde kant op noindex")
vindbaar = [a for a in alle.values() if not a.get("noindex")]
ok(80 <= len(vindbaar) <= 140, f"{len(vindbaar)} vindbare artikelen; verwacht rond de 100")

# ---- SEO-lus: een bestaande uitleg dekt de zoekvraag, dus geen dubbel stuk
known = [tokens("Wat is een AI-agent? Het verschil met een chatbot in gewone taal".replace("-", " ")),
         tokens("ChatGPT persbericht: zo maak je er een die klopt chatgpt persbericht".replace("-", " "))]
ok(seo._covered("verschil ai agent en chatbot", known), "'verschil ai agent en chatbot' is al gedekt")
ok(seo._covered("wat is een ai agent", known), "'wat is een ai agent' is al gedekt")
ok(not seo._covered("chatgpt voor excel formules", known), "een echt nieuw onderwerp mag niet als gedekt tellen")

print(f"{n} checks, {len(fails)} mislukt")
for f in fails:
    print("  FOUT:", f)
sys.exit(1 if fails else 0)
