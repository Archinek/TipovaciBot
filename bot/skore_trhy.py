"""Vyhodnocení fotbalových trhů z konečného skóre, když je Fortuna ve výsledcích neuvádí (kombinované trhy, přesný výsledek, multiskóre…).

Jen to, co jde spolehlivě spočítat ze skóre celého zápasu. Poločasové trhy sem nepatří (potřebují skóre poločasů).
rozhodni(trh, vyber, zapas, h, a) -> "1" | "0" | "V" (vrácená sázka) | None (neumíme)."""
import re
import unicodedata


def _b(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def _strany(zapas):
    d, h = (zapas.split(" - ", 1) + [""])[:2]
    return _b(d), _b(h)


def _tym(txt, dom, hos):
    """'1' domácí, '2' hosté, 'x' remíza, None nepoznáno."""
    t = _b(txt)
    if t in ("1", "domaci"):
        return "1"
    if t in ("2", "hoste"):
        return "2"
    if t in ("x", "remiza", "stejne"):
        return "x"
    sd, sh = t == dom or (len(t) > 3 and (t in dom or dom in t)), t == hos or (len(t) > 3 and (t in hos or hos in t))
    if sd and not sh:
        return "1"
    if sh and not sd:
        return "2"
    return None


def _vitez(h, a):
    return "1" if h > a else "2" if a > h else "x"


def _linie_smer(txt):
    m = re.search(r"([+-])\s*(\d+(?:[.,]\d+)?)", txt or "")
    if not m:
        return None
    return m.group(1), float(m.group(2).replace(",", "."))


def _bool(h, a):
    return h > 0 and a > 0


def _ano_ne(txt):
    t = _b(txt)
    return True if t == "ano" else False if t == "ne" else None


def _ou(smer, line, celkem):
    """Over/under; celé číslo = při shodě sázka vrácena."""
    if line == int(line) and celkem == int(line):
        return "V"
    return "1" if (celkem > line) == (smer == "+") else "0"


def rozhodni(trh, vyber, zapas, h, a):
    if h is None or a is None:
        return None
    t = _b(trh)
    v = vyber or ""
    dom, hos = _strany(zapas)
    cel = h + a
    if "polocas" in t or "tretina" in t or "minut" in t or "prvni gol" in t or "1. gol" in t:
        return None
    # Výsledek zápasu/počet gólů v zápasu L   (vyber "Tým|Remíza/+ 2.5")
    if t.startswith("vysledek zapasu/pocet golu v zapasu"):
        casti = v.rsplit("/", 1)
        if len(casti) != 2:
            return None
        k, ls = _tym(casti[0], dom, hos), _linie_smer(casti[1])
        if not k or not ls:
            return None
        if k != _vitez(h, a):
            return "0"
        smer, line = ls
        if line != int(line):
            return "1" if (cel > line) == (smer == "+") else "0"
        return None
    # Výsledek zápasu/každý z týmů dá gól   (vyber "Tým/Ano")
    if t.startswith("vysledek zapasu/kazdy z tymu da gol"):
        casti = v.rsplit("/", 1)
        k, an = (_tym(casti[0], dom, hos), _ano_ne(casti[1])) if len(casti) == 2 else (None, None)
        if not k or an is None:
            return None
        return "1" if (k == _vitez(h, a) and _bool(h, a) == an) else "0"
    # Každý z týmů dá gól/počet gólů v zápasu L   (vyber "Ano/+ 2.5")
    if t.startswith("kazdy z tymu da gol/pocet golu v zapase") or t.startswith("kazdy z tymu da gol/pocet golu v zapasu"):
        casti = v.rsplit("/", 1)
        an, ls = (_ano_ne(casti[0]), _linie_smer(casti[1])) if len(casti) == 2 else (None, None)
        if an is None or not ls or ls[1] == int(ls[1]):
            return None
        return "1" if (_bool(h, a) == an and (cel > ls[1]) == (ls[0] == "+")) else "0"
    if t in ("kazdy z tymu da gol v zapase", "kazdy z tymu da gol v zapasu", "kazdy z tymu da gol"):
        an = _ano_ne(v)
        return None if an is None else ("1" if _bool(h, a) == an else "0")
    # Přesný výsledek (jen konkrétní skóre; "OV" = ostatní výsledky neumíme bez seznamu)
    if t == "presny vysledek":
        m = re.fullmatch(r"\s*(\d+)\s*:\s*(\d+)\s*", v)
        return ("1" if (int(m.group(1)), int(m.group(2))) == (h, a) else "0") if m else None
    # Multiskóre ("2:1 3:1 4:1", "Remíza")
    if t == "multiskore":
        if _b(v) == "remiza":
            return "1" if h == a else "0"
        sk = re.findall(r"(\d+)\s*:\s*(\d+)", v)
        return ("1" if (str(h), str(a)) in sk else "0") if sk else None
    # Vítězný rozdíl ("Tým o 2", "Tým o 3+", "Remíza")
    if t == "vitezny rozdil":
        if _b(v) == "remiza":
            return "1" if h == a else "0"
        m = re.fullmatch(r"(.+?)\s+o\s+(\d+)(\+?)\s*", v.strip())
        if not m:
            return None
        k = _tym(m.group(1), dom, hos)
        if k not in ("1", "2"):
            return None
        rozd = (h - a) if k == "1" else (a - h)
        n = int(m.group(2))
        return "1" if (rozd >= n if m.group(3) else rozd == n) else "0"
    # Výsledek zápasu bez remízy (remíza = vrácená sázka)
    if t == "vysledek zapasu bez remizy":
        k = _tym(v, dom, hos)
        if k not in ("1", "2"):
            return None
        return "V" if h == a else "1" if k == _vitez(h, a) else "0"
    # Počet gólů v zápasu N (celé číslo): shoda = vrácená sázka
    m = re.fullmatch(r"pocet golu v zapase?u? (\d+)", t)
    if m:
        n = int(m.group(1))
        vb = _b(v)
        if vb.startswith("vice"):
            return _ou("+", n, cel)
        if vb.startswith("mene"):
            return _ou("-", n, cel)
    return None
