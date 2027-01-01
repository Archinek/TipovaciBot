import pytest

from bot import overit_tiket as o
from bot import rozhodci as r

TAB = """<table><thead><tr><th>Name</th><th>#</th><th>Gms</th><th>G/gm</th><th>PP Opp/gm</th><th>Min/gm</th><th>Penl/gm</th><th>PIM/gm</th></tr></thead><tbody>
<tr><td>South, Furman</td><td>13</td><td>37</td><td>6.9</td><td>5.6</td><td>5.6</td><td>6.5</td><td>14.7</td></tr>
<tr><td>Blandina, Brandon</td><td>39</td><td>37</td><td>6.6</td><td>6.4</td><td>7.2</td><td>8.8</td><td>24.2</td></tr>
<tr><td>Hiff, Stephen</td><td>33</td><td>36</td><td>7.2</td><td>5.8</td><td>6.1</td><td>6.8</td><td>15.4</td></tr>
<tr><td>Luxmore, T.J.</td><td>21</td><td>37</td><td>6.5</td><td>6.1</td><td>6.6</td><td>8.0</td><td>21.7</td></tr>
<tr><td>Betker, Ben *</td><td>42</td><td>17</td><td>6.4</td><td>6.6</td><td>7.9</td><td>8.8</td><td>19.9</td></tr>
<tr><td>NHL Average</td><td></td><td></td><td>6.4</td><td>5.9</td><td>6.5</td><td>7.6</td><td>18.7</td></tr></tbody></table>"""

DEN = """<h1><strong>Florida Panthers at Nashville Predators<br>
2:00 PM ET</strong></h1><table><tr><td><h3>REFEREES</h3></td></tr>
<tr><td><strong>Furman South #13</strong></td><td><strong>Brandon Blandina #39</strong></td></tr>
<tr><td>Career Games (RS/PO)</td><td>523 / 7</td></tr></table>
<table><tr><td>LINESPERSONS</td></tr><tr><td><strong>Kiel Murchison #79</strong></td></tr></table>
<h1><strong>Boston Bruins at Chicago Blackhawks<br>3:00 PM ET</strong></h1><table><tr><td>REFEREES</td></tr>
<tr><td><strong>Stephen Hiff #33</strong></td><td><strong>T.J. Luxmore #21</strong></td></tr></table>"""

DOMU = '<a href="https://scoutingtherefs.com/2027/01/56953/todays-nhl-referees-and-linespersons-1-1-27/">Today</a>'


def _stahovac(url, timeout=0):
    return TAB if url == r.URL_TABULKA else DOMU if url == r.URL_DOMU else DEN


def test_tabulka_a_liga():
    t = r.parsuj_tabulku(TAB)
    assert t["liga"]["minory"] == 6.5 and t["rozhodci"][13]["minory"] == 5.6 and t["rozhodci"][42]["jmeno"] == "Betker, Ben"
    assert r.parsuj_tabulku("<html>nic</html>") is None


def test_denni_prispevek_dva_zapasy():
    hry = r.parsuj_denni(DEN)
    assert len(hry) == 2
    assert hry[0]["hoste"] == "Florida Panthers" and hry[0]["domaci"] == "Nashville Predators"
    assert [c for _, c in hry[0]["rozhodci"]] == [13, 39]      # linesmani se do rozhodčích nepočítají
    assert [c for _, c in hry[1]["rozhodci"]] == [33, 21]


def test_najdi_zapas_nezavisle_na_poradi_a_diakritice():
    hry = r.parsuj_denni(DEN)
    assert r.najdi_zapas("Nashville - Florida", hry)["domaci"] == "Nashville Predators"
    assert r.najdi_zapas("Chicago Blackhawks – Boston", hry)["hoste"] == "Boston Bruins"
    assert r.najdi_zapas("Kometa - Pardubice", hry) is None


def test_ocekavani_a_pravdepodobnost_sedi_s_rucnim_vypoctem():
    t = r.parsuj_tabulku(TAB)
    mu, casti = r.ocekavani([("South", 13), ("Blandina", 39)], t)
    assert 5.9 < mu < 6.6 and len(casti) == 2
    assert r.p_aspon(6, 5.6) == pytest.approx(0.475, abs=0.01)     # stejné jako moje ruční NB s rozptylem 1,3
    assert r.p_aspon(6, 6.5) > r.p_aspon(6, 5.6) > r.p_aspon(7, 5.6)


def test_cely_tok_a_selhani_je_tiche():
    v = r.rozhodci_pro_zapas("Nashville - Florida", datum=__import__("datetime").datetime(2027, 1, 1), stahovac=_stahovac)
    assert v and v["domaci"] == "Nashville Predators" and v["p5_5"] < v["p_liga5_5"]
    assert r.rozhodci_pro_zapas("Nashville - Florida", datum=__import__("datetime").datetime(2027, 1, 2), stahovac=_stahovac) is None

    def spatny(url, timeout=0):
        raise OSError("blokováno")
    assert r.rozhodci_pro_zapas("A - B", stahovac=spatny) is None


def test_linie_trestu_a_zprava(monkeypatch):
    assert o.linie_trestu("BetBuilder: >5.5 dvouminutových trestů + >3.5 gólů") == 5.5
    assert o.linie_trestu("Trestů přes 6,5") == 6.5
    assert o.linie_trestu("Bengals vyhrají") is None
    nohy = o.parsuj("Nashville - Florida|BetBuilder >5.5 dvouminutových trestů + >3.5 gólů|1.62|hokej")
    monkeypatch.setattr(r, "rozhodci_pro_zapas", lambda z, datum=None, stahovac=r.stahni:
                        {"rozhodci": [{"jmeno": "South, Furman", "gms": 37, "minory": 5.6, "zuzeno": 5.9}], "mu": 6.2, "liga": 6.5,
                         "p5_5": 0.56, "p6_5": 0.4, "p7_5": 0.2, "p_liga5_5": 0.63, "hoste": "F", "domaci": "N"})
    o.doplni_rozhodci(nohy)
    assert "5.5" in nohy[0]["rozhodci"] and "6.2" in nohy[0]["rozhodci"]
    vysl = {"n1": {"verdikt": "OK", "sedi_kurz": "ANO", "duvod": "x", "kontext": ""}}
    assert "Rozhodčí" in o.zprava(nohy, o.cisla(nohy), vysl, "")
