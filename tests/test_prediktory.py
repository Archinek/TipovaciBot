from bot import prediktory


def test_seznam_a_html():
    u = {"segmenty": {("fotbal", "a", "b"): {"stav": "ověřeno"}, ("tenis", "a", "b"): {"stav": "kandidát"}, ("hokej", "a", "b"): {"stav": "sbírá se"}}}
    kal = {"tenis": {"pouzit": True}, "fotbal": {"pouzit": False}}
    s = prediktory.seznam(u, kal, {"vyhodnoceno": 0})
    assert [p["stav"] for p in s][:1] == ["v modelu"]
    assert any(p["nazev"] == "Zranění a sestavy" and p["stav"] == "chybí" for p in s)
    assert abs(s[0]["frac"] - 0.5) < 1e-9
    h = prediktory.html(u, kal, {"vyhodnoceno": 0})
    assert "Prediktory modelu" in h and "donut" in h


def test_prazdne_vstupy():
    assert "Prediktory modelu" in prediktory.html({}, {}, None)


def test_ligy_a_vzorek():
    rows = [{"sport": "fotbal", "liga": "A", "zapas": f"z{i}", "start": "2026-12-01", "datum": "2026-12-02", "vysledek": "1"} for i in range(5)]
    horni, celkem, splnilo = prediktory.ligy(rows, cil=3)
    assert celkem == 1 and splnilo == 1 and horni[0]["zapasu"] == 5
    assert "Vzorek podle ligy" in prediktory.ligy_html(rows)
    assert prediktory.potrebny_vzorek(3) == 2025 and prediktory.potrebny_vzorek(1) > prediktory.potrebny_vzorek(2)
