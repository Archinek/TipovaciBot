# VYŘAZENO 6. 12. 2026: nespouštět. Volá /rest API Tipsportu z automatizovaného prohlížeče, což Tipsport blokuje a neobchází se.
# Sběr probíhá v naplánovaných úlohách v prohlížeči Claude na domácím PC (viz NASAZENI.md). Soubor zůstává jen jako historie.
"""Sběr nabídky a analýz Tipsportu na domácím PC (Windows), bez dozoru. Spouští se Plánovačem úloh 2x denně.

Proč tady a ne v GitHub Actions: Tipsport z datacenter vrací 403 (ochrana proti botům; neobchází se). Skutečný prohlížeč na domácí IP projde.
Slušnost: 1 dotaz za 1,5 s, při 403/429 se sběr hned ukončí (uloží se, co je hotové). Jen čtení veřejné nabídky, žádné přihlášení.

Co sbírá: strom soutěží -> zápasy soutěže -> detail zápasu (VŠECHNY trhy a skupiny Vše/Hráči/Góly/Speciály...) -> analýzy autorů (záložka A) včetně jejich ROI, pořadí a posledních 5 tipů.
Výstup: <VYSTUP>/tipsport_<datum>_<HHMM>.json.gz ; volitelně nahraje do Release `tipsport-data` (příkaz gh), odkud ho bere bot.

Instalace (jednorázově): python -m pip install playwright ; (používá nainstalovaný Microsoft Edge, nic dalšího se nestahuje).
Spuštění:  python tools/tipsport_sber.py --vystup C:\\TipsportData [--nahrat] [--jen-nove] [--max 50] [--jen-vysledky | --bez-vysledku]
Doporučený čas: denně kolem 05:00 (nabídka dnešního dne + výsledky zápasů z posledních dnů), bot ráno v 07:00+ stáhne hotové balíky z Release.
"""
import argparse
import datetime
import gzip
import json
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

PAUZA = 1.5
ZAKLAD = "https://www.tipsport.cz"


class Blok(Exception):
    pass


def zkrat_detail(d, vysledky=False):
    """Detail zápasu -> malý tvar: {id, nazev, sport, pod, liga, start, tab: [{n: trh, sk: [skupiny Vše/Hráči/...], o: [[id, název, kurz, aktivní(, vyhrálo)]]}]}."""
    sk = {}
    for g in d.get("eventTableGroups") or []:
        for t in g.get("tableIds") or []:
            sk.setdefault(t, []).append(g.get("groupName"))
    tab = []
    for t in d.get("eventTables") or []:
        o = []
        for b in t.get("boxes") or []:
            for c in b.get("cells") or []:
                r = [c.get("id"), c.get("name"), c.get("odd"), 1 if c.get("active") else 0]
                if vysledky:
                    r.append(1 if c.get("winning") else 0)
                o.append(r)
        tab.append({"n": t.get("name"), "sk": sk.get(t.get("id"), []), "o": o})
    out = {"id": d.get("id"), "nazev": d.get("nameFull"), "sport": d.get("superSport"), "pod": d.get("sport"), "liga": d.get("competition"), "start": d.get("dateClosed"), "tab": tab}
    if vysledky:
        out["vysl"] = d.get("resultParts")
    return out


def zkrat_analyzu(a):
    return {"id": a.get("id"), "u": (a.get("avatar") or {}).get("username"), "roi": a.get("authorsRoi"), "poradi": a.get("authorsRank"), "kurz": a.get("rate"), "aktualni": a.get("currentOpportunityRate"),
            "trh": a.get("eventName"), "vyber": a.get("opportunityName"), "opp": a.get("opportunityIds") or [a.get("opportunityId")], "vklad_dukaz": a.get("stake"), "inspirace": a.get("inspirationCount"),
            "kdy": a.get("dateInserted"), "poslednich5": a.get("authorsLastEvaluatedAnalyses"), "text": (a.get("analysisText") or "")[:600]}


def get(page, url):
    """GET z kontextu stránky (stejné cookies a hlavičky jako prohlížeč). -> (status, json|None)"""
    for pokus in range(3):                                 # výpadek 5xx nebo sítě se zkusí znovu; 403/429 končí hned
        time.sleep(PAUZA * (1 + 2 * pokus))
        try:
            r = page.evaluate("async u => { const r = await fetch(u, {credentials: 'include'}); let j = null; try { j = await r.json() } catch (e) {} return [r.status, j] }", url)
        except Exception:
            continue
        if r[0] in (403, 429):
            raise Blok(f"{r[0]} u {url}")
        if r[0] < 500:
            return r[0], r[1]
    return 0, None


def soutezi(strom):
    out, videno = [], set()

    def w(n):
        if n.get("type") == "COMPETITION" and n["id"] not in videno:
            videno.add(n["id"])
            out.append(n["id"])
        for c in n.get("children") or []:
            w(c)
    w(strom)
    return out


def zapasy_soutezi(page, ids, log):
    mapa = {}
    for i, cid in enumerate(ids, 1):
        st, j = get(page, f"/rest/offer/v3/competitions/{cid}/matches")
        if st != 200 or not j:
            continue

        def w(n):
            if n.get("type") == "MATCH" and n.get("match"):
                mapa[n["match"]["id"]] = n["match"]
            for c in n.get("children") or []:
                w(c)
        w(j["data"])
        if i % 50 == 0:
            log(f"soutěží {i}/{len(ids)}, zápasů {len(mapa)}")
    return mapa


def sber(vystup, max_zapasu, jen_nove, log=print):
    vystup = pathlib.Path(vystup)
    vystup.mkdir(parents=True, exist_ok=True)
    dnes = datetime.date.today().isoformat()
    uz = set()
    if jen_nove:
        for f in vystup.glob(f"tipsport_nabidka_{dnes}_*.json.gz"):
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                uz |= {int(k) for k in json.load(fh).get("zapasy", {})}
    data = {"sber": datetime.datetime.now().astimezone().isoformat(), "zdroj": "tipsport.cz rest/offer/v3 + rest/analyses/v1", "zapasy": {}, "chyba": None}
    with sync_playwright() as p:
        br = p.chromium.launch(channel="msedge", headless=True)
        page = br.new_context(locale="cs-CZ").new_page()
        page.goto(ZAKLAD + "/kurzy", wait_until="domcontentloaded")
        page.wait_for_timeout(4000)
        try:
            st, j = get(page, "/rest/offer/v6/sports?fromResults=false&withLive=false&mySelectionWithLiveMatches=false")
            sa, ja = get(page, "/rest/analyses/v1/authors/top?interval=YEAR")          # žebříček Top autorů za 365 dní (zisk, ROI, počet analýz, aktivní analýzy)
            data["top_autori_rok"] = (ja or {}).get("ranking") if sa == 200 else None
            ids = soutezi(j["data"])
            log(f"soutěží: {len(ids)}")
            prehled = zapasy_soutezi(page, ids, log)
            cil = [m for m in prehled.values() if m["id"] not in uz][:max_zapasu]          # i dlouhodobé sázky (race): kompletní nabídka
            log(f"zápasů: {len(prehled)}, ke stažení detailu: {len(cil)}")
            for k, m in enumerate(cil, 1):
                st, j = get(page, f"/rest/offer/v3/matches/{m['id']}")
                if st != 200 or not j:
                    continue
                rec = {"detail": zkrat_detail(j["match"]), "analyzy": []}
                if j["match"].get("analysesCount", 0) > 0:
                    strana = 1
                    while True:
                        sa, ja = get(page, f"/rest/analyses/v1/matches/{m['id']}?page={strana}")
                        if sa != 200 or not ja:
                            break
                        rec["analyzy"] += [zkrat_analyzu(x) for x in ja.get("analyses") or []]
                        if not (ja.get("pagination") or {}).get("nextPage"):
                            break
                        strana += 1
                data["zapasy"][str(m["id"])] = rec
                if len(rec["analyzy"]) < j["match"].get("analysesCount", 0):
                    data.setdefault("neuplne_analyzy", []).append(m["id"])
                if k % 100 == 0:
                    log(f"detail {k}/{len(cil)}")
            data["kontrola"] = {"soutezi": len(ids), "zapasu_v_prehledu": len(prehled), "detail_stazen": len(data["zapasy"]), "detail_chybi": [m["id"] for m in cil if str(m["id"]) not in data["zapasy"]][:200],
                                "analyz": sum(len(r["analyzy"]) for r in data["zapasy"].values())}
            log(f"kontrola: {data['kontrola']['detail_stazen']}/{len(cil)} detailů, chybí {len(data['kontrola']['detail_chybi'])}, analýz {data['kontrola']['analyz']}")
        except Blok as e:
            data["chyba"] = str(e)
            log(f"⛔ Tipsport nás zastavil ({e}); ukládám, co je hotové")
        br.close()
    f = vystup / f"tipsport_nabidka_{dnes}_{datetime.datetime.now():%H%M}.json.gz"
    with gzip.open(f, "wt", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    log(f"uloženo {f} ({len(data['zapasy'])} zápasů)")
    return f


def vysledky(vystup, log=print, dny_zpet=2):
    """Výsledky zápasů z nabídek posledních dnů: /rest/offer/v3/matches/<id>?fromResults=true (u neskončeného zápasu 404). U každého trhu je u možnosti příznak vyhrálo."""
    vystup = pathlib.Path(vystup)
    od = datetime.date.today() - datetime.timedelta(days=dny_zpet)
    ted = datetime.datetime.now().astimezone()
    zname = {}
    for f in sorted(vystup.glob("tipsport_nabidka_*.json.gz")):
        try:
            if datetime.date.fromisoformat(f.name.split("_")[2]) < od:
                continue
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                for k, r in json.load(fh).get("zapasy", {}).items():
                    zname[k] = r["detail"].get("start")
        except (ValueError, OSError, IndexError):
            continue
    hotovo = {}
    for f in vystup.glob("tipsport_vysledky_*.json.gz"):
        try:
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                hotovo.update(json.load(fh).get("zapasy", {}))
        except (ValueError, OSError):
            pass
    cil = []
    for k, st in zname.items():
        if k in hotovo:
            continue
        try:
            if datetime.datetime.fromisoformat(st) + datetime.timedelta(hours=3) > ted:
                continue
        except (TypeError, ValueError):
            continue
        cil.append(k)
    data = {"sber": ted.isoformat(), "zdroj": "tipsport.cz rest/offer/v3/matches?fromResults=true", "zapasy": {}, "chyba": None}
    with sync_playwright() as p:
        br = p.chromium.launch(channel="msedge", headless=True)
        page = br.new_context(locale="cs-CZ").new_page()
        page.goto(ZAKLAD + "/vysledky", wait_until="domcontentloaded")
        page.wait_for_timeout(4000)
        try:
            for i, k in enumerate(cil, 1):
                st, j = get(page, f"/rest/offer/v3/matches/{k}?fromResults=true")
                if st == 200 and j and j.get("match"):
                    data["zapasy"][k] = zkrat_detail(j["match"], vysledky=True)
                if i % 100 == 0:
                    log(f"výsledky {i}/{len(cil)}")
        except Blok as e:
            data["chyba"] = str(e)
            log(f"⛔ Tipsport nás zastavil ({e}); ukládám, co je hotové")
        br.close()
    f = vystup / f"tipsport_vysledky_{datetime.date.today().isoformat()}_{datetime.datetime.now():%H%M}.json.gz"
    with gzip.open(f, "wt", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    log(f"výsledky uloženy {f} ({len(data['zapasy'])} z {len(cil)} zápasů)")
    return f


def nahraj(f, log=print):
    """Nahraje soubor do Release `tipsport-data` repozitáře (vyžaduje nainstalované a přihlášené gh)."""
    repo = "Archinek/TipovaciBot"
    if subprocess.run(["gh", "release", "view", "tipsport-data", "-R", repo], capture_output=True).returncode != 0:
        subprocess.run(["gh", "release", "create", "tipsport-data", "-R", repo, "--prerelease", "--title", "Data Tipsportu", "--notes", "Snímky nabídky a analýz Tipsportu."], check=True)
    subprocess.run(["gh", "release", "upload", "tipsport-data", str(f), "-R", repo, "--clobber"], check=True)
    log("nahráno do Release tipsport-data")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--vystup", required=True)
    ap.add_argument("--max", type=int, default=100000)
    ap.add_argument("--jen-nove", action="store_true")
    ap.add_argument("--nahrat", action="store_true")
    ap.add_argument("--jen-vysledky", action="store_true", help="stáhne jen výsledky zápasů z nabídek posledních dnů")
    ap.add_argument("--bez-vysledku", action="store_true", help="nestahovat výsledky")
    a = ap.parse_args()
    soubory = []
    if not a.jen_vysledky:
        soubory.append(sber(a.vystup, a.max, a.jen_nove))
    if not a.bez_vysledku:
        soubory.append(vysledky(a.vystup))
    if a.nahrat:
        for f in soubory:
            nahraj(f)
