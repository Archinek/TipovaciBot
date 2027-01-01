"""Ověření cizího (ručně složeného) tiketu: čísla spočítá bot, fakta ze světa ověří Gemini.

Použití (GitHub Actions: workflow "Ověř tiket", nebo lokálně):
  python -m bot.overit_tiket "Detroit - Carolina|Neprohra Carolina|1.20|hokej; Ottawa - Pittsburgh|Neprohra Ottawa|1.30|hokej" --vklad 214.19 --cashout 197.05

Noha = `zápas|sázka|kurz[|sport[|start]]`, nohy se oddělují středníkem nebo novým řádkem.

Pravidlo jako jinde v botovi: ČÍSLA (pravděpodobnost, EV) počítá kód z kurzů, Gemini je NESMÍ měnit. Gemini dohledá jen tvrdá fakta
(zranění, brankář, sestava, program, začátek zápasu) a řekne, jestli kurz s fakty nesedí. Pravděpodobnost z trhu NENÍ ověřený model:
je to kurz po odečtení odhadnuté marže (výchozí 4,5 % na nohu), tedy cena trhu, ne výhoda.
"""
import argparse
import json
import os
import re
import sys

from . import config, kriteria, rozhodci

MARZE = 0.045            # odhad marže na jednu nohu; skutečná marže se mezi trhy liší (2cestné ~3-5 %, 3cestné a handicapy víc)
VERDIKTY = ("OK", "NEJISTE", "VETO")


def parsuj(text):
    """'zápas|sázka|kurz[|sport[|start]]' po jedné noze (středník nebo nový řádek) -> seznam slovníků."""
    nohy = []
    for i, kus in enumerate(x.strip() for x in re.split(r"[;\n]", text or "") if x.strip()):
        p = [s.strip() for s in kus.split("|")]
        if len(p) < 3:
            raise ValueError(f"Noha {i + 1} ('{kus}'): chybí pole, čekám 'zápas|sázka|kurz[|sport[|start]]'")
        try:
            kurz = float(p[2].replace(",", "."))
        except ValueError:
            raise ValueError(f"Noha {i + 1}: kurz '{p[2]}' není číslo")
        if kurz <= 1.0:
            raise ValueError(f"Noha {i + 1}: kurz musí být větší než 1")
        nohy.append({"id": f"n{i + 1}", "zapas": p[0], "vyber": p[1], "kurz": kurz,
                     "sport": p[3] if len(p) > 3 and p[3] else "?", "start": p[4] if len(p) > 4 else ""})
    if not nohy:
        raise ValueError("Tiket nemá žádnou nohu")
    return nohy


def cisla(nohy, vklad=None, cashout=None, marze=MARZE):
    """Spočítá z kurzů: p každé nohy bez marže, p celého tiketu, EV a rozpětí při jiné marži. Gemini do toho nezasahuje."""
    for n in nohy:
        n["p"] = min(0.99, (1 / n["kurz"]) / (1 + marze))
    kurz = 1.0
    p = 1.0
    for n in nohy:
        kurz *= n["kurz"]
        p *= n["p"]
    out = {"kurz": kurz, "p": p, "ev": p * kurz - 1, "hranice": 1 / kurz, "marze": marze, "nohy": len(nohy)}
    # citlivost na marži (3 % / 6 %): ukazuje, jak moc závěr závisí na odhadu marže
    out["ev_rozpeti"] = [round(((1 / (1 + m)) ** len(nohy)) - 1, 4) for m in (0.03, 0.06)]
    if vklad:
        out["vklad"] = float(vklad)
        out["mozna_vyhra"] = float(vklad) * kurz
        out["ocekavana_ztrata_kc"] = float(vklad) * out["ev"]
    if vklad and cashout:
        out["p_z_cashoutu"] = float(cashout) / (float(vklad) * kurz)   # tolik šance si v ceně cashoutu účtuje Tipsport (včetně své marže)
    return out


def linie_trestu(vyber):
    """Z textu sázky vytáhne linii trestů ('>5.5 dvouminutových trestů' -> 5.5), jinak None."""
    t = (vyber or "").lower()
    m = re.search(r"(\d+[.,]5)\D{0,25}trest", t) or re.search(r"trest\w*\D{0,14}(\d+[.,]5)", t)
    return float(m.group(1).replace(",", ".")) if m else None


def doplni_rozhodci(nohy, stahovac=None):
    """U hokejových noh zkusí dohledat rozhodčí (Scouting The Refs). Selhání nevadí, noha prostě zůstane bez nich."""
    for n in nohy:
        if n["sport"].lower() not in ("hokej", "nhl", "?"):
            continue
        r = rozhodci.rozhodci_pro_zapas(n["zapas"]) if stahovac is None else rozhodci.rozhodci_pro_zapas(n["zapas"], stahovac=stahovac)
        if r:
            n["rozhodci"] = rozhodci.radek(r, linie_trestu(n["vyber"]))


def _prompt(nohy):
    polozky = []
    for n in nohy:
        try:
            veto_k, kontext_k = kriteria.pro_prompt(n["sport"], {})
        except Exception:
            veto_k, kontext_k = [], []
        polozky.append({"id": n["id"], "zapas": n["zapas"], "sazka": n["vyber"], "kurz": n["kurz"], "sport": n["sport"],
                        "start": n["start"], "rozhodci_z_tabulky": n.get("rozhodci", ""), "veto_kontroly": veto_k, "kontext_navic": kontext_k})
    return (
        "Jsi striktní faktický auditor rizik před sportovní sázkou. Tiket složil člověk ručně. Čísla (pravděpodobnost, očekávaná "
        "hodnota) už spočítal kód z kurzů, NEPŘEPOČÍTÁVEJ je a neodhaduj pravděpodobnosti. "
        "TVŮJ ÚKOL: přes Google Search dohledej ke dnešnímu dni jen ověřitelná fakta ke KAŽDÉ noze:\n"
        "- zranění a absence klíčových hráčů, očekávaný brankář / nadhazovač / rozehrávač,\n"
        "- druhý zápas v řadě (back-to-back), cestování, odpočinek, motivace (play-off, nic nehrající tým),\n"
        "- potvrzený začátek zápasu, případné změny rozhodčího,\n"
        "- je-li sázka závislá na trestech, faulech nebo počtu gólů: přidělení rozhodčí a jejich průměr trestů na zápas, průměrný počet trestů (přesilovek) obou týmů a jejich souhrnné góly na zápas v této sezóně.\n"
        "Verdikt noze: VETO = potvrzené zranění nebo změna, která zásadně mění cenu; OK = nic takového; NEJISTE = nedohledatelné.\n"
        "U každé nohy napiš také 'sedi_kurz': ANO / NE / NEJISTE = odpovídá kurz zjištěným faktům (např. je favorit oslabený absencemi)? "
        "Nevymýšlej fakta, uváděj jména a čísla, česky, bez frází.\n"
        'Odpověz POUZE čistým JSON bez Markdownu: {"vysledky":[{"id":"n1","verdikt":"OK|NEJISTE|VETO","sedi_kurz":"ANO|NE|NEJISTE",'
        '"duvod":"max 200 znaků","kontext":"max 300 znaků ověřených faktů, nebo prázdné"}],'
        '"celkem":"max 300 znaků: souvislosti mezi nohami (stejná liga, stejný den, korelace) a největší riziko tiketu"}\n\n'
        "NOHY:\n" + json.dumps(polozky, ensure_ascii=False)
    )


def over_gemini(nohy):
    """-> (slovník id -> výsledek, text 'celkem'). Bez klíče nebo při chybě vrací NEOVERENO u všech nohou."""
    vysl = {n["id"]: {"verdikt": "NEOVERENO", "sedi_kurz": "NEJISTE", "duvod": "Kontrola Gemini neproběhla.", "kontext": ""} for n in nohy}
    klic = config.env("GEMINI_API_KEY")
    if not klic:
        print("⚠️ GEMINI_API_KEY není nastaven, ověření faktů přeskočeno.")
        return vysl, ""
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=klic)
    except Exception as e:
        print(f"⚠️ Gemini nelze inicializovat: {e}")
        return vysl, ""
    for model in config.gemini_modely():
        try:
            print(f"🔎 Ověřuji {len(nohy)} nohou, model {model} (limit 300 s)...")
            r = config.s_limitem(lambda: client.models.generate_content(
                model=model, contents=_prompt(nohy), config=types.GenerateContentConfig(tools=[{"google_search": {}}])), 300)
            t = r.text or ""
            data = json.loads(t[t.find("{"): t.rfind("}") + 1])
            for v in data.get("vysledky", []):
                if v.get("id") in vysl and v.get("verdikt") in VERDIKTY:
                    vysl[v["id"]] = {"verdikt": v["verdikt"], "sedi_kurz": str(v.get("sedi_kurz", "NEJISTE")),
                                     "duvod": str(v.get("duvod", ""))[:240], "kontext": str(v.get("kontext", ""))[:340]}
            return vysl, str(data.get("celkem", ""))[:340]
        except Exception as e:
            print(f"⚠️ Ověření přes {model} selhalo: {type(e).__name__}: {str(e)[:150]}")
    return vysl, ""


def zprava(nohy, c, vysl, celkem):
    r = ["# Ověření tiketu", "", "| Noha | Kurz | p z trhu | Gemini | Sedí kurz |", "|---|---|---|---|---|"]
    for n in nohy:
        v = vysl[n["id"]]
        r.append(f"| {n['zapas']}: {n['vyber']} | {n['kurz']:.2f} | {n['p']:.0%} | {v['verdikt']} | {v['sedi_kurz']} |")
    r += ["", "## Fakta od Gemini (Google Search)"]
    for n in nohy:
        v = vysl[n["id"]]
        r.append(f"- **{n['zapas']}** ({v['verdikt']}): {v['duvod']} {v['kontext']}".rstrip())
    if any(n.get("rozhodci") for n in nohy):
        r += ["", "## Rozhodčí (Scouting The Refs, počítá kód)"]
        r += [f"- **{n['zapas']}**: {n['rozhodci']}" for n in nohy if n.get("rozhodci")]
    if celkem:
        r += ["", f"**Souvislosti a hlavní riziko:** {celkem}"]
    r += ["", "## Čísla (počítá kód z kurzů, ne Gemini)",
          f"- Celkový kurz **{c['kurz']:.2f}**, hranice zisku {c['hranice']:.0%}, šance na výhru z trhu **{c['p']:.0%}** (marže {c['marze']:.1%} na nohu).",
          f"- Očekávaná návratnost **{c['ev']:+.0%}** (při marži 3 % {c['ev_rozpeti'][0]:+.0%}, při 6 % {c['ev_rozpeti'][1]:+.0%})."]
    if "vklad" in c:
        r.append(f"- Vklad {c['vklad']:.2f} Kč, možná výhra {c['mozna_vyhra']:.2f} Kč, očekávaná ztráta/zisk {c['ocekavana_ztrata_kc']:+.0f} Kč.")
    if "p_z_cashoutu" in c:
        r.append(f"- Cashout odpovídá šanci {c['p_z_cashoutu']:.0%} (včetně marže Tipsportu).")
    r += ["", "_Pravděpodobnost z trhu není ověřený model, je to cena trhu bez odhadnuté marže. Jeden výsledek nic nedokazuje._"]
    return "\n".join(r)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ověří ručně složený tiket")
    ap.add_argument("nohy", help="zápas|sázka|kurz[|sport[|start]]; oddělené středníkem")
    ap.add_argument("--vklad", type=float, default=None)
    ap.add_argument("--cashout", type=float, default=None)
    ap.add_argument("--marze", type=float, default=MARZE)
    a = ap.parse_args(argv)
    nohy = parsuj(a.nohy)
    c = cisla(nohy, a.vklad, a.cashout, a.marze)
    doplni_rozhodci(nohy)
    vysl, celkem = over_gemini(nohy)
    text = zprava(nohy, c, vysl, celkem)
    print(text)
    cil = os.environ.get("GITHUB_STEP_SUMMARY")
    if cil:
        with open(cil, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
