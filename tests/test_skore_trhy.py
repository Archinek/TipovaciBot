from bot import skore_trhy as s

Z = "Leeds - Ipswich"


def test_kombinace_vysledek_a_goly():
    assert s.rozhodni("Výsledek zápasu/počet gólů v zápasu 2.5", "Leeds/+ 2.5", Z, 3, 1) == "1"
    assert s.rozhodni("Výsledek zápasu/počet gólů v zápasu 2.5", "Leeds/- 2.5", Z, 3, 1) == "0"
    assert s.rozhodni("Výsledek zápasu/počet gólů v zápasu 2.5", "Remíza/+ 2.5", Z, 2, 2) == "1"
    assert s.rozhodni("Výsledek zápasu/počet gólů v zápasu 1.5", "Ipswich/- 1.5", Z, 3, 1) == "0"


def test_oba_dali_gol():
    assert s.rozhodni("Každý z týmů dá gól v zápasu", "Ano", Z, 1, 1) == "1"
    assert s.rozhodni("Každý z týmů dá gól v zápasu", "Ano", Z, 2, 0) == "0"
    assert s.rozhodni("Výsledek zápasu/každý z týmů dá gól", "Leeds/Ano", Z, 2, 1) == "1"
    assert s.rozhodni("Každý z týmů dá gól/počet gólů v zápasu 2.5", "Ne/- 2.5", Z, 2, 0) == "1"


def test_presny_multi_rozdil_dnb_cele_cislo():
    assert s.rozhodni("Přesný výsledek", "2:1", Z, 2, 1) == "1"
    assert s.rozhodni("Přesný výsledek", "OV", Z, 2, 1) is None
    assert s.rozhodni("Multiskóre", "2:1 3:1 4:1", Z, 3, 1) == "1"
    assert s.rozhodni("Multiskóre", "Remíza", Z, 0, 0) == "1"
    assert s.rozhodni("Vítězný rozdíl", "Leeds o 2", Z, 3, 1) == "1"
    assert s.rozhodni("Vítězný rozdíl", "Leeds o 3+", Z, 3, 1) == "0"
    assert s.rozhodni("Výsledek zápasu bez remízy", "Leeds", Z, 1, 1) == "V"
    assert s.rozhodni("Počet gólů v zápasu 4", "Více než 4", Z, 3, 1) == "V"
    assert s.rozhodni("Počet gólů v zápasu 4", "Méně než 4", Z, 2, 1) == "1"


def test_polocasove_trhy_neumi():
    assert s.rozhodni("Přesný výsledek 1. poločasu", "1:0", Z, 2, 1) is None
    assert s.rozhodni("Výsledek 1.poločasu/výsledek zápasu", "Remíza/Leeds", Z, 2, 1) is None
