import json
import math

from bot import kombinator as K, report


def _leg(i, p=0.75, kurz=1.3, sport="fotbal", verdikt="OK", duvera=8, trh="Počet gólů", vyber="Méně než 3.5"):
    return {"sport": sport, "zapas": f"A{i} - B{i}", "start": "2026-12-30T18:00:00+00:00", "liga": "L", "trh": trh, "vyber": vyber,
            "kurz": kurz, "p": p, "analyza": {"verdikt": verdikt, "duvera_gemini": duvera}}


def test_vyplata_vsech_kombinaci_je_soucin_minus_jedna():
    # Tipsport: vklad 1 na všechny kombinace -> výplata = Π(1+o) − 1 (ověřeno na tiketu: dvě skupiny 1.22 a 1.25 dají 3.995)
    sk = [{"p": 0.7, "o": 1.22, "nohy": []}, {"p": 0.7, "o": 1.25, "nohy": []}, {"p": 0.6, "o": 1.5, "nohy": []}]
    v = K.vyhodnot_navrh(sk, 1)
    assert v["jednotek"] == 7                                      # 2^3 − 1 kombinací
    assert abs(v["rozpis_chyb"][0]["max"] - ((1 + 1.22) * (1 + 1.25) * (1 + 1.5) - 1)) < 1e-9
    assert abs(next(x for x in v["rozpis_chyb"] if x["chyb"] == 2)["min"] - 1.22) < 1e-9   # vyšla jediná skupina: nejmenší výplata je kurz nejslabší skupiny
    assert abs(sum(x["p"] for x in v["rozpis_chyb"]) - 1) < 1e-9


def test_pocty_kombinaci_a_vklad_pri_15_skupinach():
    n = 15
    assert sum(math.comb(n, k) for k in range(1, n + 1)) == 32767  # stejně jako vklad na tiketu Tipsportu při 1 Kč na kombinaci
    assert [math.comb(n, k) for k in (1, 2, 3, 4, 5)] == [15, 105, 455, 1365, 3003]


def test_ev_souhlasi_s_nahodnou_simulaci():
    import random
    sk = [{"p": 0.75, "o": 1.3, "nohy": []}, {"p": 0.65, "o": 1.5, "nohy": []}, {"p": 0.6, "o": 1.7, "nohy": []}, {"p": 0.7, "o": 1.4, "nohy": []}]
    v = K.vyhodnot_navrh(sk, 2)
    rnd, tot, N = random.Random(1), 0.0, 60000
    for _ in range(N):
        os_ = [g["o"] for g in sk if rnd.random() < g["p"]]
        e = K._e(os_)
        tot += sum(e[j] for j in range(2, len(os_) + 1))
    assert abs(tot / N / v["jednotek"] - 1 - v["ev"]) < 0.02


def test_kandidati_jen_ok_bez_handicapu_a_slabych_sportu():
    univ = [_leg(1), _leg(2, verdikt="NEJISTE"), _leg(3, duvera=6), _leg(4, sport="sipky"), _leg(5, vyber="Litvínov (+2.5)"),
            _leg(6, trh="Handicap v zápase"), _leg(7, p=0.5), _leg(8, kurz=1.05), _leg(9, p=0.8)]
    z = {x["zapas"] for x in K.kandidati(univ, [], {})}
    assert z == {"A1 - B1", "A9 - B9"}


def test_kandidati_jedna_noha_na_zapas():
    a, b = _leg(1, p=0.7), _leg(1, p=0.8, vyber="Více než 1.5")
    k = K.kandidati([a], [b], {})
    assert len(k) == 1 and k[0]["p"] == 0.8


def test_malo_tipu_neni_vhodny_den():
    r = K.navrhni([_leg(i) for i in range(3)], [], {})
    assert not r["vhodny"] and r["tiket"] is None and "Málo tipů" in r["duvod"]


def test_navrh_a_report(tmp_path, monkeypatch):
    monkeypatch.setattr(K, "_cesta", lambda: tmp_path / "kom.csv")
    univ = [_leg(i, p=0.78 - i * 0.01, kurz=1.45, sport=("fotbal", "hokej", "basketbal", "futsal")[i % 4]) for i in range(10)]
    r = K.navrhni(univ, [], {})
    t = r["tiket"]
    assert t and 4 <= t["skupin"] <= 7 and abs(sum(x["p"] for x in t["rozpis_chyb"]) - 1) < 1e-9
    assert t["max_vyplata"] - t["cena_kc"] < 10_000_000
    h = report._kom_html(r, "Europe/Prague")
    assert "id='kom'" in h and ("VHODNÝ DEN" in h) == r["vhodny"]
    assert (report.kom_banner(r) != "") == r["vhodny"]
    assert ("VHODNÝ DEN PRO KOMBINÁTOR" in "\n".join(report._wa_kom(r))) == r["vhodny"]
    assert report.wa_ranni("2026-12-30", [], "", "https://x", "Europe/Prague", kom=r).startswith("🤖")


def test_zaloguj_a_vyhodnoceni(tmp_path, monkeypatch):
    monkeypatch.setattr(K, "_cesta", lambda: tmp_path / "kom.csv")
    univ = [_leg(i, p=0.78 - i * 0.01, kurz=1.45, sport=("fotbal", "hokej", "basketbal", "futsal")[i % 4]) for i in range(10)]
    kom = K.navrhni(univ, [], {})
    assert K.zaloguj("2026-12-30", kom)
    assert K.zaloguj("2026-12-30", kom) and len(K.nacti_log()) == 1       # jeden řádek na den
    nohy = [{"datum": "2026-12-30", "zapas": n["zapas"], "trh": n["trh"], "vyber": n["vyber"], "vysledek": "1"}
            for g in kom["tiket"]["skupiny"] for n in g["nohy"]]
    assert K.vyhodnot(nohy) == 1
    r = K.nacti_log()[0]
    assert r["chyb"] == "0" and float(r["vysledek"]) > 0                  # všechny skupiny vyšly -> zisk
    assert K.souhrn()["vse"]["n"] == 1
    assert K.vyhodnot(nohy) == 0                                          # podruhé už nic
    json.dumps(kom)                                                       # jde uložit do report_vstupy
