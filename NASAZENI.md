# Fronta změn k nasazení (průběžně doplňovat, nasazovat až po odsouhlasení)

Stav k 5. 12. 2026. [x] = nasazeno, [ ] = domluveno, čeká, [?] = čeká na rozhodnutí uživatele.

## Sběr dat
- [x] (5. 12.) Záloha `data/ucici` do GitHub Release `data-latest` po každém běhu (morning, closing; `continue-on-error`). Čeká na ověření prvním během; z relace Release vytvořit nelze, vytvoří ho workflow.
- [ ] Po ověření zálohy: `data/ucici` z gitu (do `.gitignore`), na začátku běhu stáhnout z Release; teprve potom zrušit stropy.
- [x] Strop na sport místo celodenního limitu 20 000 řádků; trhy se 4–40 možnostmi, kombinace a přesné výsledky ve skupině `ucici_x` (5. 12.).
- [ ] Zrušit všechny stropy a sbírat celou nabídku všech sportů (uživatel potvrdil, že strop nemá být).
- [?] Úložiště mimo git: SQLite + GitHub Release `data-latest`, týdenní kopie na OneDrive. Čeká na potvrzení.
- [?] Sběr 2× denně (ráno a před zápasy) kvůli pohybu kurzů.
- [ ] Vyhodnocení den poté pro všechny trhy (hotovo pro dvou/třícestné, ověřit pro `ucici_x`).

## Report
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
- [ ] Domácí PC (HP EliteBook, DESKTOP-ATK2E4V): jednorázově Python + playwright + gh auth, vypnout uspávání (powercfg + víko), test `--max 20`, pak Plánovač úloh denně ~05:00 s `--nahrat`.
- [ ] Zvláštní model pro Tipsport a pro Fortunu (dva modely): až bude vzorek (min. 2 000 vyhodnocených na sport). Do té doby se jen měří. Report má sekci Tipsport zvlášť; přepínač kanceláří v hlavní části až bude Tipsport mít tipy.
- [ ] Analytici: souhrn je v reportu (ROI při kurzu zveřejnění vs. aktuální). Rozbor 6. 12. (TOP 30, 5 676 analýz, posledních ~190 u každého): trefa 53 %, ROI +8,1 % při kurzu zveřejnění, kurz se do uzavření zkrátil v průměru o 11,5 % (při aktuálním kurzu zhruba −4 %). Rodiny: fauly +20,5 %, karty +18 %, tenisová esa +13 %, hráč body/asistence +9,6 %, vítěz +7,9 %, střely −0,4 %, hráč gól −10,8 %, rohy −9,7 %. Část vzorku se překrývá s obdobím, podle kterého byli autoři vybráni. Další krok: sázet jen na rodiny, které vycházejí, a ověřit na vlastním kurzu.
- [ ] Doplnit: použít texty analýz (např. „rozhodčí nad hranicí v 7 z 11 zápasů“) k dohledání ukazatelů, které používají.
- [ ] Neověřeno: jestli zrušené/void možnosti u Tipsportu mají v results příznak (teď se bere winning=false jako prohra).
- [x] Přenos souborů z vestavěného prohlížeče Claude: druhé stažení se neuložilo (jen první) – bez dozoru nepoužitelné; proto samostatný skript.

## Modely po kancelářích (rozhodnuto 6. 12.)
- Jeden kód, oddělená data a měření: každá příležitost nese kancelář (Fortuna / Tipsport). Pravděpodobnostní model (síla týmů, forma…) je společný tam, kde jde o stejné zápasy; **kalibrace p, prahy, výběr trhů a Pyramida/tikety se počítají pro každou kancelář zvlášť** (jiné kurzy a trhy).
- Tipsport zatím jen měří (sekce v reportu, budíky po sportech, min. vzorek 2 000 na sport). Vlastní prahy a model až bude data; do té doby sázky na Tipsportu nenavrhujeme.
- Ruční sběr hlavních kurzů z druhého PC (data/tipsport_rucne/<datum>/nabidka.csv, zavody.csv) se zobrazuje v sekci Tipsport; úplné trhy a výsledky až se skriptem tools/tipsport_sber.py.
