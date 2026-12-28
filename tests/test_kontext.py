from bot import kontext


def test_kontext_zapis_a_doplneni(tmp_path, monkeypatch):
    monkeypatch.setattr(kontext, "CESTA", tmp_path / "k.csv")
    n = {"sport": "fotbal", "analyza": {"verdikt": "OK", "duvera_gemini": 7, "kontext": {"zraneni_vyber": "nikdo", "motivace_vyber": "vysoka"}}}
    kontext.zapis("2026-12-22", [("a", n)])
    kontext.zapis("2026-12-22", [("a", {"sport": "fotbal", "analyza": {"verdikt": "OK", "kontext": {"zmena_na_lavicce": "ne"}}})])
    r = kontext.nacti()["a"]
    assert r["zraneni_vyber"] == "nikdo" and r["zmena_na_lavicce"] == "ne" and r["verdikt"] == "OK"


def test_absence_snizuji_duveru():
    from bot import analyza
    a = analyza.uprav_podle_absenci({"verdikt": "OK", "duvera_gemini": 8, "kontext": {"zraneni_soupere": "klicovy_chybi"}})
    assert a["duvera_gemini"] == 6 and a["verdikt"] == "OK"
    b = analyza.uprav_podle_absenci({"verdikt": "OK", "duvera_gemini": 9, "kontext": {"zraneni_vyber": "vice_klicovych"}})
    assert b["duvera_gemini"] == 5 and b["verdikt"] == "NEJISTE"
    c = analyza.uprav_podle_absenci({"verdikt": "OK", "duvera_gemini": 8, "kontext": {"zraneni_vyber": "neznamo"}})
    assert c["duvera_gemini"] == 8
