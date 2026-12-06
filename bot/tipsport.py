"""Nabídka Tipsportu stažená z veřejného nabídkového rozhraní tipsport.cz (/rest/offer/v3) ve skutečném prohlížeči.

Z GitHub Actions Tipsport vrací 403 (ochrana proti botům, neobchází se), proto sběr běží mimo Actions (prohlížeč na domácí IP, pomalu: 1 dotaz za 1,5 s,
při 429/403 se končí) a do repozitáře přijde hotový soubor. Tady je převod na malý tvar data/tipsport_nabidka_<datum>.json.gz a porovnání s nabídkou Fortuny."""
import datetime
import gzip
import json

from . import config, vysledky_fortuna as vf


def zkrat(surove):
    """Surová odpověď (seznam 'zapasy' nebo celý soubor) -> [{id, nazev, sport, liga, start (UTC ISO), trhy: [[popisky:kurz,...]]}]."""
    zap = surove.get("zapasy") if isinstance(surove, dict) else surove
    out = []
    for m in zap or []:
        try:
            s = datetime.datetime.fromisoformat(m["dateClosed"]).astimezone(datetime.timezone.utc).isoformat()
        except (KeyError, ValueError, TypeError):
            continue
        radky = [[f"{o.get('type') or o.get('label')}:{o.get('odd')}" for o in (r.get("oppsTab") or []) if o.get("bettingEnabled", True)] for r in m.get("oppRows") or []]
        out.append({"id": m.get("id"), "nazev": m.get("nameFull"), "sport": m.get("superSport"), "pod": m.get("sport"), "liga": m.get("competition"),
                    "start": s, "dlouhodobe": bool(m.get("race")), "trhu": m.get("countEventTables"), "hlavni": [r for r in radky if r]})
    return out


def uloz(zapasy, datum):
    f = config.DATA / f"tipsport_nabidka_{datum}.json.gz"
    with gzip.open(f, "wt", encoding="utf-8") as fh:
        json.dump(zapasy, fh, ensure_ascii=False, separators=(",", ":"))
    return f


def porovnej(zapasy, fortuna):
    """Kolik zápasů Tipsportu je i v nabídce Fortuny (shoda názvu a času do 3 h, bez ohledu na diakritiku)."""
    idx = {}
    for x in fortuna:
        idx.setdefault(vf._n(x.get("nazev")), []).append(x)
    spol = 0
    for z in zapasy:
        if z["dlouhodobe"]:
            continue
        s = datetime.datetime.fromisoformat(z["start"]).timestamp()
        for x in idx.get(vf._n(z["nazev"]), []):
            try:
                if abs(datetime.datetime.fromisoformat(x["start"]).timestamp() - s) <= 3 * 3600:
                    spol += 1
                    break
            except (KeyError, ValueError, TypeError):
                pass
    return spol


# ---------------------------------------------------------------------------------------------------------------------------
# Zpracování snímků ze sběru na domácím PC: vyhodnocení nabídky Tipsportu z jeho vlastních výsledků a souhrn po sportech.
# Snímky (tools/tipsport_sber.py) jsou v GitHub Release `tipsport-data`; do repozitáře se ukládá jen malý souhrn (data/tipsport/souhrn.json).
import os
import re
import subprocess
import unicodedata


def _bez(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def rodina(trh):
    """Hrubé zařazení trhu do rodiny podle názvu (stejné rodiny jako při rozboru analytiků)."""
    t = _bez(trh)
    for klic, nazev in (("kart", "karty"), ("karet", "karty"), ("strel", "střely"), ("faul", "fauly"), ("roh", "rohy"), ("ofsajd", "ofsajdy"), ("dvojchyb", "dvojchyby"), ("asisten", "hráč body/asistence"),
                        ("kanadsk", "hráč body/asistence"), ("strelec", "hráč góly"), ("goly ", "hráč góly"), (" es ", "tenis esa"), ("pocet es", "tenis esa"),
                        ("umisteni", "umístění"), ("lepe umist", "umístění"), ("handicap", "handicap"), ("pocet goly", "góly celkem"), ("pocet gol", "góly celkem"),
                        ("vitez", "vítěz"), ("vysledek zapasu", "vítěz"), ("pocet bodu", "body celkem"), ("pocet setu", "sety")):
        if klic in t:
            return nazev
    return "jiné"


def _pasmo(k):
    return "<1.6" if k < 1.6 else "1.6-2" if k < 2 else "2-3" if k < 3 else "3-5" if k < 5 else "5+"


def _nic():
    return {"n": 0, "w": 0, "pnl": 0.0, "impl": 0.0}


def _pridej(m, klic, kurz, vyhra):
    x = m.setdefault(klic, _nic())
    x["n"] += 1
    x["w"] += 1 if vyhra else 0
    x["pnl"] += (kurz - 1) if vyhra else -1
    x["impl"] += 1 / kurz


def _cti(f):
    import gzip
    try:
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def stahni_release(cil, log=print):
    """Stáhne snímky z Release `tipsport-data` (vyžaduje gh a GH_TOKEN; bez nich nebo při chybě se nic neděje)."""
    cil = pathlib_path(cil)
    cil.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(["gh", "release", "download", "tipsport-data", "-D", str(cil), "--clobber", "--pattern", "tipsport_*.json.gz"], capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            log(f"   Tipsport: snímky z Release se nestáhly ({(r.stderr or '').strip()[:160]})")
            return False
        return True
    except (OSError, subprocess.SubprocessError) as e:
        log(f"   Tipsport: gh nedostupné ({e})")
        return False


def pathlib_path(x):
    import pathlib
    return pathlib.Path(x)


def zpracuj(adresar, souhrn_cesta=None, log=print):
    """Z uložených snímků nabídky a výsledků spočítá souhrn po sportech. Každý zápas se počítá jednou (poslední nabídka před zápasem vs. jeho výsledky)."""
    import pathlib
    adresar = pathlib.Path(adresar)
    cesta = pathlib.Path(souhrn_cesta) if souhrn_cesta else config.DATA / "tipsport" / "souhrn.json"
    souhrn = {}
    if cesta.exists():
        try:
            souhrn = json.loads(cesta.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            souhrn = {}
    hotove = set(souhrn.get("zpracovano") or [])
    nabidka, analyzy, dny = {}, {}, set()
    for f in sorted(adresar.glob("tipsport_nabidka_*.json.gz")):
        d = _cti(f)
        dny.add(f.name.split("_")[2])
        for k, r in (d.get("zapasy") or {}).items():
            nabidka[k] = r["detail"]
            analyzy[k] = r.get("analyzy") or []
    vysledky = {}
    for f in sorted(adresar.glob("tipsport_vysledky_*.json.gz")):
        vysledky.update((_cti(f).get("zapasy")) or {})
    sporty = souhrn.setdefault("sporty", {})
    analyzy_s = souhrn.setdefault("analyzy", {"rodiny": {}, "pasma_roi": {}, "celkem": _nic(), "aktualni_kurz_pnl": 0.0})
    nove = 0
    for k, v in vysledky.items():
        if k in hotove or k not in nabidka:
            continue
        vyhry = {}
        for t in v.get("tab") or []:
            for o in t.get("o") or []:
                if len(o) > 4:
                    vyhry[o[0]] = bool(o[4])
        if not any(vyhry.values()):                      # zápas bez označeného vítěze: neskončil nebo se nevyhodnotil
            continue
        n = nabidka[k]
        sp = sporty.setdefault(n.get("sport") or "?", {"n": 0, "w": 0, "pnl": 0.0, "impl": 0.0, "rodiny": {}, "pasma": {}, "zapasu": 0})
        sp["zapasu"] += 1
        for t in n.get("tab") or []:
            fam = rodina(t.get("n"))
            for o in t.get("o") or []:
                oid, kurz, akt = o[0], o[2], o[3]
                if not kurz or kurz < 1.05 or kurz > 8 or not akt or oid not in vyhry:
                    continue
                w = vyhry[oid]
                for m, kl in ((sp["rodiny"], fam), (sp["pasma"], _pasmo(kurz))):
                    _pridej(m, kl, kurz, w)
                sp["n"] += 1
                sp["w"] += 1 if w else 0
                sp["pnl"] += (kurz - 1) if w else -1
                sp["impl"] += 1 / kurz
        for a in analyzy.get(k, []):
            opp = [x for x in (a.get("opp") or []) if x in vyhry]
            if len(opp) != len(a.get("opp") or []) or not opp or not a.get("kurz"):
                continue
            w = all(vyhry[x] for x in opp)
            roi = a.get("roi") or 0
            pas = "ROI ≥10 %" if roi >= 10 else "ROI 5–10 %" if roi >= 5 else "ROI <5 %"
            _pridej(analyzy_s["pasma_roi"], pas, a["kurz"], w)
            _pridej(analyzy_s["rodiny"], rodina(a.get("trh")), a["kurz"], w)
            x = analyzy_s["celkem"]
            x["n"] += 1
            x["w"] += 1 if w else 0
            x["pnl"] += (a["kurz"] - 1) if w else -1
            x["impl"] += 1 / a["kurz"]
            analyzy_s["aktualni_kurz_pnl"] += ((a.get("aktualni") or a["kurz"]) - 1) if w else -1
        hotove.add(k)
        nove += 1
    souhrn["zpracovano"] = sorted(hotove)
    souhrn["nabidka"] = {"dny": sorted(dny), "zapasu_v_poslednich_snimcich": len(nabidka),
                         "podle_sportu": {s: sum(1 for x in nabidka.values() if x.get("sport") == s) for s in {x.get("sport") for x in nabidka.values()}}}
    souhrn["aktualizace"] = datetime.date.today().isoformat()
    cesta.parent.mkdir(parents=True, exist_ok=True)
    cesta.write_text(json.dumps(souhrn, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log(f"   Tipsport: nově vyhodnoceno {nove} zápasů, celkem {len(hotove)}; v nabídce {len(nabidka)} zápasů")
    return souhrn


def nacti_souhrn():
    f = config.DATA / "tipsport" / "souhrn.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def nacti_rucni(zaklad=None):
    """Nejnovější ruční sběr hlavních kurzů (data/tipsport_rucne/<datum>/nabidka.csv): {datum, sporty: {sport: zápasů}, zapasu, zavodu}. Bez souboru prázdný výsledek."""
    import csv
    import pathlib
    z = pathlib.Path(zaklad) if zaklad else config.DATA / "tipsport_rucne"
    try:
        dny = sorted(d for d in z.iterdir() if d.is_dir())
    except OSError:
        return {}
    for d in reversed(dny):
        f = d / "nabidka.csv"
        if not f.exists():
            continue
        sporty = {}
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                sporty[r.get("sport") or "?"] = sporty.get(r.get("sport") or "?", 0) + 1
        zav = 0
        fz = d / "zavody.csv"
        if fz.exists():
            with open(fz, encoding="utf-8") as fh:
                zav = len({r.get("udalost") for r in csv.DictReader(fh)})
        return {"datum": d.name, "sporty": sporty, "zapasu": sum(sporty.values()), "zavodu": zav}
    return {}


def sekce_html(souhrn, min_n=2000, rucni=None):
    """Sekce reportu o Tipsportu: budíky po sportech (vzorek, kalibrace, ROI), rodiny trhů a porovnání analytiků. Bez dat vypíše stav sběru."""
    from .report_prehled import _budik, _e, tis
    ok, bad, acc = "var(--ok)", "var(--bad)", "var(--acc)"
    if not souhrn or not souhrn.get("sporty"):
        nab = (souhrn or {}).get("nabidka") or {}
        ruc = rucni if rucni is not None else nacti_rucni()
        if ruc.get("zapasu"):
            r = [f"<p class='mut'>Sběr Tipsportu se teprve rozbíhá: vyhodnocení čeká na první výsledky. Poslední sebraná nabídka ({_e(ruc['datum'])}): <b>{tis(ruc['zapasu'])}</b> zápasů s hlavními kurzy a "
                 f"<b>{tis(ruc['zavodu'])}</b> závodů a dlouhodobých sázek. Úplné trhy (karty, fauly, hráči…) přijdou až s plným sběrem.</p>",
                 "<div class='w'><table><tr><th>Sport</th><th>Zápasů v nabídce</th></tr>"]
            for sp, n in sorted(ruc["sporty"].items(), key=lambda x: -x[1]):
                r.append(f"<tr><td>{_e(sp)}</td><td>{n}</td></tr>")
            r.append("</table></div>")
            return "".join(r)
        return ("<p class='mut'>Sběr Tipsportu se teprve rozbíhá. "
                + (f"Zatím je v posledních snímcích {tis(nab.get('zapasu_v_poslednich_snimcich', 0))} zápasů, vyhodnocení čeká na první výsledky." if nab else "Zatím nepřišel žádný snímek z domácího PC.") + "</p>")
    out = ["<p class='mut'>Vlastní nabídka a výsledky Tipsportu (sběr z domácího PC, od 6. 12. 2026). Měří se zvlášť od Fortuny, na všech vyhodnocených příležitostech při kurzu 1,05 až 8. "
           f"Budíky: vzorek proti minimu ({tis(min_n)}), rozdíl skutečné a čekané úspěšnosti a ROI při stejném vkladu.</p>"]
    for sport, v in sorted(souhrn["sporty"].items(), key=lambda x: -x[1]["n"]):
        n = v["n"]
        if not n:
            continue
        us, ce, roi = v["w"] / n, v["impl"] / n, v["pnl"] / n
        rozdil = (us - ce) * 100
        b1 = _budik(n / min_n, tis(n), f"vzorek z {tis(min_n)}", ok if n >= min_n else acc)
        b2 = _budik(min(abs(rozdil), 5) / 5, f"{rozdil:+.1f} b.", "skutečná − čekaná", ok if abs(rozdil) < 1 else bad)
        b3 = _budik((roi + 0.15) / 0.30, f"{roi * 100:+.1f} %", "ROI (stejný vklad)", ok if roi > 0 else bad)
        rod = sorted(v["rodiny"].items(), key=lambda x: -x[1]["n"])[:6]
        chips = "".join(f"<span class='chip'>{_e(k)}: <b>{x['n']}</b> · {x['pnl'] / x['n'] * 100:+.0f} %</span>" for k, x in rod if x["n"])
        out.append(f"<div class='bud-karta'><div class='bud-hlava'><h4>{_e(str(sport))}</h4><span class='mut'>{tis(n)} vyhodnocených · {us * 100:.1f} % vyšlo, čekáno {ce * 100:.1f} % · {v.get('zapasu', 0)} zápasů</span></div>"
                   f"<div class='bud-rada'>{b1}{b2}{b3}</div><div class='bud-chips'>{chips}</div></div>")
    a = souhrn.get("analyzy") or {}
    c = a.get("celkem") or {}
    if c.get("n"):
        r = ["<h3>Analytici Tipsportu: sázka podle jejich tipů</h3>",
             f"<p class='mut'>{tis(c['n'])} vyhodnocených analýz: vyšlo {c['w'] / c['n'] * 100:.1f} %, ROI při kurzu zveřejnění <b>{c['pnl'] / c['n'] * 100:+.1f} %</b>, "
             f"při aktuálním kurzu (po zkrácení) <b>{a.get('aktualni_kurz_pnl', 0) / c['n'] * 100:+.1f} %</b>.</p>",
             "<div class='w'><table><tr><th>Skupina</th><th>Tipů</th><th>Vyšlo</th><th>Čekáno</th><th>ROI</th></tr>"]
        for k, x in sorted((a.get("pasma_roi") or {}).items()):
            r.append(f"<tr><td>{_e(k)}</td><td>{x['n']}</td><td>{x['w'] / x['n'] * 100:.0f} %</td><td>{x['impl'] / x['n'] * 100:.0f} %</td><td>{x['pnl'] / x['n'] * 100:+.1f} %</td></tr>")
        for k, x in sorted((a.get("rodiny") or {}).items(), key=lambda y: -y[1]["n"])[:8]:
            r.append(f"<tr><td>{_e(k)}</td><td>{x['n']}</td><td>{x['w'] / x['n'] * 100:.0f} %</td><td>{x['impl'] / x['n'] * 100:.0f} %</td><td>{x['pnl'] / x['n'] * 100:+.1f} %</td></tr>")
        r.append("</table></div>")
        out.append("".join(r))
    return "".join(out)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "zpracuj":
        zdroj = os.environ.get("TIPSPORT_DIR", "/tmp/tipsport_raw")
        stahni_release(zdroj)
        zpracuj(zdroj)
