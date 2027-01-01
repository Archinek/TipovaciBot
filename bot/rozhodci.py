"""NHL rozhodčí: kdo dnes píská a jak moc píská tresty (zdroj: Scouting The Refs, veřejné stránky bez přihlášení).

Co to dělá:
  - stáhne tabulku statistik rozhodčích pro aktuální sezónu (menší tresty na zápas, oba týmy dohromady),
  - stáhne denní příspěvek "Today's NHL Referees and Linespersons" a zjistí dvojici rozhodčích u zápasu,
  - spočítá očekávaný počet menších trestů a šanci na "víc než X.5" (záporná binomická rozdělení, shrinkage k ligovému průměru).

Je to KONTEXT pro ruční tikety a dotaz na trestné trhy, ne model pro tipy. Vliv rozhodčího je malý a vzorek 35-40 zápasů (chyba průměru ±0,5 trestu),
proto se průměr stahuje k ligovému průměru. Kdykoli se stránky nepodaří stáhnout nebo rozparsovat, funkce vrací None a nic se nerozbije.
"""
import math
import re
import unicodedata
import urllib.request
from datetime import datetime
from html.parser import HTMLParser

URL_TABULKA = "https://scoutingtherefs.com/nhl-referee-stats/"
URL_DOMU = "https://scoutingtherefs.com/"
UA = "Mozilla/5.0 (compatible; TipovaciBot/1.0; osobni analyza)"
SHRINKAGE = 40        # "virtuálních zápasů" ligového průměru přimíchaných k průměru rozhodčího
DISPERZE = 1.3        # rozptyl / průměr počtu trestů (víc než Poisson, pauza mezi přesilovkami není nezávislá)


def stahni(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


class _Radky(HTMLParser):
    """Vytáhne z HTML řádky tabulky jako seznam textů buněk (th i td)."""
    def __init__(self):
        super().__init__()
        self.radky, self._r, self._bunka, self._v_bunce = [], None, [], False

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._r = []
        elif tag in ("td", "th") and self._r is not None:
            self._bunka, self._v_bunce = [], True

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._r is not None and self._v_bunce:
            self._r.append(" ".join("".join(self._bunka).split()))
            self._v_bunce = False
        elif tag == "tr" and self._r is not None:
            if self._r:
                self.radky.append(self._r)
            self._r = None

    def handle_data(self, data):
        if self._v_bunce:
            self._bunka.append(data)


class _Radkove(HTMLParser):
    """HTML -> seznam neprázdných textových řádků (každý textový uzel = jeden řádek)."""
    def __init__(self):
        super().__init__()
        self.r = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            t = " ".join(data.replace("\xa0", " ").split())
            if t:
                self.r.append(t)


def _cislo(s):
    try:
        return float(str(s).replace(",", ".").replace("%", ""))
    except ValueError:
        return None


def parsuj_tabulku(html):
    """-> {'rozhodci': {cislo: {'jmeno','gms','goly','pp','minory','penl','pim'}}, 'liga': {...}} nebo None."""
    p = _Radky()
    p.feed(html)
    hlavicka = None
    for r in p.radky:
        nizsi = [c.lower() for c in r]
        if "name" in nizsi and "gms" in nizsi and "min/gm" in nizsi:
            hlavicka = nizsi
            break
    if not hlavicka:
        return None
    ix = {k: hlavicka.index(k) for k in ("name", "#", "gms", "g/gm", "pp opp/gm", "min/gm", "penl/gm", "pim/gm") if k in hlavicka}
    if not {"name", "gms", "min/gm"} <= set(ix):
        return None
    out, liga = {}, None
    for r in p.radky:
        if len(r) <= max(ix.values()):
            continue
        jm = r[ix["name"]]
        if jm.lower() == "name":
            continue
        d = {"jmeno": jm.replace("*", "").strip(), "gms": _cislo(r[ix["gms"]]), "goly": _cislo(r[ix["g/gm"]]) if "g/gm" in ix else None,
             "pp": _cislo(r[ix["pp opp/gm"]]) if "pp opp/gm" in ix else None, "minory": _cislo(r[ix["min/gm"]]),
             "penl": _cislo(r[ix["penl/gm"]]) if "penl/gm" in ix else None, "pim": _cislo(r[ix["pim/gm"]]) if "pim/gm" in ix else None}
        if jm.lower().startswith("nhl average"):
            liga = d
            continue
        num = _cislo(r[ix["#"]]) if "#" in ix else None
        if num is not None and d["minory"] is not None:
            out[int(num)] = d
    if not out or not liga or liga["minory"] is None:
        return None
    return {"rozhodci": out, "liga": liga}


def _norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def parsuj_denni(html):
    """Denní příspěvek -> [{'hoste','domaci','cas','rozhodci':[(jmeno, cislo), ...]}] ('Florida at Nashville' = hosté první)."""
    p = _Radkove()
    p.feed(html)
    r = p.r
    cas_re = re.compile(r"(\d{1,2}:\d{2} [AP]M ET)$")
    hlavicky = []
    for i, line in enumerate(r):
        m = re.match(r"^(.+?) at (.+?)(?: (\d{1,2}:\d{2} [AP]M ET))?$", line)
        if not m or len(line) > 90:
            continue
        cas = m.group(3) or (r[i + 1] if i + 1 < len(r) and cas_re.match(r[i + 1]) else None)
        if cas:
            hlavicky.append((i, m.group(1).strip(), m.group(2).strip(), cas))
    hry = []
    for n, (i, hoste, domaci, cas) in enumerate(hlavicky):
        konec = hlavicky[n + 1][0] if n + 1 < len(hlavicky) else len(r)
        rozh = []
        for line in r[i + 1:konec]:
            if re.match(r"^LINESPERSONS$", line, re.I):
                break
            for jm, cis in re.findall(r"([A-Z][\w'’.\-]*(?: [A-Z][\w'’.\-]*)*) #(\d+)", line):
                rozh.append((jm.strip(), int(cis)))
        hry.append({"hoste": hoste, "domaci": domaci, "cas": cas, "rozhodci": rozh[:2]})
    return hry


def najdi_zapas(text, hry):
    """Najde zápas podle názvu typu 'Nashville - Florida' (pořadí nevadí; stačí část názvu týmu)."""
    slova = [w for w in re.split(r"[^a-z]+", _norm(text)) if len(w) >= 4]
    nejlepsi = None
    for h in hry:
        t1, t2 = _norm(h["hoste"]), _norm(h["domaci"])
        a = sum(1 for w in slova if w in t1)
        b = sum(1 for w in slova if w in t2)
        if a and b and (nejlepsi is None or a + b > nejlepsi[0]):
            nejlepsi = (a + b, h)
    return nejlepsi[1] if nejlepsi else None


def _nb_pmf(k, mu):
    v = DISPERZE * mu
    p = mu / v
    r = mu * p / (1 - p)
    return math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)) * p ** r * (1 - p) ** k


def p_aspon(k, mu):
    """P(počet >= k) při očekávání mu (záporné binomické rozdělení)."""
    return 1 - sum(_nb_pmf(i, mu) for i in range(int(k)))


def ocekavani(rozhodci, tab):
    """Očekávané menší tresty na zápas = průměr dvojice, každý stažený k ligovému průměru. -> (mu, detaily) nebo None."""
    liga = tab["liga"]["minory"]
    casti = []
    for jm, cis in rozhodci:
        d = tab["rozhodci"].get(cis)
        if not d or d["minory"] is None:
            continue
        n = d["gms"] or 0
        casti.append({"jmeno": d["jmeno"], "gms": int(n), "minory": d["minory"], "zuzeno": (n * d["minory"] + SHRINKAGE * liga) / (n + SHRINKAGE)})
    if not casti:
        return None
    mu = sum(c["zuzeno"] for c in casti) / len(casti)
    return mu, casti


def rozhodci_pro_zapas(zapas, datum=None, stahovac=stahni):
    """Vrátí slovník s rozhodčími a očekávanými trestmi pro zápas, nebo None (nelze stáhnout / zápas nenalezen)."""
    try:
        tab = parsuj_tabulku(stahovac(URL_TABULKA))
        if not tab:
            return None
        d = datum or _dnes_et()
        m_d, d_d, y = d.month, d.day, d.year % 100
        domu = stahovac(URL_DOMU)
        odkazy = re.findall(r'href="(https://scoutingtherefs\.com/[^"]*todays-nhl-referees-and-linespersons-%d-%d-%d/?)"' % (m_d, d_d, y), domu)
        if not odkazy:
            return None
        hry = parsuj_denni(stahovac(odkazy[0]))
        h = najdi_zapas(zapas, hry)
        if not h or len(h["rozhodci"]) < 2:
            return None
        o = ocekavani(h["rozhodci"], tab)
        if not o:
            return None
        mu, casti = o
        return {"hoste": h["hoste"], "domaci": h["domaci"], "mu": mu, "liga": tab["liga"]["minory"], "rozhodci": casti,
                "p5_5": p_aspon(6, mu), "p6_5": p_aspon(7, mu), "p7_5": p_aspon(8, mu), "p_liga5_5": p_aspon(6, tab["liga"]["minory"])}
    except Exception as e:
        print(f"⚠️ Rozhodčí nelze zjistit: {type(e).__name__}: {str(e)[:120]}")
        return None


def _dnes_et():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/New_York"))
    except Exception:
        return datetime.utcnow()


def radek(r, linie=None):
    """Krátký text pro zprávu. linie = např. 5.5 -> přidá šanci na 'víc než 5.5 menších trestů'."""
    jm = ", ".join(f"{c['jmeno']} {c['minory']:.1f} ({c['gms']} z.)" for c in r["rozhodci"])
    t = (f"Rozhodčí: {jm}. Očekávané menší tresty ≈ {r['mu']:.1f} na zápas (liga {r['liga']:.1f}, průměr stažen k lize, oba týmy dohromady).")
    if linie:
        k = int(math.floor(linie)) + 1
        t += f" Šance na víc než {linie:g} menších trestů ≈ {p_aspon(k, r['mu']):.0%} (u ligového průměru {p_aspon(k, r['liga']):.0%})."
    return t
