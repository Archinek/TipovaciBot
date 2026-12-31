import pytest

from bot import overit_tiket as o


def test_parsuj_a_cisla_odpovidaji_ruznym_zapisum():
    nohy = o.parsuj("Detroit - Carolina|Neprohra Carolina|1,20|hokej; Ottawa - Pittsburgh|Neprohra Ottawa|1.30\nCleveland - Clippers|Cleveland -3.5|1.28|basketbal|2026-12-31T20:00Z")
    assert [n["kurz"] for n in nohy] == [1.20, 1.30, 1.28]
    assert nohy[1]["sport"] == "?" and nohy[2]["start"].startswith("2026")
    c = o.cisla(nohy, vklad=214.19, cashout=197.05)
    assert c["kurz"] == pytest.approx(1.20 * 1.30 * 1.28)
    assert c["p"] == pytest.approx((1 / 1.2 / 1.045) * (1 / 1.3 / 1.045) * (1 / 1.28 / 1.045))
    assert c["ev"] == pytest.approx((1 / 1.045) ** 3 - 1)          # p*kurz = (1/1.045)^n, takže EV závisí jen na marži a počtu noh
    assert c["mozna_vyhra"] == pytest.approx(214.19 * 1.9968)
    assert c["p_z_cashoutu"] == pytest.approx(197.05 / (214.19 * 1.9968), rel=1e-3)
    assert c["ev_rozpeti"][0] > c["ev"] > c["ev_rozpeti"][1]


@pytest.mark.parametrize("text", ["", "jen zapas|sazka", "A - B|x|abc", "A - B|x|1.0"])
def test_parsuj_odmitne_spatny_vstup(text):
    with pytest.raises(ValueError):
        o.parsuj(text)


def test_bez_klice_gemini_je_neovereno(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    nohy = o.parsuj("A - B|A vyhraje|1.50|fotbal")
    vysl, celkem = o.over_gemini(nohy)
    assert vysl["n1"]["verdikt"] == "NEOVERENO" and celkem == ""
    t = o.zprava(nohy, o.cisla(nohy), vysl, celkem)
    assert "NEOVERENO" in t and "Očekávaná návratnost" in t
