"""Testy: tenisový model es, parser trhů es/střel, tip dne, log kurzů (CLV, Brier). Bez sítě, syntetická data."""
import datetime
import math
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import config, fortuna, fortuna_hodnota as fh, fortuna_log as fl, tenis, tipsteri  # noqa: E402

UTC = datetime.timezone.utc
TED = datetime.datetime(2026, 11, 6, 9, tzinfo=UTC)
JMENA = [("Samuele", "Pieri"), ("Sergi", "Perez Contri"), ("Janice", "Tjen"), ("Polina", "Kudermetova"), ("Mai", "Hontama"),
         ("Magda", "Linette"), ("Luca", "Van Assche"), ("Rinky", "Hijikata"), ("Ben", "Shelton"), ("Tommy", "Paul"),
         ("Quentin", "Halys"), ("Arthur", "Fils"), ("Mark", "Taylor"), ("Adam", "Novak"), ("Karel", "Dvorak"), ("Jan", "Svoboda")]


def _liga(seed=7, n=2500, pravda=None):
    """Hráči s PRAVDIVOU silou podání a returnu; esa ~ Poisson(podání × 0.07 × s × r)."""
    rnd = random.Random(seed)
    hraci = [f"{a} {b}" for a, b in JMENA]
    if pravda:
        s, r = pravda
    else:
        s = {h: math.exp(rnd.gauss(0, 0.40)) for h in hraci}
        r = {h: math.exp(rnd.gauss(0, 0.15)) for h in hraci}
    rows = []
    for i in range(n):
        a, b = rnd.sample(hraci, 2)
        sv = rnd.randint(60, 110)
        ya = _pois(rnd, sv * 0.07 * s[a] * r[b])
        yb = _pois(rnd, sv * 0.07 * s[b] * r[a])
        w, l = (a, b) if rnd.random() < 0.5 else (b, a)
        ace = {a: ya, b: yb}
        rows.append({"datum": TED - datetime.timedelta(days=1 + (i * 600) // n), "turnaj": "Challenger Brisbane" if i % 3 else "ATP Madrid",
                     "povrch": "hard" if i % 3 else "clay", "bo": 3, "w": w, "l": l, "ace_w": ace[w], "ace_l": ace[l],
                     "sv_w": sv, "sv_l": sv})
    rows.sort(key=lambda x: x["datum"])
    return rows, s, r


def _pois(rnd, mu):
    L, k, p = math.exp(-mu), 0, 1.0
    while True:
        p *= rnd.random()
        if p <= L:
            return k
        k += 1


def test_csv_a_jmena():
    csvtxt = ("tourney_name,surface,tourney_date,best_of,winner_name,loser_name,w_ace,l_ace,w_svpt,l_svpt\n"
              "Brisbane,Hard,20260105,3,Samuele Pieri,Sergi Perez Contri,7,3,70,66\n"
              "Brisbane,Hard,20260105,3,Janice Tjen,Polina Kudermetova,,2,70,66\n"      # chybí statistika -> zahodit
              "Brisbane,Hard,20260106,3,Mai Hontama,Magda Linette,4,5,10,12\n")           # retirement (málo podání) -> zahodit
    rows = tenis.parsuj(csvtxt)
    assert len(rows) == 1 and rows[0]["w"] == "Samuele Pieri" and rows[0]["povrch"] == "hard"
    hraci = {h: set(tenis._tokeny(h)) for h in ("Samuele Pieri", "Sergi Perez Contri", "Tommy Paul", "Taylor Fritz", "Tommy Robredo")}
    assert tenis.najdi_hrace("Pieri Samuele", hraci) == "Samuele Pieri"
    assert tenis.najdi_hrace("S.Pieri", hraci) == "Samuele Pieri"
    assert tenis.najdi_hrace("Perez Contri Sergi", hraci) == "Sergi Perez Contri"
    assert tenis.najdi_hrace("Paul Tommy", hraci) == "Tommy Paul"
    assert tenis.najdi_hrace("Nikdo Neznamy", hraci) is None
    assert tenis.najdi_hrace("T. Paul", {**hraci, "Tom Paul": {"tom", "paul"}}) is None     # nejednoznačné -> raději nic


def test_model_es():
    rows, pravda, odolnost = _liga()
    m = tenis.fit(rows, TED)
    assert m and m["k_hrac"] >= 3
    hraci = list(pravda)
    # odhadnutá síla podání musí korelovat s pravdou
    xs, ys = [pravda[h] for h in hraci], [m["s"][h] for h in hraci]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    kor = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    assert kor > 0.9, kor
    silny, slaby = max(hraci, key=lambda h: pravda[h]), min(hraci, key=lambda h: pravda[h])
    stredni = sorted(hraci, key=lambda h: pravda[h])[len(hraci) // 2]
    a = tenis.predikuj(m, silny, stredni, "hard", 3)
    b = tenis.predikuj(m, slaby, stredni, "hard", 3)
    assert a["a"] > b["a"] * 1.5 and a["celkem"] > b["celkem"]
    na = {"trh": "esa_hrac", "linie": 5.5, "strana": "over", "hrac": silny}
    r1 = tenis.p_nohy(m, na, silny, stredni, "hard", 3)
    r2 = tenis.p_nohy(m, na, slaby, stredni, "hard", 3) if False else tenis.p_nohy(m, {**na, "hrac": slaby}, slaby, stredni, "hard", 3)
    assert r1["p"] > r2["p"] and r1["hrac_fd"] == silny
    # over + under = 1, neznámý hráč -> None
    po = tenis.p_nohy(m, {"trh": "esa", "linie": 9.5, "strana": "over"}, silny, stredni, "hard", 3)["p"]
    pu = tenis.p_nohy(m, {"trh": "esa", "linie": 9.5, "strana": "under"}, silny, stredni, "hard", 3)["p"]
    assert abs(po + pu - 1) < 1e-9
    assert tenis.p_nohy(m, {"trh": "esa", "linie": 9.5, "strana": "over"}, "Cizinec Neznamy", stredni) is None
    # kalibrace na nových datech z téhož procesu: průměrná predikce ~ průměr skutečnosti
    novy, _, _ = _liga(seed=99, n=600, pravda=(pravda, odolnost))
    sp = sk = 0.0
    for r in novy:
        if r["w"] in m["n"] and r["l"] in m["n"]:
            mu = tenis.predikuj(m, r["w"], r["l"], r["povrch"], 3)
            if mu:
                sp += mu["celkem"]; sk += r["ace_w"] + r["ace_l"]
    assert 0.9 < sp / sk < 1.1, sp / sk


def _trh(nazev, popis, vysl):
    return {"marketTypeName": nazev, "marketTypeDesc": popis, "syntheticGroupKey": "",
            "outcomes": [{"name": n, "longName": n, "odds": k} for n, k in vysl]}


def test_parser_es_a_strel():
    def dvojice(nazev, popis, L, ko, ku):
        return _trh(nazev, popis, [(f"Více než {L}", ko), (f"Méně než {L}", ku)])
    n = fortuna.parsuj_trh(dvojice("Počet es v zápasu", "", 11.5, 1.9, 1.85))
    assert {x["trh"] for x in n} == {"esa"} and {x["strana"] for x in n} == {"over", "under"}
    n = fortuna.parsuj_trh(dvojice("Počet es Linette v zápasu", "", 3.5, 1.85, 1.9))
    assert {x["trh"] for x in n} == {"esa_hrac"} and n[0]["hrac"].lower() == "linette"
    n = fortuna.parsuj_trh(dvojice("Počet es v zápasu", "1. hráče", 5.5, 1.8, 1.95))
    assert n[0]["trh"] == "esa_hrac" and n[0]["pozice"] == "1"
    assert fortuna.parsuj_trh(dvojice("Počet es v 1. setu", "", 3.5, 1.8, 1.9)) == []                   # sety neřešíme
    assert fortuna.parsuj_trh(dvojice("Počet es v zápasu", "", 11, 1.8, 1.9)) == []                      # celočíselná linie = push
    n = fortuna.parsuj_trh(dvojice("Počet střel na bránu v zápasu", "", 8.5, 1.9, 1.9))
    assert {x["trh"] for x in n} == {"sot"}
    n = fortuna.parsuj_trh(dvojice("Počet střel na bránu v zápasu", "1. týmu", 4.5, 1.9, 1.9))
    assert {x["trh"] for x in n} == {"sot_dom"}
    assert fortuna.parsuj_trh(dvojice("Počet střel na bránu hráče Vignolo", "", 0.5, 1.4, 2.6)) == []     # hráčské střely: bez modelu
    assert fortuna.klic_nohy(n[0]) == "sot_dom|4.5|over|"


def _cfg():
    c = config.nacti_cfg()
    c["fortuna"] = {**c["fortuna"], "vaha_modelu": 0.5, "min_edge": 0.03, "max_rozchod": 0.12, "max_tipu": 10}
    return c


def _dvojka(trh, L, p_over_trh, marze=1.04, **extra):
    return [{"trh": trh, "linie": L, "strana": "over", "kurz": round(1 / (p_over_trh * marze), 2), **extra},
            {"trh": trh, "linie": L, "strana": "under", "kurz": round(1 / ((1 - p_over_trh) * marze), 2), **extra}]


def test_vyhodnot_tenis_a_tip_dne():
    rows, pravda, odolnost = _liga()
    hraci = sorted(pravda, key=lambda h: -pravda[h])
    silny, stredni = hraci[0], hraci[len(hraci) // 2]
    m = tenis.fit(rows, TED)
    # trh podceňuje esa silného podávajícího o 10 procentních bodů -> model vidí hodnotu na Over
    L = next(l for l in (3.5, 4.5, 5.5, 6.5, 7.5, 8.5) if 0.45 < tenis.p_nohy(m, {"trh": "esa_hrac", "linie": l, "strana": "over", "hrac": silny},
                                                                           silny, stredni, "hard", 3)["p"] < 0.7)
    pm = tenis.p_nohy(m, {"trh": "esa_hrac", "linie": L, "strana": "over", "hrac": silny}, silny, stredni, "hard", 3)["p"]
    jm = lambda h: " ".join(reversed(h.split(" ", 1)))                    # Fortuna: "Příjmení Jméno"
    z = {"id": "t1", "nazev": f"{jm(silny)} - {jm(stredni)}", "home": jm(silny), "away": jm(stredni), "start": "2026-11-06T13:00:00+00:00",
         "sport": "tenis", "turnaj": "ATP Challenger Brisbane", "turnaj_popis": "", "kategorie": "", "live": False,
         "nohy": _dvojka("esa_hrac", L, pm - 0.10, pozice="1")}
    out = fh.vyhodnot_tenis([z], _cfg(), TED, log=lambda *a: None, nacti_data=lambda ted: rows)
    over = [c for c in out if c["strana"] == "over"]
    assert over and over[0]["edge"] > 0.03 and over[0]["sazej_od"] > 1.5 and over[0]["typ"] == "esa_hrac"
    assert over[0]["hrac_fd"] == silny and jm(silny) in over[0]["trh"] and over[0]["data"]["povrch"] == "hard"
    assert not [c for c in out if c["strana"] == "under"]
    # tip dne: 1 linie na zápas, max 2 z rodiny, pořadí podle skóre
    base = {"p_model": 0.6, "p_trh": 0.55, "zapas": "", "typ": "esa", "edge": 0.05}
    kand = [{**base, "zapas": "A", "edge": 0.09}, {**base, "zapas": "A", "edge": 0.08},                # stejný zápas
            {**base, "zapas": "B", "edge": 0.07}, {**base, "zapas": "C", "edge": 0.065},               # 3. esa -> rodina plná
            {**base, "zapas": "D", "edge": 0.04, "typ": "fauly"}, {**base, "zapas": "E", "edge": 0.03, "typ": "goly"}]
    tip = tipsteri.tip_dne(kand, config.nacti_cfg())
    assert [t["zapas"] for t in tip] == ["A", "B", "D"] and [t["tip_dne"] for t in tip] == [1, 2, 3]
    assert tip[0]["rodina"] == "Tenis: esa" and all("skore" in c for c in kand)
    # velký rozchod modelu a trhu srazí důvěru (skóre klesne)
    a = tipsteri.skore({**base, "p_model": 0.60, "p_trh": 0.59}, config.nacti_cfg())
    b = tipsteri.skore({**base, "p_model": 0.70, "p_trh": 0.59}, config.nacti_cfg())
    assert a > b > 0


def test_log_clv_brier():
    tmp = Path(tempfile.mkdtemp())
    config.DATA = tmp / "data"
    config.DATA.mkdir()
    start = (TED + datetime.timedelta(hours=6)).isoformat()
    c = {"zapas": "T1 - T2", "zapas_id": "f1", "start": start, "sport": "fotbal", "rodina": "Fotbal: fauly", "kod": "E0",
         "home_fd": "T1", "away_fd": "T2", "typ": "fauly", "linie": 24.5, "strana": "over", "noha_klic": "fauly|24.5|over|",
         "trh": "Fauly: více než 24.5", "kurz_fortuna": 2.10, "p_model": 0.55, "p_trh": 0.50, "p": 0.525, "edge": 0.10}
    c2 = {**c, "zapas_id": "f2", "zapas": "T3 - T4", "home_fd": "T3", "away_fd": "T4", "noha_klic": "goly_dom|1.5|over|", "typ": "goly_dom",
          "linie": 1.5, "kurz_fortuna": 1.9, "p_model": 0.5, "p_trh": 0.5, "p": 0.5}
    assert fl.zaloguj([c, c2], "2026-11-06") == 2 and fl.zaloguj([c, c2], "2026-11-06") == 0       # idempotentní
    # snímek: kurz fauly Over 24.5 klesl z 2.10 na 1.80
    trhy = {"f1": [_trh("Počet faulů v zápasu", "", [("Více než 24.5", 1.80), ("Méně než 24.5", 2.00)])],
            "f2": []}
    n = fl.snimek(None, TED + datetime.timedelta(hours=1), trhy_fn=lambda k, zid: trhy[zid], log=lambda *a: None)
    assert n == 1
    r = {x["zapas_id"]: x for x in fl.nacti()}
    assert float(r["f1"]["kurz_posledni"]) == 1.80 and int(r["f1"]["snimku"]) == 2 and float(r["f1"]["kurz_min"]) == 1.80
    s = fl.souhrn()
    assert s["clv_n"] == 1 and abs(s["clv_prumer"] - (2.10 / 1.80 - 1)) < 1e-3
    # vyhodnocení z historie: T1-T2 mělo 14+13 = 27 faulů (over 24.5 vyšlo), T3-T4 doma dal 1 gól (over 1.5 nevyšlo)
    datum = TED + datetime.timedelta(hours=6)
    hist = [{"datum": datum, "home": "T1", "away": "T2", "ref": "", "y": {"fauly": (14, 13), "goly": (2, 0)}},
            {"datum": datum, "home": "T3", "away": "T4", "ref": "", "y": {"goly": (1, 1)}}]
    assert fl.vyhodnot(lambda kod: hist, TED + datetime.timedelta(days=1)) == 2
    r = {x["zapas_id"]: x for x in fl.nacti()}
    assert r["f1"]["vysledek"] == "1" and r["f2"]["vysledek"] == "0"
    s = fl.souhrn()
    assert s["vyhodnoceno"] == 2 and s["brier_model"] > 0 and abs(s["roi_ploche"] - ((2.10 - 1) - 1) / 2) < 1e-3
    assert "Brier" in fl.souhrn_text(s) and "CLV" in fl.souhrn_text(s)




def test_report_tip_dne():
    from bot import report
    f = {"zapas": "A - B", "home": "A", "away": "B", "start": "2026-11-06T13:00:00+00:00", "liga": "Liga <x>", "trh": "Esa hráče A: více než 5.5",
         "typ": "esa_hrac", "kurz_fortuna": 2.0, "p_model": 0.58, "p_trh": 0.52, "p": 0.55, "edge": 0.10, "sazej_od": 1.87,
         "fair": 1.82, "mu": 6.1, "tip_dne": 1, "jistejsi": 1, "vklad_pct": 0.9, "rodina": "Tenis: esa", "skore": 0.1, "sport": "tenis"}
    html = report.sestav_report("2026-11-06", [], [], "", {"vše": {"n": 0}}, "Europe/Prague", fort=[f])
    assert "Value drop" in html and "Liga &lt;x&gt;" in html and "Liga <x>" not in html and "1.87+" in html
    txt = report.wa_ranni("2026-11-06", [], "", "https://x.cz/docs", "Europe/Prague", fort=[f], log_text="📊 Log Fortuny: 1 linií")
    assert "https://x.cz/docs/reports/2026-11-06.html" in txt and len(txt) < 200 and "Log Fortuny" not in txt
    h = report.sestav_report("2026-11-06", [], [], "", {"vše": {"n": 0}}, "Europe/Prague", fort=[])
    assert "Dnes žádný kandidát" in h and h.index("<h2 id='uc'>") < h.index("<h2 id='pyr'>")                # Pyramida je úplně na konci


def test_jistejsi_a_vklad():
    cfg = config.nacti_cfg()
    zakl = {"p_model": 0.66, "p_trh": 0.63, "typ": "esa", "kurz_fortuna": 1.70, "p": 0.645, "edge": 0.097, "zapas": "A"}
    kand = [{**zakl}, {**zakl, "zapas": "B", "p": 0.60, "edge": 0.03, "kurz_fortuna": 1.75},
            {**zakl, "zapas": "C", "p": 0.45, "edge": 0.20, "kurz_fortuna": 2.8},            # velká hrana, ale nízká úspěšnost -> ne mezi jistější
            {**zakl, "zapas": "D", "p": 0.62, "edge": 0.01}]                                   # hrana pod prahem
    tip = tipsteri.tip_dne(kand, cfg, n=1)
    assert [t["zapas"] for t in tip] == ["C"]                       # tip dne = největší hrana × důvěra
    js = sorted((c for c in kand if c.get("jistejsi")), key=lambda c: c["jistejsi"])
    assert [c["zapas"] for c in js] == ["A", "B"]                   # jistější: C je v tip dne a má nízké p, D nízkou hranu
    assert all(0 < c["vklad_pct"] <= 2.0 for c in kand)
    assert kand[0]["vklad_pct"] == round(min(2.0, 0.25 * 0.097 / 0.70 * 100), 2)


def test_dvojchyby_a_under_nula():
    rows, pravda, odolnost = _liga()
    for i, r in enumerate(rows):                     # dvojchyby: hráč 'Jan Svoboda' dělá o 40 % víc
        for k, jm in (("df_w", r["w"]), ("df_l", r["l"])):
            base = random.Random(i * 2 + (k == "df_l")).randint(1, 5)
            r[k] = base * (1.4 if jm == "Jan Svoboda" else 1)
    m = tenis.fit(rows, TED, stat="df")
    assert m["s"]["Jan Svoboda"] > 1.2 * m["s"]["Karel Dvorak"]
    r = tenis.p_kdo_vice(m, "Jan Svoboda", "Karel Dvorak", "hard", 3)
    assert r["p_home"] > 0.6 and abs(r["p_home"] + r["p_away"] - 1) < 1e-9
    # Under 0.5 es (Shubladze): hráč s nejslabším podáním má vysokou P(0 es)
    ma = tenis.fit(rows, TED)
    slaby = min(pravda, key=lambda h: pravda[h]); silny = max(pravda, key=lambda h: pravda[h])
    p_slaby = tenis.p_nohy(ma, {"trh": "esa_hrac", "linie": 0.5, "strana": "under", "hrac": slaby}, slaby, silny, "hard", 3)
    p_silny = tenis.p_nohy(ma, {"trh": "esa_hrac", "linie": 0.5, "strana": "under", "hrac": silny}, silny, slaby, "hard", 3)
    assert p_slaby["p"] > p_silny["p"] and p_silny["p"] < 0.05
    # parser: kdo zahraje více dvojchyb (bez remízy) a počet dvojchyb
    n = fortuna.parsuj_trh(_trh("Kdo zahraje více dvojchyb v zápasu (bez remízy)", "", [("Sasnovich", 2.16), ("Sakkari", 1.65)]))
    assert [(x["trh"], x["hrac"]) for x in n] == [("df_kdo", "Sasnovich"), ("df_kdo", "Sakkari")]
    n = fortuna.parsuj_trh(_trh("Počet dvojchyb v zápasu", "", [("Více než 4.5", 1.9), ("Méně než 4.5", 1.9)]))
    assert {x["trh"] for x in n} == {"df"}
    # vyhodnocení df_kdo end-to-end s nabídkou
    jm = lambda h: " ".join(reversed(h.split(" ", 1)))
    z = {"id": "d1", "nazev": "Svoboda Jan - Dvorak Karel", "home": jm("Jan Svoboda"), "away": jm("Karel Dvorak"), "start": "2026-11-06T13:00:00+00:00",
         "sport": "tenis", "turnaj": "ATP Challenger Brisbane", "turnaj_popis": "", "kategorie": "", "live": False,
         "nohy": [{"trh": "df_kdo", "linie": None, "strana": "svoboda jan", "hrac": jm("Jan Svoboda"), "kurz": round(1 / ((r["p_home"] - 0.10) * 1.04), 2)},
                  {"trh": "df_kdo", "linie": None, "strana": "dvorak karel", "hrac": jm("Karel Dvorak"), "kurz": round(1 / ((1 - r["p_home"] + 0.10) * 1.04), 2)}]}
    out = fh.vyhodnot_tenis([z], _cfg(), TED, log=lambda *a: None, nacti_data=lambda ted: rows)
    assert out and out[0]["typ"] == "df_kdo" and out[0]["hrac_fd"] == "Jan Svoboda" and out[0]["edge"] > 0.03


def test_log_tenis_vyhodnoceni():
    tmp = Path(tempfile.mkdtemp())
    config.DATA = tmp / "data"
    config.DATA.mkdir()
    start = (TED - datetime.timedelta(hours=8)).isoformat()
    zakl = {"zapas_id": "t1", "start": start, "sport": "tenis", "kod": "tenis", "home_fd": "Luca Van Assche", "away_fd": "Rinky Hijikata",
            "kurz_fortuna": 1.9, "p_model": 0.6, "p_trh": 0.55, "p": 0.575, "edge": 0.09}
    kand = [{**zakl, "zapas": "T1", "typ": "esa", "linie": 9.5, "strana": "over", "noha_klic": "esa|9.5|over|", "trh": "esa"},
            {**zakl, "zapas": "T1", "typ": "esa_hrac", "linie": 0.5, "strana": "under", "hrac_fd": "Rinky Hijikata", "noha_klic": "esa_hrac|0.5|under|x", "trh": "x"},
            {**zakl, "zapas": "T1", "typ": "df_kdo", "linie": None, "strana": "luca", "hrac_fd": "Luca Van Assche", "noha_klic": "df_kdo|None|luca|Luca", "trh": "y"}]
    assert fl.zaloguj(kand, "2026-11-06") == 3
    z = {"datum": TED - datetime.timedelta(hours=7), "w": "Luca Van Assche", "l": "Rinky Hijikata", "ace_w": 8, "ace_l": 3, "df_w": 4, "df_l": 2}
    assert fl.vyhodnot(lambda kod: [], TED, nacti_tenis=lambda ted: [z]) == 3
    r = {x["typ"]: x for x in fl.nacti()}
    assert r["esa"]["vysledek"] == "1"          # 11 es > 9.5
    assert r["esa_hrac"]["vysledek"] == "0"     # Hijikata 3 es, Under 0.5 nevyšlo
    assert r["df_kdo"]["vysledek"] == "1"       # Van Assche víc dvojchyb (4:2)


def test_casove_limity():
    import time
    assert config.s_limitem(lambda: 42, 2) == 42
    t0 = time.time()
    try:
        config.s_limitem(lambda: time.sleep(5), 0.3)
        assert False, "měl vypršet"
    except TimeoutError:
        assert time.time() - t0 < 2
    try:
        config.s_limitem(lambda: 1 / 0, 2)
        assert False
    except ZeroDivisionError:
        pass
    # nabídka Fortuny s vyčerpaným rozpočtem vrátí zápasy bez trhů, ne chybu ani nekonečné čekání
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_fortuna as tf
    zpravy = []
    z = fortuna.nabidka(tf.Fake(), filtry=("today",), log=zpravy.append, max_sekund=1e-9)
    assert all(x["trhy"] == [] for x in z)          # vyčerpaný rozpočet: zápasy bez trhů
    z = fortuna.nabidka(tf.Fake(), filtry=("today",), log=zpravy.append)       # bez limitu: trhy se stáhnou
    assert z and z[0]["trhy"]


def test_modely_a_priorita():
    import os
    os.environ.pop("GEMINI_MODEL", None)
    assert config.gemini_modely() == ["gemini-3.8-flash", "gemini-3.1-pro-preview"]
    os.environ["GEMINI_MODEL"] = "muj-model"
    assert config.gemini_modely()[0] == "muj-model" and len(config.gemini_modely()) == 3
    os.environ.pop("GEMINI_MODEL")
    pr = fortuna._prio_turnaj
    assert pr({"name": "Francie - Ligue 1", "sportSeoName": "fotbal"}) == 0
    assert pr({"name": "ATP Challenger Brisbane", "sportSeoName": "tenis"}) == 1
    assert pr({"name": "Rusko - 2. liga", "sportSeoName": "fotbal"}) == 2
    assert pr({"name": "Esport CS2", "sportSeoName": "fotbal"}) == 9
    assert pr({"name": "Anglie - Premier League U21", "sportSeoName": "fotbal"}) == 2          # mládež není TOP


def test_aliasy_tymu_a_nesparovane():
    import json
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_fortuna_hodnota as tfh
    from bot import doplnkove as dp
    config.DATA = Path(tempfile.mkdtemp()) / "data"
    config.DATA.mkdir()
    cfg = tfh._cfg()
    m = dp.fit(tfh.ROWS, tfh.TED, cfg["doplnkove"])
    pm = fh.p_nohy(m, "T3", "T7", {"trh": "goly", "linie": 2.5, "strana": "over"})
    zap = [tfh._zapas("Tým Jedna - Tým Dva", "Tým Jedna", "Tým Dva", tfh._dvojice(2.5, pm - 0.10), turnaj="Anglie - Premier League"),
           tfh._zapas("Neznámý A - Neznámý B", "Neznámý A", "Neznámý B", tfh._dvojice(2.5, 0.5), turnaj="Anglie - Premier League")]
    nm = lambda kod: tfh.ROWS if kod == "E0" else []
    assert fh.vyhodnot(zap, cfg, tfh.TED, log=lambda *a: None, nacti_model=nm) == []                # bez aliasů se nespáruje
    (config.DATA / "aliasy_tymu.json").write_text(json.dumps({"Tým Jedna": "T3", "Tým Dva": "T7"}, ensure_ascii=False), encoding="utf-8")
    out = fh.vyhodnot(zap, cfg, tfh.TED, log=lambda *a: None, nacti_model=nm)
    assert out and out[0]["zapas"] == "Tým Jedna - Tým Dva" and out[0]["home_fd"] == "T3"
    nes = json.loads((config.DATA / "fortuna_nesparovane.json").read_text(encoding="utf-8"))
    assert [(x["turnaj"], x["home"], x["away"]) for x in nes] == [("Anglie - Premier League", "Neznámý A", "Neznámý B")]


if __name__ == "__main__":
    for f in (test_csv_a_jmena, test_model_es, test_parser_es_a_strel, test_vyhodnot_tenis_a_tip_dne, test_log_clv_brier,
              test_report_tip_dne, test_jistejsi_a_vklad, test_dvojchyby_a_under_nula, test_log_tenis_vyhodnoceni, test_casove_limity, test_modely_a_priorita, test_aliasy_tymu_a_nesparovane):
        f()
        print("✅", f.__name__)


def _real(nazev, typ, vysl):
    """Tvar skutečného trhu Fortuny (z 6.11.2026): linie je v názvu za NBSP, názvy jsou 'Zápas: ...'."""
    return {"name": nazev, "marketTypeName": typ, "marketTypeDesc": None, "syntheticGroupKey": "",
            "outcomes": [{"name": n, "longName": n, "odds": k} for n, k in vysl]}


def test_skutecne_nazvy_fortuny():
    n = fortuna.parsuj_trh(_real("Zápas: počet es\u00a014.5", "Zápas: počet es", [("Více než 14.5", 1.85), ("Méně než 14.5", 1.9)]), "tenis")
    assert {(x["trh"], x["linie"], x["strana"]) for x in n} == {("esa", 14.5, "over"), ("esa", 14.5, "under")}
    n = fortuna.parsuj_trh(_real("Zápas: Ruud C. počet es 7.5", "Zápas: Ruud C. počet es", [("Více", 1.8), ("Méně", 1.95)]), "tenis")
    assert {(x["trh"], x["hrac"], x["linie"], x["strana"]) for x in n} == {("esa_hrac", "Ruud C.", 7.5, "over"), ("esa_hrac", "Ruud C.", 7.5, "under")}
    n = fortuna.parsuj_trh(_real("Zápas: Borges N. počet dvojchyb 1.5", "Borges N. počet dvojchyb", [("Více než 1.5", 1.7), ("Méně než 1.5", 2.1)]), "tenis")
    assert {x["trh"] for x in n} == {"df_hrac"} and n[0]["hrac"] == "Borges N."
    n = fortuna.parsuj_trh(_real("Zápas: počet dvojchyb \n2.5", "Zápas: počet dvojchyb", [("Více než 2.5", 1.7), ("Méně než 2.5", 2.1)]), "tenis")
    assert {x["trh"] for x in n} == {"df"} and n[0]["linie"] == 2.5
    n = fortuna.parsuj_trh(_real("Zápas: více dvojchyb", "Zápas: více dvojchyb", [("Ruud C.", 1.9), ("Stejně", 9.0), ("Borges N.", 1.9)]), "tenis")
    assert [x["hrac"] for x in n] == ["Ruud C.", "Borges N."]
    # hokej: střely jsou jednostranné "+ X" (jen Over) a nesmí se splést s fotbalovými střelami na bránu
    n = fortuna.parsuj_trh(_real("Počet střel na branku v zápasu 52.5", "Počet střel na branku v zápasu", [("+ 52.5", 1.6)]), "hokej")
    assert [(x["trh"], x["linie"], x["strana"]) for x in n] == [("hsot", 52.5, "over")]
    n = fortuna.parsuj_trh(_real("Buffalo Sabres: Počet střel na branku v zápasu 28.5", "Buffalo Sabres: Počet střel na branku v zápasu", [("+ 28.5", 1.6)]), "hokej")
    assert n and n[0]["trh"] == "hsot_tym" and n[0]["hrac"] == "Buffalo Sabres"
    assert fortuna.parsuj_trh(_real("Tage Thompson zaznamená 4+ střel na branku v Zápasu", "Hráči - počet střel", [("Tage Thompson zaznamená 4+ střel na branku v Zápasu", 1.83)]), "hokej") == []


def test_ligy_fortuny():
    assert fortuna.kod_ligy("1. Francie") == "F1" and fortuna.kod_ligy("1. Anglie") == "E0" and fortuna.kod_ligy("2. Německo") == "D2"
    assert fortuna.kod_ligy("1. Francie - ženy") is None and fortuna.kod_ligy("4. Polsko - sk.II") is None
    assert fortuna.kod_ligy("1. Mexiko") is None and fortuna.kod_ligy("Itálie - Primavera 2 (U19)") is None
    assert fortuna.jetop({"name": "1. Španělsko"}) and fortuna.jetop({"name": "Liga mistrů"}) and not fortuna.jetop({"name": "1. Anglie - ženy"})
    assert fortuna._prio_turnaj({"name": "1. Francie", "sportSeoName": "fotbal"}) == 0
    from bot import histdata
    assert histdata._norm("RC Strasbourg") == "strasbourg" and histdata._norm("Olympique Lyon") == "lyon"
    p = fh._par("Olympique Lyon", {"Lyon": "lyon", "Lille": "lille"}, True)
    assert p == "Lyon"


def test_zebricek_cele_nabidky():
    from bot import fortuna_vse
    z = [{"sport": "vodni-polo", "nazev": "A - B", "start": "x", "turnaj": "L", "dvou": [
            {"n": "Vítěz zápasu", "o": [["A", 1.40], ["B", 3.00]]},
            {"n": "Divný", "o": [["Ano", 1.2], ["Ne", 1.2]]}]},                      # záporná marže -> zahodit
         {"sport": "sipky", "nazev": "C - D", "start": "x", "turnaj": "L", "dvou": [
            {"n": "Počet 180 v zápasu 5.5", "o": [["Více než 5.5", 1.9], ["Méně než 5.5", 1.9]]}]}]    # p = 0.5 < 0.6
    out = fortuna_vse.nejpravdepodobnejsi(z, config.nacti_cfg())
    assert [(c["sport"], c["vyber"]) for c in out if c["pasmo"] == "1.30"] == [("vodni-polo", "A")] and out[0]["p"] > 0.6
    assert [c["sport"] for c in out if c["pasmo"] == "1.80"] == ["sipky"]                  # kurz 1.90 při p 0.5 patří do pásma od 1.80
    assert fortuna_vse.text(out)[1].startswith("📋")
    assert [x for x in fortuna.vsechny_trhy([{"name": "Vítěz", "marketTypeName": "Vítěz", "kind": "PREMATCH",
            "outcomes": [{"name": "1", "odds": 1.8}, {"name": "2", "odds": 2.0}]},
            {"name": "A vítěz, B dá gól", "outcomes": [{"name": "x", "odds": 3.0}, {"name": "y", "odds": 3.0}]}])] and True


def test_df_kdo_tri_cesty_a_plusminus():
    n = fortuna.parsuj_trh(_real("Zápas: více dvojchyb", "Zápas: více dvojchyb", [("Borges N.", 2.3), ("Ruud C.", 2.25), ("Stejně", 4.25)]), "tenis")
    assert [(x["hrac"], x["remiza"]) for x in n] == [("Borges N.", 4.25), ("Ruud C.", 4.25)]
    n = fortuna.parsuj_trh(_real("Zápas: Ruud C. počet es 8.5", "Zápas: Ruud C. počet es", [("- 8.5", 1.96), ("+ 8.5", 1.7)]), "tenis")
    assert {(x["strana"], x["hrac"], x["linie"]) for x in n} == {("under", "Ruud C.", 8.5), ("over", "Ruud C.", 8.5)}
    rows, _, _ = _liga()
    for r in rows:
        r["df_w"], r["df_l"] = 2, 2
    m = tenis.fit(rows, TED, stat="df")
    a, b = sorted(m["s"])[:2]
    r = tenis.p_kdo_vice(m, a, b, "hard", 3)
    assert abs(r["p_home_abs"] + r["p_away_abs"] + r["p_remiza"] - 1) < 1e-9 and r["p_remiza"] > 0.05


def test_tikety_denni_a_pyramida():
    import datetime
    import random
    from bot import tikety, report
    random.seed(3)
    ted = datetime.datetime(2026, 11, 7, 7, 0, tzinfo=datetime.timezone.utc)
    zap = []
    for i in range(80):
        a = random.uniform(1.3, 3.2)
        b = 1 / (1.06 - 1 / a)
        zap.append({"sport": random.choice(["fotbal", "darts", "vodni-polo", "americky-fotbal"]), "nazev": f"A{i} - B{i}", "turnaj": "L",
                    "start": (ted + datetime.timedelta(hours=random.uniform(1, 14))).isoformat(),
                    "dvou": [{"n": "Vítěz", "o": [["A", round(a, 2)], ["B", round(b, 2)]]}]})
    zap.append({"sport": "fotbal", "nazev": "Pozdě - Pozdě", "turnaj": "L", "start": (ted + datetime.timedelta(days=3)).isoformat(),
                "dvou": [{"n": "Vítěz", "o": [["A", 1.2], ["B", 4.5]]}]})                       # mimo časové okno
    out = tikety.sestav(zap, [], {}, ted)
    assert out["denni"] and out["denni"]["kurz"] >= 2.0 * 1.03 and len(out["denni"]["noze"]) <= 3
    assert all(c["zapas"] != "Pozdě - Pozdě" for k in out["pyramida"] if k["tiket"] for c in k["tiket"]["noze"])
    assert len(out["pyramida"]) == 10 and all(k["tiket"] and k["tiket"]["kurz"] >= k["prah"] for k in out["pyramida"])
    for k in out["pyramida"]:                                    # jedna sázka na zápas a "sázej od" drží celek nad cílem
        t = k["tiket"]
        assert len({c["zapas"] for c in t["noze"]}) == len(t["noze"])
        for c in t["noze"]:
            assert c["sazej_od"] <= c["kurz"] + 0.01
    assert out["pyramida"][3]["tiket"]["p"] > out["pyramida"][9]["tiket"]["p"]
    wa = "\n".join(report._wa_tikety(out, "Europe/Prague"))
    assert "DENNÍ TIKET" in wa and "PYRAMIDA" in wa and "10. kolo" in wa
    assert "Kolo 10" in report._tab_pyramida(out, "Europe/Prague")


def test_vysledky_a_vyhodnoceni_sazek(tmp_path, monkeypatch):
    from bot import config, vyhodnoceni, vysledky
    import datetime
    monkeypatch.setattr(config, "DATA", tmp_path)
    assert vysledky.shoda_tymu("Florida Panthers", "Panthers") and vysledky.shoda_tymu("LA Lakers", "Los Angeles Lakers")
    assert not vysledky.shoda_tymu("Los Angeles Rams", "Los Angeles Chargers")
    nhl = {"sport": "hokej", "liga": "NHL", "home": "Buffalo Sabres", "away": "Columbus Blue Jackets", "h": 5, "a": 2, "final": True,
           "extra": {"reg_h": 5, "reg_a": 2, "prodlouzeni": False, "sog_h": 36, "sog_a": 26}}
    nfl = {"sport": "americky-fotbal", "liga": "NFL", "home": "kansas city chiefs", "away": "las vegas raiders", "h": 27, "a": 20, "final": True, "extra": {}}
    ot = {"sport": "hokej", "liga": "NHL", "home": "Florida Panthers", "away": "Washington Capitals", "h": 3, "a": 4, "final": True,
          "extra": {"reg_h": 3, "reg_a": 3, "prodlouzeni": True, "sog_h": 30, "sog_a": 29}}
    def r(zapas, trh, vyber, kurz=1.5):
        return {"zapas": zapas, "trh": trh, "vyber": vyber, "kurz": kurz, "p": 0.6}
    assert vyhodnoceni.rozhodni(r("Buffalo Sabres - Columbus Blue Jackets", "Zápas", "Buffalo Sabres"), nhl)[0] == 1
    assert vyhodnoceni.rozhodni(r("Buffalo Sabres - Columbus Blue Jackets", "Počet gólů v zápase 5.5", "+ 5.5"), nhl)[0] == 1
    assert vyhodnoceni.rozhodni(r("Buffalo Sabres - Columbus Blue Jackets", "Počet gólů v zápase 7.5", "+ 7.5"), nhl)[0] == 0
    assert vyhodnoceni.rozhodni(r("Buffalo Sabres - Columbus Blue Jackets", "Počet střel na branku v zápase 60.5", "+ 60.5"), nhl)[0] == 1
    assert vyhodnoceni.rozhodni(r("Florida Panthers - Washington Capitals", "Zápas", "Washington Capitals"), ot)[0] == 0    # základní doba 3:3 = remíza
    assert vyhodnoceni.rozhodni(r("Florida Panthers - Washington Capitals", "Zápas (včetně prodloužení)", "Washington Capitals"), ot)[0] == 1
    assert vyhodnoceni.rozhodni(r("Florida Panthers - Washington Capitals", "Počet střel na branku v zápase 50.5", "+ 50.5"), ot)[0] is None
    assert vyhodnoceni.rozhodni(r("Kansas City Chiefs - Las Vegas Raiders", "Zápas", "1"), nfl)[0] == 1
    assert vyhodnoceni.rozhodni(r("Kansas City Chiefs - Las Vegas Raiders", "Počet bodů v zápase 45.5", "- 45.5"), nfl)[0] == 0
    assert vyhodnoceni.rozhodni(r("Kansas City Chiefs - Las Vegas Raiders", "Hráč X yardy", "+ 80.5"), nfl)[0] is None
    # evidence + vyhodnocení end-to-end s podstrčenými výsledky
    start = "2026-11-06T22:00:00"
    univ = [{"sport": "hokej", "zapas": "Buffalo Sabres - Columbus Blue Jackets", "start": start, "liga": "NHL", "trh": "Zápas", "vyber": "Buffalo Sabres", "kurz": 1.5, "p": 0.62}]
    tik = {"denni": {"noze": [dict(univ[0], vyber="Buffalo Sabres"), {"sport": "americky-fotbal", "zapas": "Kansas City Chiefs - Las Vegas Raiders", "start": start, "trh": "Zápas", "vyber": "1", "kurz": 1.4, "p": 0.7}]},
           "denni_alt": None, "pyramida": [{"kolo": 1, "tiket": {"noze": [dict(univ[0])]}, "alt": None}]}
    assert vyhodnoceni.zaloguj("2026-11-06", univ, tik) == 2                    # stejná sázka v tiketu a výběru se zapíše jednou
    monkeypatch.setattr(vysledky, "ziskej", lambda d, log=print, cache=True: [nhl, nfl])
    assert vyhodnoceni.vyhodnot(datetime.datetime(2026, 11, 7, 12, 0)) == 2
    s = vyhodnoceni.souhrn()
    assert s["vyhodnoceno"] == 2 and s["sporty"]["hokej"]["vyslo"] == 1
    assert "hokej 1/1" in vyhodnoceni.souhrn_text(s)


def test_espn_ctecka_a_cache(monkeypatch, tmp_path):
    import json
    from bot import config, vysledky
    monkeypatch.setattr(config, "DATA", tmp_path)
    ev = {"content": {"sbData": {"events": [
        {"date": "2026-11-06T01:00Z", "status": {"type": {"completed": True}}, "competitions": [{"competitors": [
            {"homeAway": "home", "score": "27", "team": {"displayName": "Kansas City Chiefs"}},
            {"homeAway": "away", "score": "20", "team": {"displayName": "Las Vegas Raiders"}}]}]},
        {"date": "2026-11-06T03:00Z", "status": {"type": {"completed": False}}, "competitions": [{"competitors": [
            {"homeAway": "home", "score": "0", "team": {"displayName": "A"}}, {"homeAway": "away", "score": "0", "team": {"displayName": "B"}}]}]}]}}}
    monkeypatch.setattr(vysledky, "_get", lambda url, timeout=30: json.dumps(ev))
    monkeypatch.setattr(vysledky, "ESPN", [("americky-fotbal", "NFL", "nfl")])
    v = vysledky.espn("2026-11-06", log=lambda *a: None)
    assert len(v) == 2 and v[0]["final"] and v[0]["h"] == 27 and not v[1]["final"]
    assert vysledky.najdi([x for x in v if x["final"]], "Kansas City Chiefs - Las Vegas Raiders", sport="americky-fotbal")["a"] == 20


def test_ucici_papirove_tipy(tmp_path, monkeypatch):
    import datetime
    from bot import config, ucici, vysledky
    monkeypatch.setattr(config, "DATA", tmp_path)
    ted = datetime.datetime(2026, 11, 7, 6, 0)
    z = [{"sport": "hokej", "turnaj": "NHL", "nazev": "Buffalo Sabres - Columbus Blue Jackets", "start": "2026-11-07T20:00",
          "dvou": [{"n": "Zápas", "o": [("Buffalo Sabres", 1.6), ("Columbus Blue Jackets", 2.4)]},
                   {"n": "Počet gólů v zápase 5.5", "o": [("+ 5.5", 1.9), ("- 5.5", 1.9)]},
                   {"n": "Hráč dá gól", "o": [("Ano", 2.0), ("Ne", 1.8)]}]},
         {"sport": "hokej", "turnaj": "AHL", "nazev": "A - B", "start": "2026-11-07T20:00", "dvou": [{"n": "Zápas", "o": [("A", 1.5), ("B", 2.5)]}]}]
    assert ucici.zaloguj("2026-11-07", z, ted) == 4            # jen NHL a jen vyhodnotitelné trhy (2x vítěz, 2x gólů)
    assert ucici.zaloguj("2026-11-07", z, ted) == 0            # podruhé se nic nezduplikuje
    assert "Hráč dá gól" in (tmp_path / "ucici_nerozpoznane.json").read_text(encoding="utf-8")
    nhl = {"sport": "hokej", "liga": "NHL", "home": "Buffalo Sabres", "away": "Columbus Blue Jackets", "h": 5, "a": 2, "final": True,
           "extra": {"reg_h": 5, "reg_a": 2, "prodlouzeni": False, "sog_h": 36, "sog_a": 26}}
    monkeypatch.setattr(vysledky, "ziskej", lambda d, log=print, cache=True: [nhl])
    assert ucici.vyhodnot(datetime.datetime(2026, 11, 8, 7, 0)) == 4
    k = ucici.kalibrace()
    assert k["hokej|vše"]["n"] == 4 and k["hokej|vše"]["uspesnost"] == 0.5


def test_rozbor_vyberu_z_cele_nabidky():
    import json
    from bot import analyza, report, tipsteri
    univ = [{"sport": "snooker", "zapas": "Hawkins B. - Wakelin C.", "start": "2026-11-08T18:00", "liga": "Turnaj", "trh": "Počet framů v zápasu 6.5", "vyber": "Méně než 6.5", "kurz": 1.32, "p": 0.73},
            {"sport": "sipky", "zapas": "West S. - Whitehead C.", "start": "2026-11-08T19:00", "liga": "PDC", "trh": "Vítěz 1. legu", "vyber": "West S.", "kurz": 1.33, "p": 0.72}]
    odp = {"vysledky": [{"id": "Hawkins B. - Wakelin C.", "verdikt": "OK", "duvod": "sedí", "text": "Souvislý rozbor zápasu.", "duvera_gemini": 7, "pro": ["a"], "proti": ["b"], "riziko": "r"},
                        {"id": "West S. - Whitehead C.", "verdikt": "VETO", "duvod": "West odstoupil", "text": "x", "duvera_gemini": 1}]}
    platne, vyrazene = analyza.rozsir_univ(univ, {}, vola_gemini=lambda prompt: json.dumps(odp))
    assert [c["zapas"] for c in platne] == ["Hawkins B. - Wakelin C."] and len(vyrazene) == 1
    c = platne[0]
    assert c["sazej_od"] >= round(1.02 / 0.73, 2) and 1 <= c["duvera"] <= 10
    h = report._tab_univ(platne, "Europe/Prague")
    assert "Souvislý rozbor zápasu." in h and "Sázej od" in h and f"{c['duvera']}/10" in h and "Hawkins" in h
    bez, _ = analyza.rozsir_univ([dict(univ[0])], {}, vola_gemini=lambda prompt: "nesmysl")     # rozbor nejde přečíst: zůstane základ
    assert bez[0]["analyza"]["verdikt"] == "NEOVERENO" and bez[0]["duvera"] >= 1


def test_pyramida_realisticky_kurz_tipsportu():
    """Tiket se skládá podle ODHADU kurzu Tipsportu: drobné kurzy 1.05 se nesčítají, jedna silná noha vyhraje nad dvěma slabými."""
    import time
    from bot import tikety
    def n(z, k, p):
        return {"sport": "s", "zapas": z, "trh": "t", "vyber": "v", "kurz": k, "p": p, "zdroj": "trh", "duvera": 6}
    noh = [n("A", 1.06, 0.935), n("B", 1.06, 0.935), n("C", 1.30, 0.80), n("D", 1.9, 0.52)]
    t = tikety.nejlepsi_tiket(noh, 1.1, 0.03, srazka=0.12, shrink=0.01)
    assert [c["zapas"] for c in t["noze"]] == ["C"] and t["kurz_tipsport_odhad"] >= 1.1 * 1.03
    assert t["noze"][0]["sazej_od"] >= 1.1
    s = tikety.nejlepsi_tiket(noh, 1.1, 0.0)                     # bez srážky by se skládaly drobné kurzy
    assert len(s["noze"]) == 2
    import random
    random.seed(1)
    velka = [n(f"Z{i}", round(random.uniform(1.08, 4), 2), round(random.uniform(0.2, 0.9), 2)) for i in range(400)]
    t0 = time.time()
    for prah in tikety.PRAHY_PYRAMIDY:
        assert tikety.nejlepsi_tiket(velka, prah, 0.03, srazka=0.12, shrink=0.01)
    assert time.time() - t0 < 20


def test_report_nove_sekce():
    import datetime
    from bot import report, tikety, config
    cfg = config.nacti_cfg()
    st = "2026-11-12T18:00:00+00:00"
    def f(zapas, rodina, kurz, edge, p=0.55):
        return {"zapas": zapas, "liga": "L", "start": st, "trh": "Rohy: více než 9.5", "kurz_fortuna": kurz, "p": p, "p_model": p, "p_trh": p - 0.03,
                "edge": edge, "sazej_od": 1.9, "rodina": rodina, "analyza": {"verdikt": "OK", "duvod": "sedí", "text": "Souvislý rozbor."}}
    fort = [f("A - B", "Fotbal: rohy", 1.95, 0.08), f("C - D", "Fotbal: rohy", 1.60, 0.12), f("E - F", "Tenis: esa", 2.2, 0.20), f("G - H", "Fotbal: střely na bránu", 2.1, 0.05)]
    assert [x["zapas"] for x in report.vyber_fild(fort, cfg)] == ["A - B", "G - H"]            # jen statistické trhy a kurz od 1.80
    assert report.vyber_value_drop(fort, cfg)[0]["zapas"] == "E - F"                             # největší hrana napřed
    ted = datetime.datetime(2026, 11, 12, 6, 0, tzinfo=datetime.timezone.utc)
    zap = [{"sport": "fotbal", "nazev": "X - Y", "turnaj": "L", "start": st, "dvou": [{"n": "Góly", "o": [["Více než 0.5", 1.07], ["Méně než 0.5", 9.0]]}]},
           {"sport": "hokej", "nazev": "P - Q", "turnaj": "NHL", "start": st, "dvou": [{"n": "Vítěz", "o": [["P", 2.1], ["Q", 1.75]]}]}]
    j = tikety.jistoty(zap, [], cfg, ted)
    assert len(j) == 1 and j[0]["zapas"] == "X - Y" and j[0]["p"] >= 0.85                       # kurz 1.07 je tu v pořádku, p musí být vysoká
    univ = [{"sport": "hokej", "zapas": "P - Q", "liga": "NHL", "start": st, "trh": "Vítěz", "vyber": "Q", "kurz": 1.75, "p": 0.62, "sazej_od": 1.7, "duvera": 6,
             "analyza": {"verdikt": "OK", "duvod": "ok", "text": "Rozbor hokeje."}}]
    h = report.sestav_report("2026-11-12", [], [], "", {"vše": {"n": 0}}, "Europe/Prague", fort=fort, univ=univ, jist=[{**j[0], "duvera": 7}], cfg=cfg)
    poradi = [h.index(f"<h2 id='{x}'>") for x in ("vd", "fild", "jist", "uc", "tip", "den", "pyr")]       # Fortuna napřed, pak Tipsport (1.30+, tiket, Pyramida)
    assert poradi == sorted(poradi)                                                              # tabulky -> analýzy -> Pyramida na konci
    assert "Souvislý rozbor." in h and "Rozbor hokeje." in h


def test_prehled_uceni():
    from bot import prehled, report
    def r(i, datum, sport, kurz, p, y, skup="vyber"):
        return {"id": f"{datum}|{i}", "datum": datum, "sport": sport, "liga": "L", "zapas": f"A{i} - B{i}", "start": "", "trh": "Vítěz", "vyber": "A",
                "kurz": str(kurz), "p": str(p), "zdroj": "trh", "skupina": skup, "vysledek": y, "duvod": ""}
    nohy = [r(1, "2026-11-11", "hokej", 1.5, 0.64, "1"), r(2, "2026-11-11", "hokej", 1.6, 0.6, "0", "jistota"), r(3, "2026-11-11", "basketbal", 1.3, 0.75, ""),
            r(4, "2026-11-10", "hokej", 1.5, 0.64, "1")]
    uc = [r(10 + i, f"2026-11-{10 + i % 2}", "hokej", 1.8, 0.55, str(i % 2)) for i in range(20)] + [r(1, "2026-11-11", "hokej", 1.5, 0.64, "1")]   # id 1 duplicitní -> jednou
    u = prehled.vypocti("2026-11-12", nohy, uc)
    assert u["zapsano"] == 4 + 20 and u["vyhodnoceno"] == 3 + 20
    assert u["vcera"]["Nejjistější dne"]["n"] == 1 and u["chyby"][0]["zapas"] == "A2 - B2"
    m100 = u["mety"][0]
    assert m100["stav"] == 23 and abs(m100["podil"] - 0.115) < 1e-9 and m100["dny"] == 2 and m100["eta"] > "2026-11-12"
    assert u["sporty"]["hokej"]["n"] == 23 and "1.6–2" in u["pasma"] or any("1.6" in k for k in u["pasma"])
    h = report.sestav_report("2026-11-12", [], [], "", {"vše": {"n": 0}}, "Europe/Prague", uceni=u, model_text="Brier +3 %")
    assert "Učení bota" in h and "Kde se bot včera spletl" in h and "Postup k dalším metám" in h and h.index("<h2 id='uc'>") < h.index("<h2 id='pyr'>")
    assert "Přehled se nepodařilo" in report._tab_uceni(None)


def test_vysledky_z_api_fortuny(monkeypatch, tmp_path):
    """Čtečka výsledků Fortuny: skóre i WINNING/LOSING/VOIDED u trhů, spárování podle názvu a času, nevyhodnotí rozehrané."""
    import datetime
    from bot import config, fortuna, vyhodnoceni, vysledky_fortuna as vf
    vf._CACHE.clear()
    monkeypatch.setattr(config, "DATA", tmp_path)

    def mk(nazev, odds):
        return {"id": "m1", "name": nazev, "startDatetime": int(datetime.datetime(2026, 11, 11, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000),
                "score": {"homeScore": 4, "awayScore": 2}}
    trhy = [{"fixtureId": "m1", "name": "Výsledek zápasu", "outcomes": [
                {"name": "1", "longName": "Charlotte", "result": "WINNING"}, {"name": "2", "longName": "Providence", "result": "LOSING"}, {"name": "0", "longName": "Remíza", "result": "LOSING"}]},
            {"fixtureId": "m1", "name": "Počet gólů v zápasu 5.5", "outcomes": [
                {"name": "Více než 5.5", "longName": "Více než 5.5", "result": "VOIDED"}, {"name": "Méně než 5.5", "longName": "Méně než 5.5", "result": "VOIDED"}]},
            {"fixtureId": "m1", "name": "Počet gólů v zápasu 6.5", "outcomes": [
                {"name": "Více než 6.5", "longName": "Více než 6.5", "result": None}, {"name": "Méně než 6.5", "result": None}]}]

    class K:
        def __init__(self, pauza=0): pass
        def get(self, u):
            if "/sports?" in u: return [{"id": "s1", "name": "Hokej"}, {"id": "s2", "name": "Tenis"}]
            if "/sport/s1/tournaments" in u: return {"tournaments": [{"id": "t1", "name": "AHL"}]}
            if "/tournament/t1/matches" in u: return {"fixtures": [mk("Charlotte - Providence", None)], "markets": trhy}
            if "/fixture/m1?date=2026-11-11&markets=true" in u:        # detail se všemi trhy (hráči, rohy...)
                return {"fixture": {"id": "m1", "score": {"homeScore": 4, "awayScore": 2}},
                        "markets": [{"fixtureId": "m1", "name": "Střely hráče Novák: více než 2.5", "outcomes": [
                            {"name": "Ano", "result": "WINNING"}, {"name": "Ne", "result": "LOSING"}]}]}
            raise AssertionError(u)
    monkeypatch.setattr(fortuna, "Klient", K)
    def r(trh, vyber, zapas="Charlotte - Providence"):
        return {"id": trh + vyber, "datum": "2026-11-10", "sport": "hokej", "liga": "AHL", "zapas": zapas, "start": "2026-11-11T00:00:00+00:00", "trh": trh, "vyber": vyber,
                "kurz": "2.0", "p": "0.5", "zdroj": "trh", "skupina": "vyber", "vysledek": "", "duvod": ""}
    rows = [r("Výsledek zápasu", "Charlotte"), r("Výsledek zápasu", "Providence"), r("Počet gólů v zápasu 5.5", "Více než 5.5"),
            r("Počet gólů v zápasu 6.5", "Méně než 6.5"), r("Výsledek zápasu", "Charlotte", "Jiný - Zápas"),
            r("Střely hráče Novák: více než 2.5", "Ano")]
    ted = datetime.datetime(2026, 11, 12, 6, 0, tzinfo=datetime.timezone.utc)
    n = vyhodnoceni.vyhodnot_radky(rows, ted, log=lambda *a: None)
    assert [x["vysledek"] for x in rows[:3]] == ["1", "0", "V"] and rows[5]["vysledek"] == "1" and n == 3                        # VOIDED se nepočítá do úspěšnosti
    assert rows[3]["vysledek"] == "" and rows[4]["vysledek"] == ""                                # trh bez výsledku / zápas nenalezen zůstane čekat
    assert vyhodnoceni.souhrn(rows)["vyhodnoceno"] == 3


def test_ucici_vse_sporty_a_cas_bez_zony(tmp_path, monkeypatch):
    """Rozšířený sběr: všechny sporty a trhy; čas bez zóny se vyhodnotí (dřív TypeError); limit řádků za den."""
    import datetime
    from bot import config, ucici, vyhodnoceni
    monkeypatch.setattr(config, "DATA", tmp_path)
    ted = datetime.datetime(2026, 11, 12, 6, 0, tzinfo=datetime.timezone.utc)
    st = (ted + datetime.timedelta(hours=3)).isoformat()
    z = [{"sport": "volejbal", "nazev": "A - B", "turnaj": "Liga", "start": st, "dvou": [{"n": "Počet bodů hráče X: více než 10.5", "o": [["Ano", 1.8], ["Ne", 1.95]]}]},
         {"sport": "tenis", "nazev": "C - D", "turnaj": "ATP", "start": st, "dvou": [{"n": "Počet es 12.5", "o": [["Více než 12.5", 1.9], ["Méně než 12.5", 1.85]]}]}]
    assert ucici.zaloguj("2026-11-12", z, ted) == 0                                          # výchozí = jen vyhodnotitelné ligy
    n = ucici.zaloguj("2026-11-12", z, ted, cfg={"ucici": {"vse": True}})
    assert n == 4
    ucici.zaloguj("2026-11-12", z, ted, cfg={"ucici": {"vse": True, "max_radku_den": 1}})   # limit: nic dalšího
    rows = ucici.vsechny_radky()
    r = rows[0]
    r["start"] = (ted - datetime.timedelta(days=1)).replace(tzinfo=None).isoformat(timespec="minutes")   # bez zóny
    vyhodnoceni.vyhodnot_radky([r], ted, log=lambda *a: None)                                # nesmí spadnout
    assert r["start"].endswith("+00:00")


def test_horni_prehled_vcera_a_rozklik(tmp_path, monkeypatch):
    """Horní přehled (období, koláč), včerejší vyhodnocení po kategoriích vč. tiketů a Pyramidy, Tipsport 1.30 řazený dle p s časem a rozklikem."""
    from bot import config, prehled, report, vyhodnoceni
    monkeypatch.setattr(config, "DATA", tmp_path)

    def noha(i, n, kurz, p, skup, y, duvod="Fortuna: 3:2"):
        return {"zapas": f"A{i} - B{i}", "sport": "hokej", "liga": "L", "start": "2026-11-11T17:00:00+00:00", "trh": "Vítěz", "vyber": f"A{i}", "kurz": kurz, "p": p,
                "zdroj": "trh", "sazej_od": 1.35, "duvera": 7}
    n1, n2, n3 = noha(1, 0, 1.45, 0.60, "", ""), noha(2, 0, 1.40, 0.80, "", ""), noha(3, 0, 1.5, 0.7, "", "")
    tik = {"denni": {"kurz": 2.03, "p": 0.4, "min_celkovy_kurz": 2.0, "noze": [n1, n2]}, "denni_alt": None,
           "pyramida": [{"kolo": 1, "prah": 1.1, "tiket": {"kurz": 1.4, "p": 0.8, "min_celkovy_kurz": 1.1, "noze": [n2]}, "alt": None},
                        {"kolo": 2, "prah": 2.0, "tiket": {"kurz": 2.1, "p": 0.4, "min_celkovy_kurz": 2.0, "noze": [n1, n3]}, "alt": None}]}
    vyhodnoceni.zaloguj("2026-11-11", [n1, n2], tik, [n3], vd=[n3], fild=[])
    rows = vyhodnoceni.nacti()
    assert {r["skupina"] for r in rows if r["zapas"] == "A3 - B3"} == {"jistota+valuedrop+pyramida"} or all("valuedrop" in r["skupina"] for r in rows if r["zapas"] == "A3 - B3")
    for r in rows:
        r["vysledek"] = "0" if r["zapas"] == "A1 - B1" else "1"
        r["duvod"] = "Fortuna: 3:2"
    vyhodnoceni.uloz(rows)
    u = prehled.vypocti("2026-11-12", vyhodnoceni.nacti(), [])
    assert u["obdobi"]["vcera"]["stat"]["n"] == 3 and u["obdobi"]["vse"]["stat"]["n"] == 3 and u["obdobi"]["7"]["sporty"]["hokej"]["n"] == 3
    vk = u["vcera_kat"]
    assert [k["klic"] for k in vk["kategorie"]] == ["valuedrop", "vyber", "jistota"] or {k["klic"] for k in vk["kategorie"]} >= {"valuedrop", "vyber", "jistota"}
    t = {x["klic"]: x["vysledek"] for x in vk["tikety"]}
    assert t["denni"] == "0" and t["pyr1"] == "1" and t["pyr2"] == "0"
    assert 0 <= u["dalsi_meta"]["podil"] <= 1
    fort_an = {"text": "Rozbor jedna.", "verdikt": "OK", "duvod": "d"}
    univ = [{"zapas": "Nízká - X", "sport": "hokej", "liga": "L", "start": "2026-11-12T17:00:00+00:00", "trh": "Vítěz", "vyber": "Nízká", "kurz": 1.4, "sazej_od": 1.3, "p": 0.6, "duvera": 6, "analyza": fort_an},
            {"zapas": "Vysoká - Y", "sport": "hokej", "liga": "L", "start": "2026-11-12T19:30:00+00:00", "trh": "Vítěz", "vyber": "Vysoká", "kurz": 1.5, "sazej_od": 1.4, "p": 0.9, "duvera": 8, "analyza": {"text": "Rozbor dvě."}}]
    pyr = [{"kolo": k, "prah": 1.0 + k, "tiket": {"kurz": 1.0 + k, "p": 0.5, "duvera": 5, "hrana": 0.0, "min_celkovy_kurz": 1.0 + k, "noze": [n2]}, "alt": None} for k in range(1, 11)]
    h = report.sestav_report("2026-11-12", [], [], "", {"vše": {"n": 0}}, "Europe/Prague", univ=univ, tik={"denni": None, "pyramida": pyr}, uceni=u)
    tip = h[h.index("<h2 id='tip'"):h.index("<h2 id='den'")]
    assert tip.index("Vysoká - Y") < tip.index("Nízká - X")                      # nejvyšší pravděpodobnost nahoře
    assert "12.11. 20:30" in tip and "class='klik'" in tip and "Rozbor dvě." in tip and "class='roz'" in tip
    assert h.count("<h3>Kolo ") == 10                                           # Pyramida celá, všech 10 kol
    assert h.index("id='vcera'") < h.index("id='vd'") and "Včerejší vyhodnocení (11. 11. 2026)" in h and "Postup k další úpravě modelu" in h and "data-k='vcera'" in h
    assert "✔ VÝHRA (3:2)" in h and "✖ PROHRA" in h


def test_overeni_segmentu():
    """Segment je 'ověřen' jen když zisk platí na objevném i na novějším (nepoužitém) období; náhodný šum ne."""
    import random
    from bot import overeni
    random.seed(1)
    def r(i, den, sport, p_real, kurz=2.0, trh="Počet gólů: Více než 5.5"):
        return {"id": f"{den}{i}{sport}", "datum": den, "sport": sport, "zapas": f"A{i}{sport}{den}", "start": den, "trh": trh, "vyber": "Více",
                "kurz": str(kurz), "p": "0.5", "vysledek": "1" if random.random() < p_real else "0"}
    dny = [f"2026-11-{d:02d}" for d in range(1, 15)]
    rows = [r(i, d, "hokej", 0.62) for d in dny for i in range(30)] + [r(i, d, "tenis", 0.5) for d in dny for i in range(30)]
    seg = overeni.vypocti(rows)
    kh = ("hokej", "over/under", "2–2.6")
    assert overeni.rodina("Góly Zibanejad Mika v zápase: Dá gól") == "hráč: gól/bod" and overeni.rodina("Výsledek zápasu", "Sparta") == "vítěz"
    assert seg[kh]["stav"] == "ověřeno"                      # skutečně 62 % při kurzu 2.0 (čekáno 50 %): zisk drží na obou obdobích
    assert seg[("tenis", "over/under", "2–2.6")]["stav"] != "ověřeno"      # férová mince: nikdy ověřeno
    krat = overeni.vypocti([x for x in rows if x["datum"] < "2026-11-05"])
    assert all(v["stav"] == "málo dat" for v in krat.values())  # málo dní -> nic se neověřuje
    x = {"sport": "hokej", "trh": "Počet gólů: Více než 5.5", "vyber": "Více", "kurz": 2.0}
    overeni.oznac([x], seg); assert x["overeni"] == "ověřeno"


def test_kapital_vklady_a_html(tmp_path):
    import json, re, subprocess
    from bot import kapital, report
    r = [{"zapas": "A - B", "start": "2026-11-16T17:00:00+00:00", "sport": "fotbal", "trh": "Více než 1.5", "vyber": "", "kurz": 1.45, "p": 0.82, "overeni": "ověřeno"},
         {"zapas": "C - D", "start": "2026-11-16T18:00:00+00:00", "sport": "hokej", "trh": "Výsledek", "vyber": "C", "kurz": 1.40, "p": 0.80, "overeni": "kandidát"},
         {"zapas": "E - F", "start": "2026-11-16T19:00:00+00:00", "sport": "tenis", "trh": "Výsledek", "vyber": "E", "kurz": 1.30, "p": 0.85, "overeni": "málo dat"},
         {"zapas": "G - H", "start": "2026-11-16T19:00:00+00:00", "sport": "fotbal", "trh": "Více než 0.5", "vyber": "", "kurz": 1.30, "p": 0.70, "overeni": "ověřeno"}]
    o = kapital.vklady(6797.77, r)
    assert o[0]["vklad"] > 0 and o[0]["vklad"] % 10 == 0
    assert 0 < o[1]["vklad"] < o[0]["vklad"]                      # kandidát jen zlomkem
    assert o[2]["vklad"] == 0 and o[2]["duvod"] == "segment není ověřen"
    assert o[3]["vklad"] == 0 and "bez hrany" in o[3]["duvod"]    # p 0,70 při kurzu 1,30 hranu nemá
    assert sum(x["vklad"] for x in o) <= 6797.77 * 0.08 + 10
    assert len(kapital.kandidati(r, r)) == 4                      # duplicity se sloučí
    h = kapital.sekce(r)
    assert "id='kapIn'" in h and "<script src" not in h
    if subprocess.run(["which", "node"], capture_output=True).returncode == 0:   # JS musí dát stejné vklady jako Python
        dat, cfg = [re.search(rf"id='{i}'>(.*?)</script>", h, re.S).group(1) for i in ("kapDat", "kapCfg")]
        js = ("const D=%s,C=%s,K=6797.77;" % (dat, cfg)) + re.search(r"function vypocti\(K\)\{.*?return o\}", kapital.JS, re.S).group(0) + "console.log(JSON.stringify(vypocti(K).map(b=>b.v)))"
        v = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        assert v == [x["vklad"] for x in o]


def test_tip130_max_na_den_a_filtr():
    import re, subprocess
    from bot import report
    univ = [{"zapas": f"T{i} - U{i}", "start": f"2026-11-{16 + i % 2}T{10 + i % 8:02d}:00:00+00:00", "sport": "fotbal", "trh": "Více než 0.5", "vyber": "",
             "kurz": 1.35, "kurz_fortuna": 1.35, "p": 0.60 + i / 100, "sazej_od": 1.3, "overeni": "málo dat"} for i in range(30)]
    v = report.vyber_tip130(univ, "Europe/Prague", {"report": {"tip130_max_na_den": 10}})
    assert len(v) == 20 and all(v[i]["p"] >= v[i + 1]["p"] for i in range(19))
    for den in ("2026-11-16", "2026-11-17"):
        assert sum(report._mistni(c["start"], "Europe/Prague")[:10] == den for c in v) == 10
    h = report._filtr130(v, "Europe/Prague") + "<div id='t130'>" + report._kompakt(v, "Europe/Prague", "x") + "</div>"
    assert "data-d='2026-11-16'" in h and "data-d='2026-11-17'" in h and h.count("data-s='") == 20
    assert "f130" in __import__("bot.report_prehled", fromlist=["x"]).SCRIPT


def test_pyramida_postup_a_cisla():
    from bot import cisla, pyramida, report_prehled
    assert cisla.tis(40425) == "40\u00a0425" and cisla.cz(6797.77) == "6\u00a0797,77" and cisla.kc(1797) == "1\u00a0797\u00a0Kč"
    nohy = [{"id": "w1", "vysledek": "1", "kurz": "1.2"}, {"id": "w2", "vysledek": "1", "kurz": "2.1"}, {"id": "l", "vysledek": "0", "kurz": "3"},
            {"id": "v", "vysledek": "V", "kurz": "1.5"}, {"id": "c", "vysledek": "", "kurz": "1.3"}]

    def tk(d, k, noze, kurz=2.2, prah=None):
        return {"datum": d, "klic": f"pyr{k}", "kurz": kurz, "p": 0.5, "prah": prah or float(k), "noze": noze}
    # den 1: kola 1 a 2 vyhrána, kolo 3 prohra (jedna Pyramida, kola 1-3 za den) -> dosaženo 2
    # den 2: kolo 1 vyhrán, kolo 2 jen díky zrušené noze nedosáhne kurzu -> život; den 3: kolo 2 čeká
    log = [tk("2026-11-12", 1, ["w1"], 1.2, 1.1), tk("2026-11-12", 2, ["w2"], 2.1, 2.0), tk("2026-11-12", 3, ["l"], 3.0, 3.0),
           tk("2026-11-13", 1, ["w1"], 1.2, 1.1), tk("2026-11-13", 2, ["w2", "v"], 3.15, 2.5), tk("2026-11-14", 2, ["c"], 2.1, 2.0)]
    p = pyramida.postup(log, nohy)
    assert p["behy"] == [{"od": "2026-11-12", "do": "2026-11-12", "dosazeno": 2, "padl_na": 3, "stav": "prohra"}]
    a = p["aktualni"]
    assert a["kolo"] == 2 and a["zivot"] is False and a["ceka"] and p["nejlepsi"] == 2
    assert p["kola"][0]["n"] == 2 and p["kola"][0]["vyhry"] == 2 and p["kola"][1]["cena"] is None and p["kola"][3]["cena"] == "50 Netů"
    # kolo 4 se za jeden den nepřidá k předchozím (jen kola 1-3 za den)
    log2 = [tk("2026-11-12", k, ["w1"], 1.2, float(k)) for k in range(1, 6)]
    assert pyramida.postup(log2, nohy)["aktualni"]["kolo"] == 4
    h = report_prehled.pyramida_postup({"pyramida": p})
    assert "kolo <b>2 z 10</b>" in h and "prohra v 3. kole" in h and "class='pyr'" in h and "50 Netů" in h


def test_vysledky_podle_id_zapasu(monkeypatch, tmp_path):
    """Zápas se k sázce spáruje podle id Fortuny, i když se názvy liší nebo turnaj výsledky nevrací (404): výsledek se vezme z detailu podle id."""
    import datetime, json
    from bot import config, fortuna, vyhodnoceni, vysledky_fortuna as vf
    vf._CACHE.clear()
    monkeypatch.setattr(config, "DATA", tmp_path)
    start = "2026-11-11T00:00:00+00:00"
    nab = [{"id": "ufo:mtch:A", "nazev": "Sparta Praha - Hradec Králové", "start": start}, {"id": "ufo:mtch:B", "nazev": "MASONIC - SAW Youngsters", "start": start}]
    (tmp_path / "fortuna_nabidka_2026-11-10.json").write_text(json.dumps(nab), encoding="utf-8")
    ms = int(datetime.datetime(2026, 11, 11, tzinfo=datetime.timezone.utc).timestamp() * 1000)

    class K:
        def __init__(self, pauza=0): pass
        def get(self, u):
            if "/sports?" in u: return [{"id": "s1", "name": "Hokej"}]
            if "/sport/s1/tournaments" in u: return {"tournaments": [{"id": "t1", "name": "Liga"}, {"id": "t2", "name": "Rozbitý turnaj"}]}
            if "/tournament/t1/matches" in u:
                return {"fixtures": [{"id": "ufo:mtch:A", "name": "Sparta - Hradec", "startDatetime": ms, "score": {"homeScore": 3, "awayScore": 1}}],
                        "markets": [{"fixtureId": "ufo:mtch:A", "name": "Výsledek zápasu", "outcomes": [{"name": "1", "longName": "Sparta Praha", "result": "WINNING"}]}]}
            if "/tournament/t2/matches" in u: raise fortuna.FortunaChyba("HTTP 404")
            if "/fixture/ufo:mtch:B?date=2026-11-11" in u:
                return {"fixture": {"id": "ufo:mtch:B", "score": {"homeScore": 2, "awayScore": 0}},
                        "markets": [{"fixtureId": "ufo:mtch:B", "name": "Handicap map v zápasu", "outcomes": [{"name": "MASONIC +1.5", "result": "WINNING"}]}]}
            raise AssertionError(u)
    monkeypatch.setattr(fortuna, "Klient", K)
    def r(zapas, trh, vyber, sport):
        return {"id": zapas + trh, "datum": "2026-11-10", "sport": sport, "liga": "L", "zapas": zapas, "start": start, "trh": trh, "vyber": vyber, "kurz": "2.0", "p": "0.5",
                "zdroj": "trh", "skupina": "vyber", "vysledek": "", "duvod": ""}
    rows = [r("Sparta Praha - Hradec Králové", "Výsledek zápasu", "Sparta Praha", "hokej"), r("MASONIC - SAW Youngsters", "Handicap map v zápasu", "MASONIC +1.5", "esport-counter-strike")]
    ted = datetime.datetime(2026, 11, 12, 6, 0, tzinfo=datetime.timezone.utc)
    logy = []
    assert vyhodnoceni.vyhodnot_radky(rows, ted, log=logy.append) == 2
    assert [x["vysledek"] for x in rows] == ["1", "1"]
    assert any("dohledáno přímo podle id 1" in l for l in logy)


def test_fortuna_opakuje_pri_vypadku(monkeypatch):
    import io, urllib.error
    from bot import fortuna, main as bm
    monkeypatch.setattr(fortuna.time, "sleep", lambda s: None)
    volani = []

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def otevri(req, timeout=0):
        volani.append(1)
        if len(volani) < 3:
            raise urllib.error.HTTPError(req.full_url, 503, "nedostupné", {}, None)
        return R(b'{"ok": 1}')
    monkeypatch.setattr(fortuna.urllib.request, "urlopen", otevri)
    k = fortuna.Klient(pauza=0)
    k.opakovani = (1, 1, 1)
    assert k.get("https://x/y") == {"ok": 1} and len(volani) == 3
    volani.clear()
    monkeypatch.setattr(fortuna.urllib.request, "urlopen", lambda req, timeout=0: (_ for _ in ()).throw(urllib.error.HTTPError(req.full_url, 404, "x", {}, None)))
    try:
        k.get("https://x/y")
        assert False
    except fortuna.FortunaChyba:
        pass
    # nabídka: dva výpadky a třetí pokus projde
    monkeypatch.setattr(bm.time, "sleep", lambda s: None)
    stav = {"n": 0}

    def nab(**kw):
        stav["n"] += 1
        if stav["n"] < 3:
            raise fortuna.FortunaChyba("HTTP 503")
        return [{"id": "z"}]
    monkeypatch.setattr(fortuna, "nabidka", nab)
    assert bm._nabidka_s_opakovanim({"fortuna": {"pokusy_nabidky": 4, "pauza_nabidky_s": 1}}) == [{"id": "z"}] and stav["n"] == 3


def test_vysledky_vypadek_jednoho_dne_nezahodi_ostatni(monkeypatch, tmp_path):
    import datetime
    from bot import config, fortuna, vysledky_fortuna as vf
    vf._CACHE.clear()
    monkeypatch.setattr(config, "DATA", tmp_path)
    ms = int(datetime.datetime(2026, 11, 11, tzinfo=datetime.timezone.utc).timestamp() * 1000)

    class K:
        def get(self, u):
            if "/sports?date=2026-11-08" in u: raise fortuna.FortunaChyba("HTTP 522")
            if "/sports?date=2026-11-11" in u: return [{"id": "s1", "name": "Hokej"}]
            if "/sport/s1/tournaments" in u: return {"tournaments": [{"id": "t1", "name": "AHL"}]}
            if "/tournament/t1/matches" in u:
                return {"fixtures": [{"id": "ufo:mtch:A", "name": "A - B", "startDatetime": ms, "score": {"homeScore": 1, "awayScore": 0}}], "markets": []}
            raise AssertionError(u)
    logy = []
    z = vf.stahni(["2026-11-08", "2026-11-11"], ["Hokej"], log=logy.append, klient=K())
    assert [x["id"] for x in z] == ["ufo:mtch:A"] and any("522" in l for l in logy)


def test_pyramida_pocita_jen_od_data():
    from bot import pyramida
    nohy = [{"id": "w", "vysledek": "1", "kurz": "1.2"}, {"id": "c", "vysledek": "", "kurz": "1.3"}]
    log = [{"datum": "2026-11-14", "klic": "pyr1", "kurz": 1.2, "p": 0.8, "prah": 1.1, "noze": ["c"]},
           {"datum": "2026-11-20", "klic": "pyr1", "kurz": 1.2, "p": 0.8, "prah": 1.1, "noze": ["w"]}]
    assert pyramida.postup(log, nohy)["aktualni"]["ceka"]
    p = pyramida.postup(log, nohy, {"pyramida": {"od": "2026-11-20"}})
    assert not p["aktualni"]["ceka"] and p["aktualni"]["kolo"] == 2 and p["dnu"] == 1


def test_fortuna_prestane_zkouset_po_sade_vypadku(monkeypatch):
    import urllib.error
    from bot import fortuna
    monkeypatch.setattr(fortuna.time, "sleep", lambda s: None)
    volani = []

    def otevri(req, timeout=0):
        volani.append(1)
        raise urllib.error.HTTPError(req.full_url, 522, "x", {}, None)
    monkeypatch.setattr(fortuna.urllib.request, "urlopen", otevri)
    k = fortuna.Klient(pauza=0)
    k.opakovani = (1, 1)
    for _ in range(10):
        try:
            k.get("https://x/y")
        except fortuna.FortunaChyba:
            pass
    assert len(volani) == fortuna.Klient.MAX_CHYB * 3       # po šesti vyčerpaných výpadcích už žádný další požadavek
    k2 = fortuna.Klient(pauza=0)
    monkeypatch.setattr(fortuna.urllib.request, "urlopen", lambda req, timeout=0: (_ for _ in ()).throw(urllib.error.HTTPError(req.full_url, 404, "x", {}, None)))
    for _ in range(10):
        try:
            k2.get("https://x/y")
        except fortuna.FortunaChyba:
            pass
    assert k2.chyb == 0                                       # 404 výpadek serveru není


def test_stare_sazky_se_dohledaji_podle_id_bez_seznamu_dne(monkeypatch, tmp_path):
    """Seznam výsledků se stahuje jen za poslední dny; sázka starší než 3 dny se dohledá přímo podle id zápasu."""
    import datetime, json
    from bot import config, fortuna, vyhodnoceni, vysledky_fortuna as vf
    vf._CACHE.clear()
    monkeypatch.setattr(config, "DATA", tmp_path)
    start = "2026-11-01T18:00:00+00:00"
    (tmp_path / "fortuna_nabidka_2026-11-01.json").write_text(json.dumps([{"id": "ufo:mtch:Z", "nazev": "Old - Match", "start": start}]), encoding="utf-8")
    dotazy = []

    class K:
        def __init__(self, pauza=0): pass
        def get(self, u):
            dotazy.append(u)
            if "/fixture/ufo:mtch:Z?date=2026-11-01" in u:
                return {"fixture": {"id": "ufo:mtch:Z", "score": {"homeScore": 1, "awayScore": 0}},
                        "markets": [{"fixtureId": "ufo:mtch:Z", "name": "Výsledek zápasu", "outcomes": [{"name": "1", "longName": "Old", "result": "WINNING"}]}]}
            raise AssertionError(u)
    monkeypatch.setattr(fortuna, "Klient", K)
    rows = [{"id": "x", "datum": "2026-11-01", "sport": "hokej", "liga": "L", "zapas": "Old - Match", "start": start, "trh": "Výsledek zápasu", "vyber": "Old", "kurz": "2.0", "p": "0.5",
             "zdroj": "trh", "skupina": "vyber", "vysledek": "", "duvod": ""}]
    assert vyhodnoceni.vyhodnot_radky(rows, datetime.datetime(2026, 11, 20, 6, tzinfo=datetime.timezone.utc), log=lambda m: None) == 1
    assert rows[0]["vysledek"] == "1" and not any("/sports?" in d for d in dotazy)


def test_vysledky_fortuna_vice_linii_pod_jednim_nazvem():
    from bot import vysledky_fortuna as vf
    m = [{"name": "Počet střel v zápasu", "outcomes": [{"name": "Více než 25.5", "result": "WINNING"}, {"name": "Méně než 25.5", "result": "LOSING"}]},
         {"name": "Počet střel v zápasu", "outcomes": [{"name": "Více než 36.5", "result": "WINNING"}, {"name": "Méně než 36.5", "result": "LOSING"}]}]
    t = vf._trhy(m)["pocet strel v zapase"] if "pocet strel v zapase" in vf._trhy(m) else list(vf._trhy(m).values())[0]
    assert len(vf._trhy(m)) == 1 and len(t) == 4


def test_poslat_wa_odesle_odlozenou_zpravu(tmp_path, monkeypatch):
    from bot import main, config, report
    monkeypatch.setattr(config, "nacti_cfg", lambda: {"nastaveni": {"zona": "Europe/Prague"}})
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.delenv("PAGES_URL", raising=False)
    poslano = []
    monkeypatch.setattr(report, "posli_wa", lambda t: poslano.append(t))
    main.poslat_wa_po_zverejneni(cekani_s=1, krok_s=1)            # bez souboru se nic neodešle
    assert poslano == []
    (tmp_path / "wa_cekajici.txt").write_text("ahoj", encoding="utf-8")
    main.poslat_wa_po_zverejneni(cekani_s=1, krok_s=1)
    assert poslano == ["ahoj"] and not (tmp_path / "wa_cekajici.txt").exists()


def test_db_postavi_a_pohledy_pocitaji(tmp_path, monkeypatch):
    import gzip, json, sqlite3
    from bot import config, db
    (tmp_path / "ucici").mkdir()
    (tmp_path / "vysledky").mkdir()
    (tmp_path / "hist").mkdir()
    nab = [{"id": "ufo:mtch:1", "nazev": "A - B", "home": "A", "away": "B", "start": "2026-11-26T17:45:00+00:00", "sport": "fotbal", "turnaj": "L", "turnaj_id": "t", "kategorie": "k",
            "trhy": [{"nazev": "Počet gólů v zápasu 2.5", "typ": "Počet gólů", "vysledky": [{"nazev": "Více než 2.5", "kurz": 1.9}, {"nazev": "Méně než 2.5", "kurz": 1.9}]}],
            "nohy": [{"trh": "goly", "linie": 2.5, "strana": "over", "kurz": 1.9}]}]
    (tmp_path / "fortuna_nabidka_2026-11-26.json").write_text(json.dumps(nab), encoding="utf-8")
    with gzip.open(tmp_path / "ucici" / "2026-11-26.csv.gz", "wt", encoding="utf-8") as f:
        f.write("id,datum,sport,liga,zapas,start,trh,vyber,kurz,p,zdroj,skupina,vysledek,duvod,sazej_od,duvera\n"
                "x1,2026-11-26,fotbal,L,A - B,2026-11-26T18:45,t,Více než 2.5,2.0,0.5,trh,ucici,1,,,\n"
                "x2,2026-11-26,fotbal,L,A - B,2026-11-26T18:45,t,Méně než 2.5,2.0,0.5,trh,ucici,0,,,\n"
                "x3,2026-11-26,fotbal,L,A - B,2026-11-26T18:45,t,Více než 3.5,4.0,0.25,trh,ucici,,,,\n")
    monkeypatch.setattr(config, "DATA", tmp_path)
    p = db.postav(tmp_path / "t.sqlite", log=lambda *a: None)
    c = sqlite3.connect(tmp_path / "t.sqlite")
    assert p["nabidka"] == 2 and p["prilezitosti"] == 3
    assert c.execute("select count(*) from v_nabidka").fetchone()[0] == 2
    assert c.execute("select zapas_id from prilezitosti limit 1").fetchone()[0] == "ufo:mtch:1"
    assert c.execute("select n, roi_plochy_vklad from v_kalibrace_sport_kurz").fetchone() == (2, 0.0)
    assert c.execute("select sum(n) from v_nevyhodnocene").fetchone()[0] == 1


def test_kalibrace_p_pouzije_jen_overenou(tmp_path, monkeypatch):
    import random
    from bot import config, kalibrace_p
    monkeypatch.setattr(config, "DATA", tmp_path)
    kalibrace_p._CACHE.clear()
    random.seed(1)
    rows = []
    for d in range(10):
        for i in range(1500):
            p = random.uniform(0.2, 0.8)
            skut = random.random() < (0.5 + (p - 0.5) * 0.8)          # trh je příliš krajní -> oprava má pomoci
            for vyb, pp, y in (("A", p, skut), ("B", 1 - p, not skut)):
                rows.append({"datum": f"2026-11-{10 + d}", "zapas": f"z{d}-{i}", "trh": "t", "sport": "hokej", "vyber": vyb, "p": str(pp), "vysledek": "1" if y else "0"})
    v = kalibrace_p.uloz(rows, log=lambda *a: None)
    assert v["hokej"]["pouzit"] and v["hokej"]["b"] < 0.9
    kalibrace_p._CACHE.clear()
    assert kalibrace_p.oprav(0.8, "hokej") < 0.8 and kalibrace_p.oprav(0.8, "fotbal") == 0.8


def test_ucici_siroke_trhy_a_strop_na_sport(tmp_path, monkeypatch):
    """Trhy se 4+ možnostmi jdou do skupiny ucici_x a tikety je nevidí; sport s vyčerpaným stropem neblokuje ostatní."""
    import datetime
    from bot import config, fortuna, tikety, ucici
    monkeypatch.setattr(config, "DATA", tmp_path)
    ted = datetime.datetime(2026, 11, 12, 6, 0, tzinfo=datetime.timezone.utc)
    st = (ted + datetime.timedelta(hours=3)).isoformat()
    ms = [{"name": "Přesný výsledek", "kind": "PREMATCH", "outcomes": [{"name": f"{i}:0", "odds": 5.0 + i} for i in range(5)]},
          {"name": "Vítěz zápasu", "kind": "PREMATCH", "outcomes": [{"name": "A", "odds": 1.8}, {"name": "B", "odds": 2.0}]}]
    t = fortuna.vsechny_trhy(ms)
    assert [bool(x.get("x")) for x in t] == [True, False]
    assert len(fortuna.vsechny_trhy(ms, siroce=False)) == 1
    z = [{"sport": "fotbal", "nazev": f"A{i} - B{i}", "turnaj": "L", "start": st,
          "dvou": [{"n": "Výsledek", "o": [["1", 2.0], ["2", 2.0]]}]} for i in range(3)]
    z.append({"sport": "hazena", "nazev": "C - D", "turnaj": "L", "start": st,
              "dvou": [{"n": "Přesný", "o": [[f"{i}", 6.0] for i in range(6)], "x": 1},
                       {"n": "Vítěz", "o": [["C", 1.9], ["D", 1.9]]}]})
    cfg = {"ucici": {"vse": True, "max_radku_sport": 2}}
    ucici.zaloguj("2026-11-12", z, ted, cfg=cfg)
    rows = ucici.vsechny_radky()
    assert sum(r["sport"] == "fotbal" for r in rows) == 2          # strop na sport
    assert sum(r["sport"] == "hazena" and r["skupina"] == "ucici" for r in rows) == 2
    assert sum(r["skupina"] == "ucici_x" for r in rows) == 6


def test_sporty_budiky_a_sekce_v_reportu():
    from bot import report, report_prehled
    st = {"n": 3000, "vyslo": 1500, "uspesnost": 0.5, "cekano": 0.49, "roi": -0.05, "brier": 0.25}
    u = {"sporty": {"hokej": st, "tenis": {**st, "n": 50}}, "segmenty": {("hokej", "over/under", "1.5–2"): {"stav": "kandidát"}}}
    h = report_prehled.sporty_budiky(u, {"hokej": {"pouzit": True, "b": 0.93}}, {})
    assert h.count("bud-karta") == 2 and "Hokej" in h and "POUŽITA" in h and "kandidát" in h and "sbírá se" in h
    assert report_prehled.sporty_budiky(None) == "" and report_prehled.sporty_budiky({"sporty": {}}) == ""


def test_rozhodni_tip_modelu_se_smerem_v_nazvu_trhu():
    """Tip modelu má vyber prázdný a směr jen v názvu trhu; dřív zůstal nevyhodnocen a zablokoval Pyramidu."""
    from bot import vyhodnoceni
    r = {"trh": "Góly v zápase: více než 2.5", "vyber": "", "zapas": "Alavés - A Coruňa", "sport": "fotbal"}
    assert vyhodnoceni.rozhodni(r, {"sport": "fotbal", "h": 2, "a": 1})[0] == 1
    assert vyhodnoceni.rozhodni({**r, "trh": "Góly v zápase: méně než 2.5"}, {"sport": "fotbal", "h": 2, "a": 1})[0] == 0
    assert vyhodnoceni.rozhodni(r, {"sport": "fotbal", "h": 1, "a": 1})[0] == 0


def test_stavy_zapsanych_sazek():
    import datetime
    from bot import prehled
    ted = datetime.datetime(2026, 12, 5, 12, 0)
    rows = [{"vysledek": "1", "start": "2026-12-05T08:00:00+00:00"}, {"vysledek": "V", "start": "2026-12-04T08:00"},
            {"vysledek": "", "start": "2026-12-05T20:00:00+00:00"}, {"vysledek": "", "start": "2026-12-01T20:00"}, {"vysledek": "", "start": "chyba"}]
    assert prehled._stavy(rows, ted) == {"ceka": 1, "zruseno": 1, "nevyhodnoceno": 2}


def test_najdi_prohozeny_zapas():
    from bot import vysledky_fortuna as vf
    import datetime
    st = int(datetime.datetime(2026, 11, 30, 9, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)
    z = {"id": "x", "name": "KAMUI - Young Tigeres", "start_ms": st, "h": 0, "a": 2, "trhy": {"vitez zapasu": {"young tigeres": "1", "kamui": "0", "1": "0"}}}
    idx = vf.index([z])
    n = vf.najdi(idx, "Young Tigeres - KAMUI", "2026-11-30T09:00:00+00:00")
    assert n and n["swap"] and (n["h"], n["a"]) == (2, 0)
    assert vf.rozhodni("Vítěz zápasu", "Young Tigeres", n)[0] == "1"
    assert vf.rozhodni("Vítěz zápasu", "1", n)[0] is None


def test_tipsport_zkrat():
    from bot import tipsport
    z = tipsport.zkrat({"zapasy": [{"id": 1, "nameFull": "A - B", "superSport": "Fotbal", "sport": "Fotbal", "competition": "Liga", "dateClosed": "2026-12-06T15:30:00.000+01:00",
                                      "countEventTables": 11, "oppRows": [{"oppsTab": [{"type": "1", "odd": 1.5, "bettingEnabled": True}, {"type": "2", "odd": 2.5, "bettingEnabled": False}]}]}]})
    assert z[0]["start"].startswith("2026-12-06T14:30") and z[0]["hlavni"] == [["1:1.5"]] and not z[0]["dlouhodobe"]


def test_tipsport_zpracuj_a_sekce(tmp_path, monkeypatch):
    import gzip, json
    from bot import tipsport, config
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    raw = tmp_path / "raw"
    raw.mkdir()
    nab = {"zapasy": {"1": {"detail": {"id": 1, "nazev": "A - B", "sport": "Fotbal", "start": "2026-12-06T15:30:00+01:00",
                                       "tab": [{"n": "Počet žlutých karet v zápasu", "sk": ["Karty"], "o": [[11, "Více než 3.5", 2.0, 1], [12, "Méně než 3.5", 1.8, 1]]}]},
                              "analyzy": [{"opp": [11], "kurz": 2.1, "aktualni": 2.0, "roi": 12, "trh": "Počet žlutých karet v zápasu"}]}}}
    vys = {"zapasy": {"1": {"id": 1, "tab": [{"n": "Počet žlutých karet v zápasu", "o": [[11, "Více než 3.5", 2.0, 0, 1], [12, "Méně než 3.5", 1.8, 0, 0]]}]}}}
    with gzip.open(raw / "tipsport_nabidka_2026-12-06_0600.json.gz", "wt", encoding="utf-8") as f:
        json.dump(nab, f)
    with gzip.open(raw / "tipsport_vysledky_2026-12-07_0600.json.gz", "wt", encoding="utf-8") as f:
        json.dump(vys, f)
    s = tipsport.zpracuj(raw, log=lambda *_: None)
    sp = s["sporty"]["Fotbal"]
    assert sp["n"] == 2 and sp["w"] == 1 and abs(sp["pnl"] - 0.0) < 1e-9 and "karty" in sp["rodiny"]
    assert s["analyzy"]["celkem"]["n"] == 1 and "ROI ≥10 %" in s["analyzy"]["pasma_roi"]
    assert tipsport.zpracuj(raw, log=lambda *_: None)["sporty"]["Fotbal"]["n"] == 2          # druhé zpracování nic nepočítá dvakrát
    h = tipsport.sekce_html(s)
    assert "Fotbal" in h and "bud" in h and "Analytici" in h
    assert "Zatím nepřišel žádný snímek" in tipsport.sekce_html({}, rucni={})


def test_tipsport_rucni_nabidka_v_sekci(tmp_path):
    from bot import tipsport
    d = tmp_path / "2026-12-06"
    d.mkdir()
    (d / "nabidka.csv").write_text("sport,soutez,zapas,cas,k1,k10,k0,k02,k2,url,id\nfotbal,L,A - B,2026-12-06 13:00,1.6,1.1,3.8,2.3,5.5,u,1\nfotbal,L,C - D,2026-12-06 15:00,1.3,1.0,5.3,3.4,9.0,u,2\ntenis,T,E - F,2026-12-06 16:00,1.5,,,,2.6,u,3\n", encoding="utf-8")
    (d / "zavody.csv").write_text("sport,soutez,udalost,cas,trh,moznost,kurz,url\nskoky,S,Wisla,2026-12-06 14:20,Vítěz,X,2.7,u\nskoky,S,Wisla,2026-12-06 14:20,Vítěz,Y,5.5,u\n", encoding="utf-8")
    r = tipsport.nacti_rucni(tmp_path)
    assert r["zapasu"] == 3 and r["zavodu"] == 1 and r["sporty"]["fotbal"] == 2
    h = tipsport.sekce_html({}, rucni=r)
    assert "Fotbal" in h and "Tenis" in h and "úpravy modelu" in h and "čeká na první výsledky" in h
