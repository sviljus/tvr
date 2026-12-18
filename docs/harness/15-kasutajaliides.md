# 15 Kasutajaliides ja TEDI

Kasutajaliides ehitatakse **TEDI disainisüsteemi** peale (`@tedi-design-system/react` ja `@tedi-design-system/core`).
Eesmärk on ilus ja kaasaegne liides, kus **oma CSS-i on nii vähe kui päriselt hädavajalik**. Ilu tuleb TEDI uuest
versioonist, tokenitest, komponentide õigest valikust ja kompositsioonist, mitte käsitsi kirjutatud stiilidest.

Allikas: `ljvis-2` `origin/dev` (2026-10-23): TEDI 19.1.1 (core 6.12.0), uus Table-komponent, olekusildi juhis,
41 oma CSS-faili ja 54 `!important`, mida see peatükk aitab vältida.

## 1. Põhireegel: valikuredel UI jaoks

Vali **esimene** samm, mis ülesande lahendab. Järgmisele liigu alles siis, kui eelmine on tõendatult võimatu.

1. **TEDI komponent ja selle propsid** (`size`, `color`, `variant`, `layout`). Otsi komponent TEDI Storybookist
   enne, kui kirjutad oma.
2. **TEDI utiliitklass** (core dokumentatsioon `css-utilities`) vahede, joonduse ja nähtavuse jaoks.
3. **Tokeni ülekirjutus ühes failis** (`theme.css`): `--color-*` ja komponenditaseme muutujad (`--button-main-*`,
   `--card-*`, `--form-*`, `--status-badge-*`, `--navigation-*`). Ainus koht, kus välimust muudetakse.
4. **Oma CSS moodulis** (`*.module.css`), ainult kui 1-3 ei lahenda. Kommentaar faili alguses: **miks TEDI ei sobi**.

Kui TEDI-l komponenti pole, **küsi kasutajalt enne oma komponendi loomist** ja kirjuta põhjendus ADR-i
([14 §4](14-dokumentatsioon.md)).

## 2. Mida oma CSS-is ei tehta

- **Ei `!important`-it.** Kui vajad seda, siis valid vale taseme (tokeni ülekirjutus) või vale komponendi.
- **Ei sihi TEDI sisemisi klasse ega struktuuri** (`.tedi-*`, `nav[aria-label=...]`, `main[id=...]`). Need muutuvad
  versiooniga ja rikuvad uuenduse.
- **Ei dubleeri utiliite** (`.mb-1`, `.mt-05`, `.margin-05`), kui TEDI utiliit on olemas.
- **Ei määra fonti, värve ega raadiusi käsitsi**; kasuta tokeneid. Ei kõvakodeeritud värvikoode (`#005AA3`).
- **Ei globaalseid stiile** (`body`, `h1`, `*`) komponendi CSS-is; moodulid on lokaalsed.

## 3. Mida TEDI annab "sexy" liidese jaoks

| Vahend | Kasuta |
|---|---|
| **Tokenid kahel tasemel** (üldised `--color-*`, komponenditaseme `--button-*` jt) | Brändi tunne ühe muutusega kogu rakendusele (`theme.css`) |
| **Tume teema** (`.tedi-theme--dark`) | Valikuline teema teemavahetajaga; ei oma värve |
| **Table** (uus komponent) | Sorteeritavad päised, lehitsemine, "Kuva korraga", tihedus (`small`), veergude kohandamine ja järjekord |
| **StatusBadge / StatusIndicator** | Olekud värviga **ja** tekstiga, olekusildi juhise järgi (§4) |
| **Card, Heading, Text, Row** | Visuaalne hierarhia: kokkuvõtte kaardid, pealkirjatasemed, rühmitus |
| **Tabs, Alert, Tooltip, Modal, Dropdown** | Struktuur, märguanne, selgitus, tegevus |
| **Icon** | Ühtne ikoonikeel; ikoon abistab teksti, ei asenda seda |
| **Layout, Header, SideNav, Breadcrumbs** | Rakenduse raam |

Mustrid, mis annavad kvaliteedi ilma CSS-ita:
- **Töölaud:** kokkuvõtte kaardid (arvud, tähtajad, ootel tegevused) enne tabelit; filtrid ja mõistlikud vaikeväärtused.
- **Tühjad ja vigaseisundid:** selge tekst ja järgmine samm (`Alert`, tühja oleku tekst); laadimisseisund nähtav.
- **Tihedus:** tabelites `small` kui andmeid on palju; vormides ühtne vahe TEDI utiliitidega.
- **Selged peaaktsioonid:** üks esmane `Button` vaate kohta, ülejäänud teisesed.
- **Järjepidevus:** sama tegevus näeb igal lehel välja ja asub samas kohas.

## 4. Olekud ja värvid

Kasuta TEDI olekusildi juhist. Näide `ljvis-2` ERRU staatustest:

| Värv | Tähendus |
|---|---|
| hall | neutraalne, salvestatud, tulemuseta |
| sinine | informatiivne, tegevust ei oota (saatmisel, saadetud) |
| oranž | ootab tähelepanu (saabunud) |
| kollane | mustand, ebaselge |
| roheline | õnnestus (vastus saadud, leid) |
| punane | viga |

Reeglid: iga staatus on **värv + tekst** (mitte ainult värv); sama staatus on igas moodulis sama värv; kaardistus
elab ühes kohas (`StatusBadgeColor` kaart), mitte lehtede kaupa.

## 5. Versioon ja uuendamine

- TEDI versioon on **kinnitatud** `package.json`-is ja lockfile'is. Uuenda **teadlikult**, mitte juhuslikult.
- TEDI uuendus on oma PR. See tõstab **rakenduse versiooni** ([11 §3](11-versioonimine.md)) ja läheb muudatuste
  logisse, kui kasutajale nähtav ilme muutub (`ljvis-2`: "TEDI disainisüsteemi uuendus ja ühtne tabeli ilme").
- Uuema TEDI-ga **kustuta oma CSS, mida see enam ei vaja** (uus Table asendab käsitsi tabelistiile).
- Kasuta `/tedi` sisendpunkti. `/community` ainult seal, kus `/tedi`-s vastet pole (praegu Layout, Header, Footer,
  Breadcrumbs, Anchor); uus kood ei lisa `/community` importe ilma põhjenduseta.
- README, Node ja npm nõuded vastavad paketi `engines`-ile; versioon README-s ei tohi triivida
  ([14](14-dokumentatsioon.md): README on osa muudatusest). `ljvis-2` README on praegu aegunud.

## 6. CSS-eelarve ja kontroll

Oma CSS-i hulk on **mõõdetav ja ei tohi kasvada**.

- Fail `frontend/css-budget.json` hoiab baasjoone: `files`, `lines`, `important`.
- `scripts/check-css-budget.py` loendab `frontend/src/**/*.css` ja **ebaõnnestub, kui mõni number on baasjoonest suurem**.
  Väiksem number on hea: uuenda baasjoon allapoole samas PR-is (`--update`).
- **`!important` baasjoon on 0 uues koodis**; olemasolev jääb baasjoonesse, kuni see kustutatakse.
- **Faili puutudes vähenda:** kui muudad olemasolevat CSS-faili, kustuta samas PR-is rida või `!important`, mille TEDI
  token või komponent asendab.
- Baasjoone **suurendamine** nõuab PR-i kirjelduses põhjendust ja kasutaja kinnitust.
- Skript käib `make test-fast` osana (jääb vahele, kui `frontend/src` puudub).

## 7. Ligipääsetavus, keel, teema

- **WCAG 2.1 AA:** kontrast (TEDI tokenid hoiavad), klaviatuuriga kasutatavus, fookuse nähtavus, `label` igal väljal,
  olek ei sõltu ainult värvist.
- **i18n:** kõik tekstid `et` ja `en` (projektis vajadusel `ru`) failides; TEDI sildid `LabelProvider`-iga
  ([08](08-koodistandardid.md)).
- **Tume teema:** valik teemavahetajaga, vaikimisi heleda teema; ei ole oma värve.
- **Mobiil ja tihedus:** kontrolli kitsal ekraanil; ära peida olulist toimingut.

## 8. Testimine

- **Kõik põhivood** Playwrightiga: happy path, corner case'id ja jama sisend, voo-katvus 100 % ([10 §4](10-testide-kirjutamine.md)); kontrolli rolli ja sildi järgi, mitte CSS-klassi.
- **Visuaalne kontroll nähtavalt:** `make pw-watch` ([09 §3.3a](09-testimine.md)); UI muutuse PR-is on ekraanipilt.
- TEDI uuenduse PR jookseb kõik e2e testid ja vaatab üle olulisemad vaated käsitsi.

## 9. Kontrollnimekiri (UI muudatuse PR)

- [ ] Kasutasin TEDI komponenti ja propse; ei loonud oma komponenti ilma kasutaja kinnituseta
- [ ] Ei ole uut `!important`-it, ei sihi TEDI sisemisi klasse, ei kõvakodeeritud värve
- [ ] Välimuse muudatus on tokeni ülekirjutus `theme.css`-is, mitte lehe CSS-is
- [ ] `make test-fast` (CSS-eelarve) roheline; olemasoleva CSS-i puutudes vähendasin seda
- [ ] Olekud: värv + tekst, ühtne kaardistus
- [ ] et/en tekstid, ligipääsetavus, kitsas ekraan
- [ ] Ekraanipilt PR-is; Playwright voog kontrollitud nähtavalt
- [ ] TEDI uuenduse korral: rakenduse versioon tõstetud, muudatuste logi, ebavajalik oma CSS kustutatud

## 10. Kujundaja Kati

**Otsus (kasutaja, 2026-12-18):** projekti kujundaja on **Kati** (agent `kati`, skill `kati-kujundaja`).
Kõik kujundust puudutavad otsused käivad tema kaudu.

- Töö, mis muudab paigutust, komponentide valikut, värve, olekuid, UI tekste või ligipääsetavust, tehakse Kati
  agendiga või tema heakskiidul.
- UI muudatuse PR vajab Kati kujunduse heakskiitu (`DESIGN APPROVED`) enne `gh pr ready`. See täiendab review-agendi
  heakskiitu ([06](06-review-ja-valmis.md)).
- Kati järgib selle peatüki reegleid. Üldine `frontend-design` skill on mõtteviis, mitte erand: TEDI ja minimaalne
  oma CSS on ülimuslikud.

