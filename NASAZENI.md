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
- [x] Zjištěno: z Actions 403 (neobcházet); v prohlížeči jde (strom /rest/offer/v6/sports, soutěže v3, detail zápasu v3/matches/<id> = všechny trhy a skupiny, analýzy /rest/analyses/v1/matches/<id>). Limit: ~1 dotaz za 1,5 s (při 0,3 s přišlo 429).
- [x] tools/tipsport_sber.py (Playwright + Edge, bez dozoru, Release `tipsport-data`) – NEOTESTOVÁNO na PC.
- [ ] Domácí PC: nainstalovat, ověřit jeden běh, naplánovat 2×/den (Plánovač úloh Windows).
- [ ] Bot: stáhnout snímek z Release, uložit s kancelar=tipsport, vyhodnocení z výsledků Tipsportu, zvláštní model a report, měření úspěšnosti autorů analýz (ROI, TOP, trh, sport).
- [ ] Přenos souborů z vestavěného prohlížeče Claude: druhé stažení se neuložilo (jen první) – bez dozoru nepoužitelné.
