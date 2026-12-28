"""Kontext tipu (zranění, změna na lavičce, motivace, pozice v tabulce) pro pozdější učení.
Ke každé zalogované sázce se uloží, co o ní řekla ověřovací analýza (data/kontext.csv, klíč = id sázky z nohy.csv).
Po dostatku vyhodnocených sázek `python -m bot.kontext` porovná úspěšnost podle jednotlivých znaků proti očekávané p."""
import csv
import pathlib
import sys

CESTA = pathlib.Path(__file__).resolve().parent.parent / "data" / "kontext.csv"
POLE = ["id", "datum", "sport", "verdikt", "duvera_gemini", "zraneni_vyber", "zraneni_soupere", "zmena_na_lavicce",
        "motivace_vyber", "motivace_soupere", "pozice_vyber", "pozice_soupere", "zdroj", "absence"]
ZNAKY = ["verdikt", "zraneni_vyber", "zraneni_soupere", "zmena_na_lavicce", "motivace_vyber", "motivace_soupere"]


def _radek(i, datum, n):
    a = n.get("analyza") or {}
    k = a.get("kontext") or {}
    return {"id": i, "datum": datum, "sport": n.get("sport") or "", "verdikt": a.get("verdikt") or "",
            "duvera_gemini": a.get("duvera_gemini") or "", "zraneni_vyber": k.get("zraneni_vyber") or "",
            "zraneni_soupere": k.get("zraneni_soupere") or "", "zmena_na_lavicce": k.get("zmena_na_lavicce") or "",
            "motivace_vyber": k.get("motivace_vyber") or "", "motivace_soupere": k.get("motivace_soupere") or "",
            "pozice_vyber": k.get("pozice_vyber") or "", "pozice_soupere": k.get("pozice_soupere") or "",
            "zdroj": str(k.get("zdroj") or "")[:120],
            "absence": " | ".join(str(x)[:60] for x in (k.get("absence") or [])[:8]) if isinstance(k.get("absence"), list) else ""}


def nacti():
    if not CESTA.exists():
        return {}
    with open(CESTA, encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def zapis(datum, nove):
    """nove = [(id_sázky, sázka_s_analyzou)]; existující id se nepřepisují, jen doplní prázdné znaky."""
    mam = nacti()
    for i, n in nove:
        r = _radek(i, datum, n)
        if i in mam:
            for kl, v in r.items():
                if v and not mam[i].get(kl):
                    mam[i][kl] = v
        else:
            mam[i] = r
    CESTA.parent.mkdir(parents=True, exist_ok=True)
    with open(CESTA, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=POLE)
        w.writeheader()
        w.writerows(mam.values())


def uceni(min_n=30):
    """Úspěšnost vs. očekávaná p podle každého znaku kontextu. Vrací řádky textu."""
    from . import vyhodnoceni
    kon = nacti()
    radky = [r for r in vyhodnoceni.nacti() if r["vysledek"] in ("1", "0") and r["id"] in kon]
    out = [f"Vyhodnoceno s kontextem: {len(radky)}"]
    for znak in ZNAKY:
        sk = {}
        for r in radky:
            sk.setdefault(kon[r["id"]].get(znak) or "(prázdné)", []).append(r)
        for hod, rs in sorted(sk.items(), key=lambda x: -len(x[1])):
            n = len(rs)
            if n < min_n:
                continue
            h = sum(r["vysledek"] == "1" for r in rs) / n
            e = sum(float(r["p"]) for r in rs) / n
            roi = sum(float(r["kurz"]) - 1 if r["vysledek"] == "1" else -1 for r in rs) / n
            out.append(f"{znak:18s} {hod:16s} n={n:4d} trefa {h * 100:5.1f} % čekáno {e * 100:5.1f} % ROI {roi * 100:+5.1f} %")
    return out


if __name__ == "__main__":
    print("\n".join(uceni(int(sys.argv[1]) if len(sys.argv) > 1 else 30)))
