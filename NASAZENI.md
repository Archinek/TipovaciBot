# Fronta změn k nasazení (průběžně doplňovat, nasazovat až po odsouhlasení)

Stav k 5. 12. 2026. [x] = nasazeno, [ ] = domluveno, čeká, [?] = čeká na rozhodnutí uživatele.

## Sběr dat
- [x] Strop na sport místo celodenního limitu 20 000 řádků; trhy se 4–40 možnostmi, kombinace a přesné výsledky ve skupině `ucici_x` (5. 12.).
- [ ] Zrušit všechny stropy a sbírat celou nabídku všech sportů (uživatel potvrdil, že strop nemá být).
- [?] Úložiště mimo git: SQLite + GitHub Release `data-latest`, týdenní kopie na OneDrive. Čeká na potvrzení.
- [?] Sběr 2× denně (ráno a před zápasy) kvůli pohybu kurzů.
- [ ] Vyhodnocení den poté pro všechny trhy (hotovo pro dvou/třícestné, ověřit pro `ucici_x`).

## Report
- [ ] Odstranit dolní sekci „📝 Analýzy zápasů“ pro zápasy, jejichž analýza už je pod rozkliknutím („Faktory, pro a proti“) v tabulkách nahoře. Před odstraněním ověřit, že každý zápas z dolní sekce má rozbalení nahoře.
- [ ] Sekce po sportech: samostatné ladění prahů a modelů pro každý sport a jeho úspěšnost (n, úspěšnost, p odhad, ROI, stav segmentu).

## Model a sázení
- [ ] „Nejjistější dne“ (skupina `jistota`): odhad p je nadsazený (92,1 % skutečně vs 94,2 % odhad, n=139, ROI −3,3 %). Zkalibrovat p pro tuto skupinu.
- [ ] Basketbal a házená: model (zatím jen tržní p). Až po dokončení sběru celé nabídky.
- [ ] Fildovy tipy zapnout znovu. Čeká na hinty od uživatele.

## Provoz
- [ ] Cron-job.org: nový GitHub token do záhlaví Authorization (udělá uživatel).
- [ ] Obnovit kopii databáze na OneDrive (poslední snímek z 27. 11.).
