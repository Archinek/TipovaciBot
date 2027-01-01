# Fronta změn k nasazení (průběžně doplňovat, nasazovat až po odsouhlasení)

Stav k 5. 12. 2026. [x] = nasazeno, [ ] = domluveno, čeká, [?] = čeká na rozhodnutí uživatele.

## Sběr dat
- [x] (5. 12.) Záloha `data/ucici` do GitHub Release `data-latest` po každém běhu (morning, closing; `continue-on-error`). Čeká na ověření prvním během; z relace Release vytvořit nelze, vytvoří ho workflow.
- [ ] Po ověření zálohy: `data/ucici` z gitu (do `.gitignore`), na začátku běhu stáhnout z Release; teprve potom zrušit stropy.
- [x] Strop na sport místo celodenního limitu 20 000 řádků; trhy se 4–40 možnostmi, kombinace a přesné výsledky ve skupině `ucici_x` (5. 12.).
- [ ] Zrušit všechny stropy a sbírat celou nabídku všech sportů (uživatel potvrdil, že strop nemá být).
- [x] Úložiště mimo git (rozhodnuto 12. 12., uživatel nechal na nás a povolil OneDrive): hlavní kopie = GitHub Release `data-latest` (záloha už běží v morning.yml, automaticky); týdenní kopie na OneDrive stáhne druhý notebook naplánovanou úlohou z Release. Zbývá: úloha na druhém PC a odebrat `data/ucici` z gitu (po ověření zálohy).
- [x] ZRUŠENO 12. 12. (uživatel): sběr jen jednou ráno. Pořadí v ranním běhu: nejdřív vyhodnotit včerejšek (výsledky), hned potom stáhnout dnešní nabídku. Uzavírací kurzy (closing.yml) zůstávají kvůli CLV.
- [ ] Vyhodnocení den poté pro všechny trhy (hotovo pro dvou/třícestné, ověřit pro `ucici_x`).

## Report
- [x] Řazení tabulek šipkami v hlavičce (čas, tip, kurz, pravděpodobnost, důvěra…), rozbor zápasu zůstává u svého řádku (12. 12.).
- [x] Přehled prediktorů a vzorek podle ligy na stránce Učení bota (12. 12.). Zjištění: žádná liga nemá ani 600 zápasů (max. 506), 2 000 zápasů na ligu potrvá měsíce až rok; liga proto sdílí kalibraci sportu, dokud nebude dost dat. 2 000 stačí jen na odchylku 3 b., na 2 b. je potřeba ~4 000 a na 1 b. ~16 000 zápasů.
- [x] (5. 12.) Odstraněna dolní sekce „📝 Analýzy zápasů“ pro zápasy, jejichž analýza už je pod rozkliknutím („Faktory, pro a proti“) v tabulkách nahoře. Před odstraněním ověřit, že každý zápas z dolní sekce má rozbalení nahoře.
- [x] (5. 12.) Sekce „Učení po sportech“ s budíky (vzorek, skutečná vs čekaná úspěšnost, ROI, stav segmentů, kalibrace p) v reportu v části Učení.
- [ ] Rozšířit sekci po sportech o vlastní stránku sportu (`reports/sporty/<sport>.html`) a o samostatné ladění prahů a modelu po sportu (YAML sportu).

## Vyhodnocení a Pyramida
- [x] (5. 12.) Hlavička reportu rozpadá zapsané sázky na vyhodnocené / čeká na zápas / zrušeno / nevyhodnoceno (5. 12.: 467 560 + 150 509 + 15 966 + 14 130 = 648 165).
- [x] (5. 12.) Tipy modelu se směrem jen v názvu trhu se vyhodnotí; trhy bez výsledku ve Fortuně se rozhodnou z konečného skóre Fortuny (kromě hokeje bez prodloužení). Pyramida stála od 21. 11. na noze Alavés – A Coruña.
- [ ] Zbývá 14 130 nevyhodnocených (hlavně tenis: vítěz zápasu/setu, gamy, handicapy setů; zápas nenalezen). Prověřit po dalším běhu.
- [ ] Pojistka: noha tiketu bez výsledku déle než N dní nesmí navždy blokovat Pyramidu.

## Učení od analytiků Tipsportu
- [ ] Dnes jsou tipsteři jen jednorázový profil z 6. 11. (váhy rodin odhadnuté, bot se neučí průběžně). Cíl: tipy TOP analytiků ukládat (tipster, ROI, sport, trh, kurz, výsledek) a po sportech a trzích měřit, čí rodiny sázek skutečně vyhrávají; váhy rodin pak z dat, ne z odhadu. Vstup: screenshoty od uživatele, které stejně posílá (bot z GitHub Actions Tipsport číst nemůže); Fortuna nabízí stejné trhy, takže se dá vyhodnotit i srovnat s kurzem.
- [ ] Fildovy tipy po dodání hintů.

## Model a sázení
- [ ] Žebříčky: TOP 10 napříč sporty (max 1 tip na zápas, max 3 na sport) a TOP 4–5 v každém sportu zvlášť (dnes `na_sport=2`). Každý tip uložit s pozicí (celková 1–10, ve sportu 1–5) a vyhodnotit úspěšnost po pozicích; do reportu přidat tabulku. Seznam zkrátit, pokud pozice nad 3 neprokáží výsledek.
- [ ] „Nejjistější dne“ (skupina `jistota`): odhad p je nadsazený (92,1 % skutečně vs 94,2 % odhad, n=139, ROI −3,3 %). Zkalibrovat p pro tuto skupinu.
- [ ] Basketbal a házená: model (zatím jen tržní p). Až po dokončení sběru celé nabídky.
- [ ] Fildovy tipy zapnout znovu. Čeká na hinty od uživatele.

## Provoz
- [ ] Cron-job.org: nový GitHub token do záhlaví Authorization (udělá uživatel).
- [ ] Obnovit kopii databáze na OneDrive (poslední snímek z 27. 11.).

## Tipsport (nový zdroj, 6. 12.)
- [x] Zjištěno: z Actions 403 (neobcházet); ve skutečném prohlížeči jde. Rozhraní: strom /rest/offer/v6/sports, soutěže /rest/offer/v3/competitions/<id>/matches, detail zápasu /rest/offer/v3/matches/<id> (všechny trhy a skupiny Vše/Hráči/Góly/Speciály...), výsledky /rest/offer/v3/matches/<id>?fromResults=true (u možností příznak winning), analýzy /rest/analyses/v1/matches/<id>, žebříček /rest/analyses/v1/authors/top?interval=YEAR, profil autora /rest/community/v3/recommended-clients/<id>/history. Tempo ~1 dotaz za 1,5 s (při 0,3 s přišlo 429).
- [x] tools/tipsport_sber.py (Playwright + Edge, bez dozoru): nabídka s analýzami + výsledky zápasů z posledních dní, nahrává do Release `tipsport-data`. NEOTESTOVÁNO na domácím PC (logika dotazů ověřena v prohlížeči).
- [x] bot/tipsport.py: stažení snímků z Release, vyhodnocení z výsledků Tipsportu, souhrn po sportech a rodinách trhů (data/tipsport/souhrn.json, jen malý soubor v gitu), sekce „Tipsport“ v reportu s budíky; morning.yml má krok před spuštěním bota.
- [x] Domácí PC (HP EliteBook, DESKTOP-ATK2E4V): Python 3.12 + playwright, Git, gh (přihlášeno jako Archinek) nainstalováno 6. 12. Test skriptu: **403 i z domácího PC** (headless Edge) → skript nahrazen sběrem v prohlížeči Claude, viz sekce „Tipsport – domácí PC“ níže. Zbývá: vypnout uspávání (powercfg + víko).
- [ ] Zvláštní model pro Tipsport a pro Fortunu (dva modely): až bude vzorek (min. 2 000 vyhodnocených na sport). Do té doby se jen měří. Report má sekci Tipsport zvlášť; přepínač kanceláří v hlavní části až bude Tipsport mít tipy.
- [ ] Analytici: souhrn je v reportu (ROI při kurzu zveřejnění vs. aktuální). Rozbor 6. 12. (TOP 30, 5 676 analýz, posledních ~190 u každého): trefa 53 %, ROI +8,1 % při kurzu zveřejnění, kurz se do uzavření zkrátil v průměru o 11,5 % (při aktuálním kurzu zhruba −4 %). Rodiny: fauly +20,5 %, karty +18 %, tenisová esa +13 %, hráč body/asistence +9,6 %, vítěz +7,9 %, střely −0,4 %, hráč gól −10,8 %, rohy −9,7 %. Část vzorku se překrývá s obdobím, podle kterého byli autoři vybráni. Další krok: sázet jen na rodiny, které vycházejí, a ověřit na vlastním kurzu.
- [ ] Doplnit: použít texty analýz (např. „rozhodčí nad hranicí v 7 z 11 zápasů“) k dohledání ukazatelů, které používají.
- [ ] Neověřeno: jestli zrušené/void možnosti u Tipsportu mají v results příznak (teď se bere winning=false jako prohra).
- [x] Přenos souborů z vestavěného prohlížeče Claude: druhé stažení se neuložilo (jen první) – bez dozoru nepoužitelné; proto samostatný skript.

## Modely po kancelářích (rozhodnuto 6. 12.)
- Jeden kód, oddělená data a měření: každá příležitost nese kancelář (Fortuna / Tipsport). Pravděpodobnostní model (síla týmů, forma…) je společný tam, kde jde o stejné zápasy; **kalibrace p, prahy, výběr trhů a Pyramida/tikety se počítají pro každou kancelář zvlášť** (jiné kurzy a trhy).
- Tipsport zatím jen měří (sekce v reportu, budíky po sportech, min. vzorek 2 000 na sport). Vlastní prahy a model až bude data; do té doby sázky na Tipsportu nenavrhujeme.
- Ruční sběr hlavních kurzů z druhého PC (data/tipsport_rucne/<datum>/nabidka.csv, zavody.csv) se zobrazuje v sekci Tipsport; úplné trhy a výsledky až se skriptem tools/tipsport_sber.py.

## Tipsport – domácí PC, sběr v prohlížeči Claude (relace 6. 12.)
Shrnutí celé relace na domácím PC (HP EliteBook 840 G5).

### Co platí
- Sběr Tipsportu běží jako **naplánované úlohy Claude** (aplikace Claude, záložka Code) ve vestavěném prohlížeči, „jako uživatel“: jen veřejné stránky, žádné volání `/rest` API, žádný Python/Playwright, nepřihlašovat se, nic nesázet. Při blokaci zapsat a skončit, nic neobcházet.
- Úlohy jsou uložené v `C:\Users\uživatel\.claude\scheduled-tasks\<id>\SKILL.md`.
- Úlohy běží jen když je **PC zapnuté, nespí a aplikace Claude je spuštěná**; zmeškaný běh se doběhne po probuzení. Spotřebovávají **limit použití Claude** – jeden plný ranní běh (nabídka + 30 detailů) dnes vyčerpal zbytek limitu.
- **Hlavní úložiště: OneDrive** `C:\Users\uživatel\OneDrive\eurotrip\TipovaciBot_Tipsport\<datum>\` (přístupné z druhého PC / druhého bota). Kopie v repozitáři `data/tipsport_rucne/<datum>/`. Úlohy na začátku ověří/spustí OneDrive a na konci čekají na synchronizaci (atribut ReparsePoint), případně OneDrive restartují; výsledek je řádek „OneDrive: synchronizováno / NESYNCHRONIZOVÁNO“ v souhrnu.
- Git na tomto PC funguje jen ve scratchpadu relace (jinde zákaz zápisu / příliš dlouhé cesty) – úlohy klonují do `<scratchpad>\tb`.

### Úloha `tipsport-nocni-vysledky` (denně 6:00)
- `/vysledky`, každý sport, jen zápasy „Včera“ → `vysledky.csv` (sport,soutez,zapas,cas,skore,skore_casti), závody → `vysledky_zavody.csv` (sport,soutez,udalost,cas,poradi,zavodnik).
- Párování s ranní `nabidka.csv` / `zavody.csv`, nespárované do `nesparovane.txt`, souhrn `souhrn_vysledky.txt`.

### Úloha `tipsport-ranni-nabidka` (denně 6:30)
1. Nabídka s filtrem **Dnes + Bez LIVE zápasů**, sporty z levého menu **odspodu** (volejbal, šipky, … fotbal poslední), URL `/kurzy/<sport>?timeFilter=form.period.today&limit=400` (limit 3000 stránku zamrazil) → `nabidka.csv` (sport,soutez,zapas,cas,k1,k10,k0,k02,k2,url,id).
2. Závody a dlouhodobé sázky jen z přehledu → `zavody.csv`.
3. **Analýzy** (před detaily): přehled `/analyzy` s filtrem Dnes + Předzápasové, náhradně `/analyzy?matchId=<id>` → `analyzy.csv` (id_zapasu,sport,soutez,zapas,cas,autor,odznak,autor_zisk,autor_roi,autor_top,stari,tip_trh,tip_moznost,kurz_zadani,kurz_aktualni,vsazeno_kc,duvera,inspirace,url_analyzy,text) a `pocty_analyz.csv` (počet analýz ke každému zápasu, 0 = bez analýzy).
4. **Úplné detaily** (všechny záložky trhů, „Zobrazit vše“) max. 30 zápasů: (1) všechna NFL, (2) hokej a fotbal nejvyšších soutěží **bez analýzy**, (3) hokej/fotbal s 1–2 analýzami, (4) doplňkové sporty → `detaily.csv` (id,sport,soutez,zapas,cas,skupina,trh,moznost,kurz), zapisuje se na OneDrive po každém zápasu. Kurzy se nikdy nedopočítávají.
5. **Texty analýz** (max. 1000 znaků, stránka `/analyzy/<slug>/<id>`): všechny analýzy NFL + první 3 u 5 zápasů s nejvíce analýzami.
6. Uložení na OneDrive (starší soubory přejmenovat s příponou _HHMM), kopie do GitHubu, `souhrn_nabidka.txt`, kontrola synchronizace.
7. **Doběh odspodu**: další zápasy bez detailu od spodu nabídky nahoru, dokud není hotovo vše nebo nedojde limit; po každém zápasu zápis na OneDrive a řádek „Doběh odspodu: hotovo N…“ v souhrnu.

### Výsledky 6. 12.
- Ruční snímek: `data/tipsport_rucne_2026-12-06.csv` (731 zápasů, commit 3e78e4d).
- Test ranní úlohy (12:05–12:25): 671 zápasů, 100 událostí závodů, bez blokace.
- Test s detaily (13:10–13:27): 614 zápasů, 110 řádků závodů, detaily 30 hokejových zápasů = 22 484 kurzů. Pak došel limit Claude → analýzy a GitHub nedoběhly (proto analýzy přesunuty před detaily a zápis průběžný). Odchylky toho běhu: četl jen záložku „Vše“ a u části zápasů dopočítal chybějící kurz 1/2 (nyní zakázáno).
- Struktura analýz ověřena na Tottenham – Arsenal (29 analýz, vše na jedné stránce `/analyzy?matchId=8285859`).

### Rozhodnutí a co nejde
- **API Tipsportu se neobchází**: 403 z Actions i z domácího PC (detekce automatizace, ne IP) → žádný VPN tunel, proxy, převzetí cookies ani skript v otevřené stránce. Hromadné stahování všech vedlejších trhů všech zápasů najednou se nedělá; rozsah je dán prioritami a limitem.
- **Placené zdroje (prověřeno 6. 12.)**:
  - Odds-API.io má Tipsport.cz (i iFortuna CZ, Chance.cz), od $65/měs. (2 kanceláře), ale u Tipsportu jen 8 sportů a 9 trhů (hokej 7, fotbal 4 – žádné fauly, střely, rohy, karty, žádné NFL a doplňkové sporty, žádné analýzy); není oficiální partner Tipsportu. Hodí se jen jako náhrada hlavních kurzů pro úsporu limitu.
  - The Odds API Tipsport ani Fortunu nemá.
  - Sportradar / Betgenius / TXODDS = B2B smlouvy pro provozovatele, pro projekt nevhodné.
  - Oficiální cesta: požádat Tipsport o datový přístup.
- Doporučení: nechat PC zapnuté (spánek ze sítě vypnout, víko „Nedělat nic“) a aplikaci Claude spuštěnou; při potřebě většího rozsahu navýšit plán Claude.

### Otevřené
- [ ] Vypnout uspávání notebooku nebo nastavit probuzení v 5:55.
- [ ] Ověřit první ostrý běh 7. 12. (analýzy, NFL, zápasy bez analýz, doběh odspodu).
- [ ] Napojit `analyzy.csv`, `detaily.csv` a `vysledky.csv` z OneDrive/`data/tipsport_rucne` do bot/tipsport.py (vyhodnocení analytiků a vedlejších trhů).
- [x] tools/tipsport_sber.py je **vyřazen z používání** (volá `/rest` API z automatizovaného prohlížeče = přesně to, co Tipsport blokuje a co se neobchází). Sběr zůstává v naplánovaných úlohách v prohlížeči Claude na domácím PC. Skript v repozitáři jen jako historie, nespouštět.
- [ ] Po prvním ostrém běhu 7. 12.: ověřit formát `vysledky.csv`, `vysledky_zavody.csv`, `analyzy.csv`, `detaily.csv` a napsat vyhodnocení 1X2 / analytiků v bot/tipsport.py přímo z těchto CSV (z `data/tipsport_rucne/<datum>/`), ne z Release snímků.

## Kombinátor (KOM), nasazeno 29. 12. 2026
- **Modul** `bot/kombinator.py`; konfigurace `kombinator:` v `sporty.yaml`; evidence `data/kombinator.csv`; testy `tests/test_kombinator.py`.
- **Vstup**: jen tipy s ověřením **OK** (Gemini) z hlavní nabídky (1.30/1.50/1.80) a z „nejjistější dne“, důvěra rozboru po úpravě podle absencí ≥ 7, jedna noha na zápas, bez handicapů a slabých sportů (šipky, dota2, bandy, bojové sporty, esporty).
- **Skupiny**: noha s odhadem Tipsport kurzu ≥ 1.25 je samostatná skupina, nižší se párují (AKO, musí vyjít obě), max. 2 nohy na sport. Hledá se nejlepší podmnožina 4–7 skupin a nejnižší počet skupin v kombinaci (kmin) s vkladem 1 jednotka na každou kombinaci.
- **Matematika** (ověřeno na tiketu Tipsportu): vklad 1 na všechny kombinace → výplata Π(1+kurz vyšlých skupin) − 1; při vkladu jen na kombinace po ≥ kmin skupinách Σ e_j. Rozpis chyb se počítá přesně ze všech 2^N výsledků. Maximální čistá výhra 10 mil. Kč (Herní plán § 8), skupin 2–15, příležitostí max. 60 (nápověda Tipsportu), vklad roste jako 2^N − 1 (15 skupin = 32 767 Kč při 1 Kč na kombinaci).
- **Vhodný den**: aspoň 8 tipů OK z různých zápasů (4 s p ≥ 60 %), a nejlepší návrh má návratnost ≥ −12 %, pravděpodobnost návratu vkladu ≥ 30 % a nulové výplaty ≤ 10 %. V takový den je pruh „DNES JE VHODNÝ DEN PRO KOMBINÁTOR“ na rozcestníku a stránce Tipsport, sekce Kombinátor (skupiny, vklady, rozpis chyb) a řádek ve WhatsApp. Jinak jen krátká poznámka v sekci proč ne.
- **Poctivé upozornění**: každá noha má záporný očekávaný výnos (marže), kombinátor jen mění rozložení rizika. Na datech z 26.–28. 12. vychází nejlepší návrh s návratností kolem −10 % a vrací vklad jen při bezchybném průchodu (~32 %). Evidence ukáže, jestli se skutečnost shoduje s očekáváním.
- **Vyhodnocení**: `kombinator.vyhodnot()` při ranním běhu doplní výsledek navržených tiketů z `data/nohy.csv` (počet chyb, výplata, návratnost). Sázku vkládá uživatel sám.
- [ ] Po ~30 vyhodnocených návrzích porovnat skutečnou návratnost s očekávanou a podle toho upravit prahy (`min_ev`, `min_p_navrat`) a odhad `tipsport_srazka`.
- [ ] Volitelně: konstanty (jistá noha opakovaná ve všech kombinacích), nelineární rozdělení vkladů mezi typy kombinací.

## Evidence pokusů (30. 12. 2026)
`data/pokusy_claude.csv` – ručně zapsané tikety, které uživatel vsadil podle návrhu Clauda (Tipsport nemá unikátní ID tiketu, identifikace podle zápasů a času). První záznam: 29. 12. 2026, KOM 4 skupiny, vklad 15 Kč, výhra 25,75 Kč (+10,75 Kč). Jeden výsledek nic nedokazuje (pst všech 4 tipů ≈ 32 %); vyhodnocovat až po ≥ 30 záznamech. Bot tento soubor zatím nečte.
- Dodatek: Southampton–West Ham (méně než 4 góly) uživatel nevsadil, protože zápas už byl live; tip by vyšel (0:3), tedy všech 5 navržených tipů vyšlo.

## Ověř tiket (31. 12. 2026)
Nasazeno: workflow `Ověř tiket` (.github/workflows/overit_tiket.yml) + bot/overit_tiket.py (commit 5cfb0a6). Vstup: nohy `zápas|sázka|kurz[|sport[|start]]` oddělené `;`, volitelně vklad a cashout. Čísla počítá kód z kurzů (marže 4,5 
## Rozhodčí NHL v „ověř tiket“ (1. 1. 2027)
- Nový modul `bot/rozhodci.py`: z veřejných stránek Scouting The Refs (tabulka statistik + denní příspěvek s obsazením) zjistí dvojici rozhodčích u zápasu, očekávané menší tresty (průměr dvojice stažený k ligovému průměru, ±rozptyl 1,3) a šanci na „víc než X.5“ trestů.
- Napojeno jen do `bot/overit_tiket.py` (sekce „Rozhodčí“ ve zprávě + pole pro Gemini). Hokejové nohy; při selhání stahování se nic nerozbije.
- NENÍ součástí tipovacího modelu: bot hokej netipuje přes tresty a chybí historie výsledků k ověření vlivu. Další krok až po sběru výsledků a trestů.
