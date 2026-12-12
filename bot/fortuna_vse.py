"""Žebříček z CELÉ nabídky Fortuny pro sporty a trhy, na které nemáme model (vodní pólo, šipky 180, americký fotbal, volejbal...).

Bez nezávislého modelu nelze poznat hranu: p je jen férová pravděpodobnost trhu (bez marže), takže očekávaný výnos
je zhruba minus marže. Žebříček tedy řadí podle ÚSPĚŠNOSTI (p) při nízkém kurzu, ne podle zisku.
Slouží k tomu, aby ses díval na nejpravděpodobnější výsledky z celé nabídky; stabilní zisk mohou dát jen trhy s modelem
(fotbal, tenis) a ověření v logu (Brier, CLV). Výsledky se proto hlásí odděleně a čestně označené.
"""
from . import engine


PASMA_VYCHOZI = [
    {"id": "1.30", "od": 1.30, "do": 1.49, "min_p": 0.60, "min_p_slabsi": 0.54, "na_sport": 2},
    {"id": "1.50", "od": 1.50, "do": 1.79, "min_p": 0.52, "min_p_slabsi": 0.48, "na_sport": 1},
    {"id": "1.80", "od": 1.80, "do": 3.00, "min_p": 0.42, "min_p_slabsi": 0.38, "na_sport": 1},
]


def pasma(cfg):
    """Pásma kurzu z `fortuna.univerzalni.pasma` (od kurzu 1.30 / 1.50 / 1.80; vyšší pásmo = vyšší riziko)."""
    u = (cfg.get("fortuna") or {}).get("univerzalni") or {}
    return u.get("pasma") or PASMA_VYCHOZI


def nejpravdepodobnejsi(zapasy, cfg, n=None):
    """Pro každé pásmo kurzu a KAŽDÝ sport nejlepší kandidáti (až `na_sport`, max 1 na zápas a pásmo).
    Sport bez kandidáta nad `min_p` dostane v pásmu nejlepšího nad `min_p_slabsi`. Každý výběr nese `pasmo` (id pásma)."""
    u = (cfg.get("fortuna") or {}).get("univerzalni") or {}
    max_marze = float(u.get("max_marze", 0.10))
    out = []
    for ps in pasma(cfg):
        na_sport, kmin, kmax = int(ps.get("na_sport", 2)), float(ps["od"]), float(ps["do"])
        min_p, min_p2 = float(ps["min_p"]), float(ps.get("min_p_slabsi", ps["min_p"]))
        kand = []
        for z in zapasy:
            for t in [t_ for t_ in z.get("dvou") or [] if not t_.get("x")]:
                kurzy = [k for _, k in t["o"]]
                marze = sum(1 / k for k in kurzy) - 1
                if not (0 <= marze <= max_marze):
                    continue                                   # divný trh (půlené linie, chybějící strana) nebo drahá marže
                p = engine.no_vig_power(kurzy)
                for (jm, k), pi in zip(t["o"], p):
                    if kmin <= k <= kmax and pi >= min_p2:
                        kand.append({"sport": z.get("sport"), "zapas": z.get("nazev"), "start": z.get("start"), "liga": z.get("turnaj"),
                                     "trh": t["n"], "vyber": jm, "kurz": k, "p": round(pi, 4), "marze": round(marze, 4), "pasmo": ps.get("id", str(kmin))})
        kand.sort(key=lambda c: (-c["p"], c["marze"]))
        podle = {}
        for c in kand:
            podle.setdefault(c["sport"], []).append(c)
        for sp, lst in podle.items():
            silne = [c for c in lst if c["p"] >= min_p]
            vyb, zap = [], set()
            for c in (silne or lst[:1]):
                if len(vyb) >= na_sport:
                    break
                if c["zapas"] not in zap:
                    vyb.append(c)
                    zap.add(c["zapas"])
            out += vyb
    out.sort(key=lambda c: (-c["p"], c["marze"]))
    return out if n is None else out[:int(n)]


def text(univ):
    """WhatsApp: nejlepší výběr z každého sportu (jeden řádek na sport), seřazeno podle pravděpodobnosti."""
    if not univ:
        return []
    videno, radky = set(), []
    for c in univ:
        if c["sport"] in videno:
            continue
        videno.add(c["sport"])
        radky.append(f"• {c['sport']}: {c['zapas']} – {c['vyber']} ({c['trh']}) kurz {c['kurz']}, od {c.get('sazej_od', c['kurz'])}, p {c['p'] * 100:.0f} %"
                     + (f", důvěra {c['duvera']}/10" if c.get("duvera") else ""))
    return ["", f"📋 *Nejpravděpodobnější podle sportů* ({len(radky)} sportů, bez modelu, jen férová p trhu)"] + radky
