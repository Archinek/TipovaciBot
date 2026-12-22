"""Evidence a vyhodnocení sázek ze všech sportů (výběr celé nabídky a tikety) podle výsledků z internetu.

Každá doporučená sázka (univerzální výběr + nohy denního tiketu a Pyramidy) se zapíše do data/nohy.csv a další den se podle
skóre vyhodnotí (1 = vyšla, 0 = nevyšla). Trhy, kterým skórem nerozumíme (hráčské statistiky, kombinace...), zůstanou
nevyhodnocené a v souhrnu se vypíše, které to jsou, abychom je mohli doplnit. Souhrn: úspěšnost a kalibrace p po sportech.
"""
import csv
import json
import datetime
import re
import unicodedata

from . import config, vysledky

POLE = ["id", "datum", "sport", "liga", "zapas", "start", "trh", "vyber", "kurz", "p", "zdroj", "skupina", "vysledek", "duvod", "sazej_od", "duvera"]


def _cesta():
    return config.DATA / "nohy.csv"


def nacti():
    f = _cesta()
    if not f.exists():
        return []
    with f.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def uloz(rows):
    f = _cesta()
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=POLE, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _id(datum, n):
    return f"{datum}|{n['zapas']}|{n['trh']}|{n['vyber']}"


def _cesta_tiketu():
    return config.DATA / "tikety_log.json"


def nacti_tikety():
    f = _cesta_tiketu()
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    except ValueError:
        return []


def _zaloguj_tikety(datum, tik):
    """Uloží složení tiketů dne (denní, alternativa, každé kolo Pyramidy) jako seznam id nohou; výsledek tiketu se pak složí z výsledků nohou."""
    if not tik:
        return
    vse = [t for t in nacti_tikety() if t.get("datum") != datum]

    def ulozit(klic, nazev, t):
        if t and t.get("noze"):
            vse.append({"datum": datum, "klic": klic, "nazev": nazev, "kurz": t.get("kurz"), "p": t.get("p"), "prah": t.get("min_celkovy_kurz"),
                        "noze": [_id(datum, n) for n in t["noze"]]})
    ulozit("denni", "Denní tiket", tik.get("denni"))
    ulozit("denni_alt", "Denní tiket (alternativa)", tik.get("denni_alt"))
    for k in tik.get("pyramida") or []:
        ulozit(f"pyr{k['kolo']}", f"Pyramida · kolo {k['kolo']}", k.get("tiket"))
        ulozit(f"pyr{k['kolo']}_alt", f"Pyramida · kolo {k['kolo']} (alternativa)", k.get("alt"))
    _cesta_tiketu().parent.mkdir(parents=True, exist_ok=True)
    _cesta_tiketu().write_text(json.dumps(vse[-2000:], ensure_ascii=False), encoding="utf-8")


def zaloguj(datum, univ, tik, jist=None, vd=None, fild=None):
    """Zapíše nové sázky (univ + nohy tiketů + Value drop + Fildův tip); stejná sázka ve více kategoriích se zapíše jednou, skupiny se spojí."""
    rows = nacti()
    mam = {r["id"]: r for r in rows}
    nove = 0
    kontext_nove = []

    def pridej(n, skupina):
        nonlocal nove
        i = _id(datum, n)
        if n.get("analyza") and not any(x[0] == i for x in kontext_nove):
            kontext_nove.append((i, n))
        if i in mam:
            if skupina not in mam[i]["skupina"].split("+"):
                mam[i]["skupina"] += "+" + skupina
            return
        r = {"id": i, "datum": datum, "sport": n.get("sport") or "", "liga": n.get("liga") or "", "zapas": n["zapas"], "start": n.get("start") or "",
             "trh": n["trh"], "vyber": n.get("vyber") or "", "kurz": n["kurz"], "p": round(float(n["p"]), 4), "zdroj": n.get("zdroj", "trh"),
             "skupina": skupina, "vysledek": "", "duvod": "", "sazej_od": n.get("sazej_od") or "", "duvera": n.get("duvera") or ""}
        rows.append(r)
        mam[i] = r
        nove += 1

    for n in univ or []:
        pridej(n, {"1.50": "vyber150", "1.80": "vyber180"}.get(n.get("pasmo"), "vyber"))
    for n in jist or []:
        pridej(n, "jistota")
    for n in vd or []:
        pridej(n, "valuedrop")
    for n in fild or []:
        pridej(n, "fild")
    if tik:
        for klic in ("denni", "denni_alt"):
            for n in ((tik.get(klic) or {}).get("noze") or []):
                pridej(n, "tiket")
        for k in tik.get("pyramida") or []:
            for kl in ("tiket", "alt"):
                for n in ((k.get(kl) or {}).get("noze") or []):
                    pridej(n, "pyramida")
    uloz(rows)
    try:
        from . import kontext
        kontext.zapis(datum, kontext_nove)
    except Exception as e:
        print(f"   ⚠️ Log kontextu selhal: {type(e).__name__}: {e}")
    try:
        _zaloguj_tikety(datum, tik)
    except Exception as e:
        print(f"   ⚠️ Log tiketů selhal: {type(e).__name__}: {e}")
    return nove


def _bez(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def _linie(*texty):
    for t in texty:
        m = re.search(r"(\d+(?:[.,]\d+)?)", t or "")
        if m:
            return float(m.group(1).replace(",", "."))
    return None


def rozhodni(r, v):
    """(1|0|None, důvod). r = řádek sázky, v = výsledek zápasu. None = trhu skórem nerozumíme."""
    trh, vyb = _bez(r["trh"]), _bez(r["vyber"])
    sport = v["sport"]
    ex = v.get("extra") or {}
    cele = any(x in trh for x in ("prodlouz", "vcetne", "vc.", "vc "))
    h, a = (ex.get("reg_h"), ex.get("reg_a")) if (sport == "hokej" and not cele and ex.get("reg_h") is not None) else (v["h"], v["a"])
    if h is None or a is None:
        return None, "bez skóre"
    # součet v zápase (celý zápas, ne tým/poločas/set)
    soucet = re.search(r"(pocet )?(golu|gol|branek|bodu|body|goly|branky)", trh) and ("v zapase" in trh or "v zapasu" in trh)
    if soucet and not any(x in trh for x in ("domaci", "hoste", "tym", "polocas", "tretina", "ctvrtina", "set")):
        line = _linie(trh, vyb)
        over = vyb.startswith("+") or any(x in vyb for x in ("vice", "over"))
        under = vyb.startswith("-") or any(x in vyb for x in ("mene", "under"))
        if not vyb and not (over or under):                       # tip modelu: směr je jen v názvu trhu ("Góly v zápase: více než 2.5")
            over, under = any(x in trh for x in ("vice nez", "over")), any(x in trh for x in ("mene nez", "under"))
        if line is not None and (over or under) and abs(line * 2 - round(line * 2)) < 1e-9 and line != int(line):
            return int((h + a) > line) if over else int((h + a) < line), f"{h}:{a}"
        return None, "linie"
    # střely na branku v hokeji (pouze bez prodloužení, kde jsou sog z celého zápasu shodné se základní dobou)
    if sport == "hokej" and "strel" in trh and ("v zapase" in trh or "v zapasu" in trh) and not any(x in trh for x in ("tym", "domaci", "hoste")) and ex.get("sog_h") is not None:
        if ex.get("prodlouzeni"):
            return None, "střely: prodloužení"
        line = _linie(trh, vyb)
        over = vyb.startswith("+") or "vice" in vyb
        if line is not None:
            s = ex["sog_h"] + ex["sog_a"]
            return int(s > line) if over else int(s < line), f"střely {s}"
    # vítěz zápasu
    if trh in ("zapas", "vitez zapasu", "vysledek zapasu", "zapas vcetne prodlouzeni", "vitez", "1x2") or trh.startswith(("zapas (", "vitez zapasu (")):
        dom, hos = [x.strip() for x in r["zapas"].split(" - ", 1)]
        if vyb in ("1",) or vysledky.shoda_tymu(vyb, dom) and not vysledky.shoda_tymu(vyb, hos):
            return int(h > a), f"{h}:{a}"
        if vyb in ("2",) or vysledky.shoda_tymu(vyb, hos) and not vysledky.shoda_tymu(vyb, dom):
            return int(a > h), f"{h}:{a}"
        if vyb in ("x", "remiza", "stejne"):
            return int(h == a), f"{h}:{a}"
    return None, "trh nerozpoznán"


SEZNAMY_DNI = 3        # seznamy výsledků Fortuny se stahují jen za tolik posledních dní
MAX_STUBU = 250        # kolik starších zápasů se za běh dohledá přímo podle id


def vyhodnot_radky(rows, ted, log=print):
    """Vyhodnotí (na místě) řádky, jejichž zápas už skončil (start + 5 h < ted). Vrací počet nově vyhodnocených."""
    cek = []
    if ted.tzinfo is None:
        ted = ted.replace(tzinfo=datetime.timezone.utc)
    for r in rows:
        if r["vysledek"] != "":
            continue
        try:
            s = datetime.datetime.fromisoformat(r["start"])
        except ValueError:
            continue
        if s.tzinfo is None:                                 # papírové sázky mají čas bez zóny (UTC)
            s = s.replace(tzinfo=datetime.timezone.utc)
            r["start"] = s.isoformat(timespec="minutes")
        if s + datetime.timedelta(hours=5) < ted:
            cek.append((r, s))
    if not cek:
        return 0
    hotovo = 0
    try:                                                    # 1) výsledky přímo z API Fortuny (u každého trhu WINNING/LOSING/VOIDED)
        from . import vysledky_fortuna as vf
        mapa_id = vf.nacti_idy([r for r, _ in cek])
        # Seznamy výsledků se stahují jen za poslední dny (stahování celého dne je pomalé). Starší sázky, u kterých známe id zápasu, se dohledají přímo podle id.
        hranice = (ted - datetime.timedelta(days=SEZNAMY_DNI)).date().isoformat()
        cek_sez = [(r, s) for r, s in cek if vf.pražský_den(r["start"]) >= hranice or not vf.id_radku(mapa_id, r)]
        fzap = vf.stahni({vf.pražský_den(r["start"]) for r, _ in cek_sez}, {r["sport"] for r, _ in cek_sez}, log=log)
        idx = vf.index(fzap)
        id_zap, stuby = {z["id"]: z for z in fzap if z.get("id")}, {}

        def nalezni(r):
            """Zápas k sázce: nejdřív podle id zápasu ve Fortuně (přesné), pak podle názvu a času; zápas mimo seznam výsledků dne se dohledá přímo podle id."""
            fid = vf.id_radku(mapa_id, r)
            z = id_zap.get(fid) if fid else None
            if z is None:
                z = vf.najdi(idx, r["zapas"], r["start"]) if idx else None
            if z is None and fid and len(stuby) < MAX_STUBU:
                z = stuby.get(fid) or stuby.setdefault(fid, vf.stub(fid, r))
            return z
        zbyva = []
        for r, s in cek:
            z = nalezni(r)
            y, duvod = vf.rozhodni(r["trh"], r["vyber"], z) if z else (None, "")
            if y is not None:
                r["vysledek"], r["duvod"] = y, duvod
                if y != "V":
                    hotovo += 1
            else:
                zbyva.append((r, s))
        # 2) u zápasů, které Fortuna ukazuje jen přehledově, se stáhne detail se všemi trhy (hráči, over/under, rohy...)
        potreba = {}
        for r, s in zbyva:
            z = nalezni(r)
            if z and not z.get("detail"):
                potreba[z["id"]] = z
        if potreba:
            n_det = vf.doplnit_detail(list(potreba.values()), log=log)
            log(f"   Fortuna: detail se všemi trhy stažen u {n_det} zápasů.")
            zbyva2 = []
            for r, s in zbyva:
                z = nalezni(r)
                y, duvod = vf.rozhodni(r["trh"], r["vyber"], z) if z else (None, "")
                if y is not None:
                    r["vysledek"], r["duvod"] = y, duvod
                    if y != "V":
                        hotovo += 1
                else:
                    if duvod:
                        r["duvod"] = duvod
                    zbyva2.append((r, s))
            zbyva = zbyva2
        zbyva3 = []                                         # 3) trh bez přímého výsledku ve Fortuně (např. tipy modelu): rozhodne se z konečného skóre zápasu podle Fortuny
        for r, s in zbyva:
            z = nalezni(r)
            tl = _bez(r["trh"])
            if z and r.get("sport") == "fotbal" and z.get("h") is not None and z.get("a") is not None:     # kombinované trhy, přesný výsledek, multiskóre… ze skóre zápasu
                from . import skore_trhy
                y = skore_trhy.rozhodni(r["trh"], r["vyber"], r["zapas"], z["h"], z["a"])
                if y is not None:
                    r["vysledek"], r["duvod"] = y, f"Fortuna skóre {z['h']}:{z['a']}"
                    if y != "V":
                        hotovo += 1
                    continue
            if z and z.get("h") is not None and z.get("a") is not None and not (r.get("sport") == "hokej" and not any(x in tl for x in ("prodlou", "vcetne"))):
                y, duvod = rozhodni(r, {"sport": r.get("sport"), "h": z["h"], "a": z["a"], "extra": {}})
                if y is not None:
                    r["vysledek"], r["duvod"] = str(y), f"Fortuna skóre {z['h']}:{z['a']}"
                    hotovo += 1
                    continue
            zbyva3.append((r, s))
        zbyva = zbyva3
        nenalez = sum(1 for r, _ in cek if not nalezni(r) or nalezni(r).get("stub") and not nalezni(r).get("trhy"))
        log(f"   Fortuna: {len(fzap)} zápasů s výsledky, z toho vyhodnoceno {hotovo} sázek; zápas nenalezen (podle id ani názvu a času, nebo bez výsledku v detailu) u {nenalez} z {len(cek)}; dohledáno přímo podle id {len(stuby)}.")
        cek = zbyva
    except Exception as e:
        log(f"   ⚠️ Výsledky z Fortuny selhaly: {type(e).__name__}: {e}")
    if not cek:
        return hotovo
    dny = set()
    for _, s in cek:
        for dd in (-1, 0):
            dny.add((s.date() + datetime.timedelta(days=dd)).isoformat())
    vse = []
    for d in sorted(dny):
        vse += vysledky.ziskej(d, log=log)
    fin = [x for x in vse if x.get("final")]
    sporty = {x["sport"] for x in fin}
    for r, s in cek:
        v = vysledky.najdi(fin, r["zapas"], sport=r["sport"] if r["sport"] in sporty else None)
        if not v:
            r["duvod"] = "výsledek nenalezen"
            continue
        y, duvod = rozhodni(r, v)
        r["duvod"] = duvod
        if y is not None:
            r["vysledek"] = str(y)
            hotovo += 1
    log(f"   vyhodnoceno {hotovo} z {len(cek)} čekajících sázek (ostatní: výsledek nenalezen / trh nerozpoznán)")
    _diagnostika(cek, log)
    return hotovo


def _diagnostika(cek, log):
    """Do logu: proč se sázky nevyhodnotily (počty podle důvodu + 4 příklady), ať je vidět, jestli drhne spárování zápasu nebo názvu trhu."""
    zbyva = [r for r, _ in cek if r["vysledek"] == ""]
    if not zbyva:
        return
    pocty = {}
    for r in zbyva:
        pocty[r["duvod"] or "bez důvodu"] = pocty.get(r["duvod"] or "bez důvodu", 0) + 1
    log("   Nevyhodnoceno " + str(len(zbyva)) + ": " + "; ".join(f"{k} ×{v}" for k, v in sorted(pocty.items(), key=lambda x: -x[1])[:6]))
    for r in zbyva[:4]:
        log(f"     · {r['sport']} | {r['zapas']} | start {r['start']} | {r['trh']} | {r['vyber']} | {r['duvod'] or 'bez důvodu'}")


def vyhodnot(ted, log=print):
    rows = nacti()
    n = vyhodnot_radky(rows, ted, log)
    if n or rows:
        uloz(rows)
    return n


def souhrn(rows=None):
    rows = rows if rows is not None else nacti()
    h = [r for r in rows if r["vysledek"] in ("0", "1")]
    out = {"celkem": len(rows), "vyhodnoceno": len(h), "sporty": {}, "nerozpoznane": {}}
    for r in h:
        s = out["sporty"].setdefault(r["sport"] or "?", {"n": 0, "vyslo": 0, "p": 0.0, "brier": 0.0, "kurz_zisk": 0.0})
        y, p = int(r["vysledek"]), float(r["p"])
        s["n"] += 1
        s["vyslo"] += y
        s["p"] += p
        s["brier"] += (p - y) ** 2
        s["kurz_zisk"] += (float(r["kurz"]) - 1) if y else -1
    for r in rows:
        if r["vysledek"] == "" and r["duvod"] in ("trh nerozpoznán", "trh není ve výsledcích Fortuny", "možnost není ve výsledcích Fortuny"):
            k = r["trh"][:45]
            out["nerozpoznane"][k] = out["nerozpoznane"].get(k, 0) + 1
    return out


def souhrn_text(s=None):
    s = s or souhrn()
    if not s["vyhodnoceno"]:
        return "Sázky z celé nabídky: zatím žádný vyhodnocený výsledek."
    cast = []
    for sp, v in sorted(s["sporty"].items(), key=lambda x: -x[1]["n"]):
        cast.append(f"{sp} {v['vyslo']}/{v['n']} ({v['vyslo'] / v['n']:.0%}, čekáno {v['p'] / v['n']:.0%}, flat {v['kurz_zisk'] / v['n']:+.0%})")
    return "Sázky z celé nabídky (vyhodnoceno " + str(s["vyhodnoceno"]) + "): " + "; ".join(cast)
