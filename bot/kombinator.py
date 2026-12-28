"""Kombinátor (typ sázky KOM u Tipsportu): návrh skupin z tipů s ověřením OK a přesný výpočet výplat.

Jak KOM funguje (Herní plán Tipsportu § 7, ověřeno na vlastním tiketu):
  * příležitosti se dělí do skupin A, B, C, ... (2–15 skupin); skupina s více příležitostmi je AKO (musí vyjít všechny),
  * z N skupin vznikají kombinace po k skupinách (k = 1..N), vklad se zadává zvlášť pro každý typ kombinace (na jednu kombinaci),
  * výplata = součet výher všech kombinací, ve kterých vyšly všechny skupiny.
Při stejném vkladu s na všechny kombinace je výplata s·(Π(1+kurz_i vyšlých skupin) − 1); s vkladem jen na kombinace po k a více
skupinách je to s·Σ_{j≥k} e_j(kurzy vyšlých skupin) (e_j = elementární symetrický polynom).
Maximální čistá výhra na sázku/Tiket je 10 mil. Kč (Herní plán § 8), sázka s vyšší možnou výhrou se nepřijímá.

Modul je jen návrh: sázku nevkládá nikdo kromě uživatele. Kombinátor nemění očekávanou návratnost (každá noha má záporný očekávaný
výnos o marži), mění jen rozložení rizika, proto se vždy uvádí návratnost a pravděpodobnost, že tiket vrátí aspoň vklad.
"""
import csv
import datetime
import itertools
import json
import math
import re

from . import config

VYCHOZI = {
    "zapnuto": True,
    "min_duvera_gemini": 7,          # po úpravě podle absencí (analyza.uprav_podle_absenci); 6 a méně se do KOM nebere
    "min_p": 0.55,
    "min_kurz": 1.15,                # odhad kurzu Tipsportu u jedné nohy
    "max_kurz": 2.20,
    "tipsport_srazka": 0.12,         # odhad Tipsport kurzu z kurzu Fortuny: 1 + (k-1)*(1-srazka)
    "min_kurz_skupiny": 1.25,        # nižší nohy se párují do AKO skupin
    "vyloucene_sporty": ["sipky", "dota2", "bandy", "bojove-sporty", "esporty", "counter-strike", "lol"],
    "bez_handicapu": True,           # handicapy jsou podle evidence slabý segment
    "max_na_sport": 2,
    "min_skupin": 4,
    "max_skupin": 7,
    "min_kandidatu": 8,                # aspoň tolik tipů s ověřením OK z různých zápasů
    "min_silnych": 4,                # z nich aspoň tolik s p >= silne_p
    "silne_p": 0.60,
    "bazen": 10,                     # z kolika nejlepších skupin se hledá nejlepší podmnožina
    "jednotka_kc": 10,               # vklad na jednu kombinaci v Kč (doporučení; skutečný vklad určuje uživatel)
    "max_cista_vyhra_kc": 10_000_000,
    # kdy je den vhodný: návratnost, pravděpodobnost návratu vkladu a pravděpodobnost, že tiket nevyplatí nic
    "min_ev": -0.12,
    "min_p_navrat": 0.30,
    "max_p_nic": 0.10,
}

POLE_LOG = ["datum", "vhodny", "skupin", "kmin", "jednotek_vkladu", "ev", "p_navrat", "p_nic", "tiket", "vysledek", "chyb", "vyplata_jednotek"]


def nastaveni(cfg):
    return {**VYCHOZI, **((cfg or {}).get("kombinator") or {})}


def _tip_kurz(k, srazka):
    return 1.0 + (float(k) - 1.0) * (1.0 - srazka)


def _handicap(x):
    return bool(re.search(r"\([+-]\d", x.get("vyber") or "") or "andicap" in (x.get("trh") or ""))


def kandidati(univ, jist, cfg):
    """Tipy s verdiktem OK, jedna noha na zápas (nejpravděpodobnější), bez slabých segmentů a bez absencí s nízkou důvěrou."""
    k = nastaveni(cfg)
    out = {}
    for x in list(univ or []) + list(jist or []):
        a = x.get("analyza") or {}
        if a.get("verdikt") != "OK":
            continue
        try:
            if int(a.get("duvera_gemini")) < int(k["min_duvera_gemini"]):
                continue
        except (TypeError, ValueError):
            continue
        if (x.get("sport") or "") in k["vyloucene_sporty"] or (k["bez_handicapu"] and _handicap(x)):
            continue
        try:
            p, kurz = float(x["p"]), float(x["kurz"])
        except (KeyError, TypeError, ValueError):
            continue
        o = _tip_kurz(kurz, float(k["tipsport_srazka"]))
        if p < float(k["min_p"]) or not (float(k["min_kurz"]) <= o <= float(k["max_kurz"])):
            continue
        z = x.get("zapas")
        if z not in out or p > out[z]["p"]:
            out[z] = {**{kk: vv for kk, vv in x.items() if kk not in ("analyza",)}, "p": p, "o": o, "duvera_gemini": a.get("duvera_gemini")}
    return sorted(out.values(), key=lambda x: -x["p"])


def skupiny(kand, cfg):
    """Nohy s kurzem pod min_kurz_skupiny se páruji (AKO skupina, vyjít musí obě), ostatní jsou samostatné skupiny."""
    k = nastaveni(cfg)
    prah = float(k["min_kurz_skupiny"])
    hi = [c for c in kand if c["o"] >= prah]
    lo = [c for c in kand if c["o"] < prah]
    out = [{"nohy": [c], "p": c["p"], "o": c["o"]} for c in hi]
    pouzite = set()
    for a in lo:                                         # nejpravděpodobnější nízká noha dostane nejlepší dosud volný pár z jiného sportu
        if id(a) in pouzite:
            continue
        for b in lo:
            if b is a or id(b) in pouzite or b["sport"] == a["sport"]:
                continue
            pouzite |= {id(a), id(b)}
            out.append({"nohy": [a, b], "p": a["p"] * b["p"], "o": a["o"] * b["o"]})
            break
    return out


def _e(os_):
    """Elementární symetrické polynomy e_0..e_n z kurzů vyšlých skupin."""
    e = [1.0] + [0.0] * len(os_)
    for o in os_:
        for j in range(len(os_), 0, -1):
            e[j] += e[j - 1] * o
    return e


def vyhodnot_navrh(sk, kmin, jednotka=1.0):
    """Přesné rozdělení výplat: všech 2^N možných výsledků skupin. Vklad 1 jednotka na každou kombinaci po k >= kmin skupinách."""
    n = len(sk)
    cena = sum(math.comb(n, j) for j in range(kmin, n + 1))
    ev_sum = p_navrat = p_nic = 0.0
    chyby = {j: {"min": None, "max": None, "p": 0.0} for j in range(n + 1)}
    for maska in range(1 << n):
        pr, os_ = 1.0, []
        for i, g in enumerate(sk):
            if maska >> i & 1:
                pr *= g["p"]
                os_.append(g["o"])
            else:
                pr *= 1 - g["p"]
        e = _e(os_)
        vyplata = sum(e[j] for j in range(kmin, len(os_) + 1))
        ev_sum += pr * vyplata
        if vyplata >= cena - 1e-9:
            p_navrat += pr
        if vyplata == 0:
            p_nic += pr
        c = chyby[n - len(os_)]
        c["p"] += pr
        c["min"] = vyplata if c["min"] is None else min(c["min"], vyplata)
        c["max"] = vyplata if c["max"] is None else max(c["max"], vyplata)
    top = chyby[0]["max"]
    return {
        "skupin": n, "kmin": kmin, "jednotek": cena, "ev": ev_sum / cena - 1, "p_navrat": p_navrat, "p_nic": p_nic,
        "p_vse": chyby[0]["p"], "max_vyplata": top * jednotka, "cena_kc": cena * jednotka,
        "rozpis_chyb": [{"chyb": j, "min": v["min"] * jednotka, "max": v["max"] * jednotka, "p": v["p"]} for j, v in chyby.items()],
        "typy": [{"k": j, "pocet": math.comb(n, j), "vklad": jednotka} for j in range(kmin, n + 1)],
    }


def _bazen(sk, k):
    """Z nabídky skupin vybere zásobu pro hledání: nejpravděpodobnější a nejvýnosnější, nejvýš max_na_sport nohou z jednoho sportu."""
    pocet = int(k["bazen"])
    razene = []
    for klic in (lambda g: -g["p"], lambda g: -(g["p"] * g["o"])):
        razene += sorted(sk, key=klic)[: pocet // 2 + 1]
    videno, out = set(), []
    for g in razene:
        kl = tuple(sorted(n["zapas"] for n in g["nohy"]))
        if kl not in videno:
            videno.add(kl)
            out.append(g)
    return out[:pocet]


def _omezeni_sport(sk, max_na_sport):
    pocty = {}
    for g in sk:
        for n in g["nohy"]:
            pocty[n["sport"]] = pocty.get(n["sport"], 0) + 1
    return all(v <= max_na_sport for v in pocty.values())


def navrhni(univ, jist, cfg):
    """-> {'vhodny': bool, 'duvod': str, 'kandidatu': int, 'tiket': {...}|None}. Nikdy nevyhodí výjimku kvůli datům."""
    k = nastaveni(cfg)
    if not k["zapnuto"]:
        return {"vhodny": False, "duvod": "Kombinátor je vypnutý.", "kandidatu": 0, "tiket": None}
    kand = kandidati(univ, jist, cfg)
    if len(kand) < int(k["min_kandidatu"]):
        return {"vhodny": False, "duvod": f"Málo tipů s ověřením OK ({len(kand)}, potřeba aspoň {k['min_kandidatu']}).", "kandidatu": len(kand), "tiket": None}
    silnych = sum(1 for c in kand if c["p"] >= float(k["silne_p"]))
    if silnych < int(k["min_silnych"]):
        return {"vhodny": False, "duvod": f"Málo silných tipů (p ≥ {float(k['silne_p']) * 100:.0f} %): {silnych}, potřeba aspoň {k['min_silnych']}.", "kandidatu": len(kand), "tiket": None}
    sk = _bazen(skupiny(kand, cfg), k)
    jednotka = float(k["jednotka_kc"])
    nejlepsi = None
    for n in range(int(k["min_skupin"]), min(int(k["max_skupin"]), len(sk)) + 1):
        for comb in itertools.combinations(range(len(sk)), n):
            g = [sk[i] for i in comb]
            if not _omezeni_sport(g, int(k["max_na_sport"])):
                continue
            for kmin in range(max(1, n - 3), n + 1):
                v = vyhodnot_navrh(g, kmin, jednotka)
                if v["max_vyplata"] - v["cena_kc"] > float(k["max_cista_vyhra_kc"]):
                    continue
                splnuje = v["ev"] >= float(k["min_ev"]) and v["p_navrat"] >= float(k["min_p_navrat"]) and v["p_nic"] <= float(k["max_p_nic"])
                klic = (splnuje, v["ev"], v["p_navrat"])
                if nejlepsi is None or klic > nejlepsi[0]:
                    nejlepsi = (klic, g, v)
    if nejlepsi is None:
        return {"vhodny": False, "duvod": "Z dostupných tipů nejde složit tiket v povolených mezích.", "kandidatu": len(kand), "tiket": None}
    (splnuje, _, _), g, v = nejlepsi
    tiket = {**v, "jednotka_kc": jednotka, "skupiny": [{"pismeno": chr(65 + i), "p": x["p"], "o": x["o"], "nohy": [
        {"zapas": n["zapas"], "start": n.get("start"), "sport": n.get("sport"), "liga": n.get("liga"), "trh": n.get("trh"), "vyber": n.get("vyber"),
         "kurz_fortuna": n["kurz"], "kurz_tipsport": round(n["o"], 3), "p": n["p"], "duvera_gemini": n.get("duvera_gemini")} for n in x["nohy"]]} for i, x in enumerate(g)]}
    if splnuje:
        duvod = f"Návratnost {v['ev'] * 100:+.0f} %, tiket vrátí aspoň vklad s pravděpodobností {v['p_navrat'] * 100:.0f} %, nic nevyplatí v {v['p_nic'] * 100:.0f} % případů."
    else:
        duvod = (f"Nejlepší možný návrh má návratnost {v['ev'] * 100:+.0f} %, vklad vrátí s pravděpodobností {v['p_navrat'] * 100:.0f} % a nic nevyplatí v {v['p_nic'] * 100:.0f} % případů "
                 f"(hranice: návratnost nad {float(k['min_ev']) * 100:.0f} %, návrat vkladu aspoň {float(k['min_p_navrat']) * 100:.0f} %, výplata nulová nejvýš {float(k['max_p_nic']) * 100:.0f} %).")
    return {"vhodny": bool(splnuje), "duvod": duvod, "kandidatu": len(kand), "tiket": tiket}


# ------------------------------------------------------------------ evidence a vyhodnocení
def _cesta():
    return config.DATA / "kombinator.csv"


def nacti_log():
    f = _cesta()
    if not f.exists():
        return []
    with f.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _uloz_log(rows):
    f = _cesta()
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=POLE_LOG, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def zaloguj(datum, kom):
    """Zapíše dnešní návrh (jen vhodné dny a nejlepší návrh pro srovnání); jeden řádek na den."""
    t = (kom or {}).get("tiket")
    if not t:
        return False
    rows = [r for r in nacti_log() if r["datum"] != datum]
    rows.append({"datum": datum, "vhodny": int(bool(kom["vhodny"])), "skupin": t["skupin"], "kmin": t["kmin"], "jednotek_vkladu": t["jednotek"],
                 "ev": round(t["ev"], 4), "p_navrat": round(t["p_navrat"], 4), "p_nic": round(t["p_nic"], 4),
                 "tiket": json.dumps([[{"zapas": n["zapas"], "trh": n["trh"], "vyber": n["vyber"], "o": n["kurz_tipsport"]} for n in g["nohy"]] for g in t["skupiny"]], ensure_ascii=False),
                 "vysledek": "", "chyb": "", "vyplata_jednotek": ""})
    _uloz_log(rows)
    return True


def vyhodnot(nohy_rows=None):
    """Doplní výsledek navržených tiketů podle vyhodnocených nohou v data/nohy.csv (datum|zápas|trh|výběr). Vrací počet nově vyhodnocených."""
    if nohy_rows is None:
        from . import vyhodnoceni
        nohy_rows = vyhodnoceni.nacti()
    vys = {(r["datum"], r["zapas"], r["trh"], r["vyber"]): r.get("vysledek") for r in nohy_rows}
    rows, nove = nacti_log(), 0
    for r in rows:
        if r.get("vysledek") != "":
            continue
        try:
            sk = json.loads(r["tiket"])
        except (TypeError, ValueError):
            continue
        stavy = []
        for g in sk:
            s = [vys.get((r["datum"], n["zapas"], n["trh"], n["vyber"]), "") for n in g]
            stavy.append(None if any(x == "" for x in s) else all(x == "1" for x in s))
        if any(x is None for x in stavy):
            continue
        os_ = [math.prod(n["o"] for n in g) for g, ok in zip(sk, stavy) if ok]
        e = _e(os_)
        vyplata = sum(e[j] for j in range(int(r["kmin"]), len(os_) + 1))
        r["chyb"], r["vyplata_jednotek"], r["vysledek"] = len(sk) - len(os_), round(vyplata, 3), round(vyplata / float(r["jednotek_vkladu"]) - 1, 4)
        nove += 1
    if nove:
        _uloz_log(rows)
    return nove


def souhrn():
    """Dosavadní vyhodnocení navržených tiketů (vhodné dny zvlášť)."""
    r = [x for x in nacti_log() if x.get("vysledek") not in ("", None)]
    def agr(rr):
        if not rr:
            return {"n": 0, "navratnost": None, "ocekavano": None}
        return {"n": len(rr), "navratnost": sum(float(x["vysledek"]) for x in rr) / len(rr), "ocekavano": sum(float(x["ev"]) for x in rr) / len(rr)}
    return {"vhodne": agr([x for x in r if x["vhodny"] == "1"]), "vse": agr(r), "navrzeno": len(nacti_log())}
