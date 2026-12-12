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
