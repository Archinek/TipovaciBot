"""Prediktory modelu: co bot už používá, co měří a co mu ještě chybí (grafický přehled pro stránku Učení bota).

Každý prediktor má stav (chybí → sbírá se → měří se → v modelu) a, pokud jde spočítat, skutečný podíl (kolik dat je k dispozici).
Čísla se počítají ze souborů v data/, nic se nedomýšlí: kde se podíl spočítat nedá, ukáže se jen stav.
"""
import csv

from . import config

STAVY = ["chybí", "sbírá se", "měří se", "v modelu"]
KANCELARE_PLAN = ["Fortuna", "Tipsport", "Chance", "Betano", "Synottip", "Allwyn"]


def _clv():
    f = config.DATA / "bety.csv"
    try:
        rows = list(csv.DictReader(open(f, encoding="utf-8")))
    except Exception:
        return 0, 0
    return sum(1 for r in rows if r.get("closing_fair_p")), len(rows)


def _segmenty(u):
    c = {"ověřeno": 0, "kandidát": 0, "jiné": 0}
    for v in ((u or {}).get("segmenty") or {}).values():
        c[v["stav"] if v["stav"] in c else "jiné"] += 1
    return c


def seznam(u, kal=None, ts=None):
    """[{nazev, popis, stav, frac, text}] pro každý prediktor."""
    kal = kal or {}
    out = []
    pouz = sum(1 for z in kal.values() if z.get("pouzit"))
    out.append({"nazev": "Kalibrace po sportech", "popis": "opravuje, že trh je mírně příliš krajní (favorité vyhrávají o něco méně)",
                "stav": "v modelu" if pouz else ("měří se" if kal else "sbírá se"), "frac": pouz / len(kal) if kal else None,
                "text": f"{pouz} z {len(kal)} sportů má ověřenou kalibraci" if kal else "málo dat"})
    s = _segmenty(u)
    tot = sum(s.values())
    out.append({"nazev": "Liga a pásmo kurzu", "popis": "kde se trh systematicky mýlí podle sportu, trhu a kurzu",
                "stav": "měří se" if tot else "sbírá se", "frac": (s["ověřeno"] + s["kandidát"]) / tot if tot else None,
                "text": f"{s['ověřeno']} ověřeno, {s['kandidát']} kandidátů z {tot} segmentů"})
    a, b = _clv()
    out.append({"nazev": "Pohyb kurzu (CLV)", "popis": "jestli kurz po naší sázce šel s námi; nejrychlejší důkaz edge",
                "stav": "sbírá se", "frac": a / b if b else None, "text": f"uzavírací kurz u {a} z {b} sázek"})
    mer = 1 + (1 if ts and ts.get("vyhodnoceno") else 0)
    out.append({"nazev": "Rozdíl mezi kancelářemi", "popis": "velký rozptyl značí chybu, nebo informaci, kterou jedna kancelář zná dřív",
                "stav": "sbírá se", "frac": mer / len(KANCELARE_PLAN),
                "text": f"měřeno {mer} z {len(KANCELARE_PLAN)} kanceláří ({', '.join(KANCELARE_PLAN[:mer])})"})
    out.append({"nazev": "Zranění a sestavy", "popis": "největší slepé místo; před sázkou znovu ověřit absence a u výpadků klíčových hráčů sázku vyřadit nebo snížit",
                "stav": "chybí", "frac": 0.0, "text": "bot zatím nemá strukturovaná data; jen text analýzy"})
    out.append({"nazev": "Odpočinek a back-to-back", "popis": "basketbal a hokej; jde dopočítat z výsledků zápasů",
                "stav": "chybí", "frac": 0.0, "text": "ještě se nepočítá"})
    out.append({"nazev": "Domácí prostředí a forma (Elo)", "popis": "kontrola, jestli trh někde systematicky chybuje; čekaný přínos je malý",
                "stav": "chybí", "frac": 0.0, "text": "ještě se nepočítá"})
    return out


def _e(x):
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;")


def _donut(p, barva):
    c = 2 * 3.14159265 * 40
    p = max(0.0, min(1.0, p or 0.0))
    return (f"<svg class='donut' viewBox='0 0 100 100'><circle cx='50' cy='50' r='40' fill='none' stroke='#2a3441' stroke-width='11'/>"
            f"<circle cx='50' cy='50' r='40' fill='none' stroke='{barva}' stroke-width='11' stroke-dasharray='{c * p:.1f} {c:.1f}' stroke-linecap='round' transform='rotate(-90 50 50)'/>"
            f"<text x='50' y='57' text-anchor='middle' class='dn'>{p * 100:.0f} %</text></svg>")


def html(u, kal=None, ts=None):
    barvy = {"chybí": "#e0584b", "sbírá se": "#5aa9ff", "měří se": "#e0b341", "v modelu": "#34c76b"}
    karty = []
    for p in seznam(u, kal, ts):
        i = STAVY.index(p["stav"])
        kroky = "".join(f"<span class='chip{' on' if j == i else ''}'>{_e(st)}</span>" for j, st in enumerate(STAVY))
        d = _donut(p["frac"], barvy[p["stav"]]) if p["frac"] is not None else ""
        karty.append(f"<div class='kol'><div class='kn'>{_e(p['nazev'])}</div>{d}<div class='kz'>{_e(p['text'])}</div>"
                     f"<div class='mut'>{_e(p['popis'])}</div><div class='bud-chips'>{kroky}</div></div>")
    return ("<h3>Prediktory modelu</h3><p class='mut'>Co bot při tipování zohledňuje a co mu zatím chybí. Koláč ukazuje, kolik dat už je k dispozici; "
            "stav říká, jestli se prediktor teprve sbírá, měří, nebo už mění pravděpodobnost v modelu.</p>"
            f"<div class='kolace'>{''.join(karty)}</div>")


def ligy(rows, top=20, cil=2000):
    """Podle (sport, liga): unikátní vyhodnocené zápasy (sázky na jeden zápas jsou závislé) a počet dnů dat; nejlidnatější ligy napřed."""
    import collections
    g = collections.defaultdict(lambda: {"z": set(), "dny": set()})
    for r in rows:
        if r.get("vysledek") in ("0", "1") and r.get("liga"):
            x = g[(r["sport"], r["liga"])]
            x["z"].add((r["zapas"], (r.get("start") or "")[:10]))
            x["dny"].add(r["datum"])
    out = []
    for (sport, liga), x in g.items():
        out.append({"sport": sport, "liga": liga, "zapasu": len(x["z"]), "dny": len(x["dny"])})
    out.sort(key=lambda v: -v["zapasu"])
    return out[:top], len(out), sum(1 for v in out if v["zapasu"] >= cil)


def potrebny_vzorek(odchylka_pb, sd=0.45, z=3.0):
    """Kolik nezávislých zápasů je potřeba, aby se odchylka úspěšnosti od čekané (v procentních bodech) lišila od šumu o `z` směrodatných odchylek."""
    return int(round((z * sd / (odchylka_pb / 100.0)) ** 2))


def ligy_html(rows, cil=2000):
    horni, celkem, splnilo = ligy(rows, cil=cil)
    if not horni:
        return ""
    sk = "".join(f"<tr><td>{o} procentní body</td><td>{potrebny_vzorek(o):,}".replace(",", " ") + " zápasů</td></tr>" for o in (3, 2, 1))
    tr = ""
    for v in horni:
        den = v["zapasu"] / max(1, v["dny"])
        eta = "splněno" if v["zapasu"] >= cil else (f"asi {int((cil - v['zapasu']) / den)} dní" if den > 0 else "—")
        tr += (f"<tr><td>{_e(v['sport'].capitalize())}</td><td>{_e(v['liga'])}</td><td>{v['zapasu']}</td>"
               f"<td><div class='bar'><i style='width:{min(100, v['zapasu'] / cil * 100):.0f}%'></i></div></td><td>{_e(eta)}</td></tr>")
    uvod = (f"(ne sázky). Z {celkem} lig jich {cil:,} zápasů".replace(",", " ") + f" zatím dosáhlo {splnilo}"
            + (", proto liga zatím nedostane vlastní úpravu modelu; sdílí kalibraci sportu.</p>" if not splnilo else ".</p>"))
    return ("<h3>Vzorek podle ligy</h3><p class='mut'>Úroveň sportu nestačí: každá liga se chová jinak a ve sportu je jich desítky. Počítají se nezávislé vyhodnocené zápasy "
            + uvod +
            "<div class='w'><table><tr><th>Sport</th><th>Liga</th><th>Zápasů</th><th>Postup</th><th>Odhad do cíle</th></tr>" + tr + "</table></div>"
            "<h4>Kolik zápasů je potřeba</h4><p class='mut'>Aby šlo s jistotou (3 směrodatné odchylky) odlišit odchylku trhu od náhody:</p>"
            f"<div class='w'><table><tr><th>Odchylka od trhu</th><th>Potřebný vzorek</th></tr>{sk}</table></div>")
