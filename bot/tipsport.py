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
