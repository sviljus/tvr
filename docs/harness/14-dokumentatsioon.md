# 14 Dokumentatsioon

Kuidas dokumente koostada ja hoida. Keele- ja kirjutusreeglid on põhiliselt failis [07](07-keeled.md); see fail
lisab dokumendiliigid, struktuuri, uuendamise reeglid ja kontrollid. Allikas: `ljvis-2` (AGENTS.md, RULES.md,
`docs/README.md`, keeletoimetuse ülevaade) ja see harness.

## 1. Põhimõtted

1. **Dokument on osa muudatusest.** Käitumise, API, andmemudeli, konfiguratsiooni või käskude muutus uuendab
   dokumenti **samas PR-is** (vt §5).
2. **Üks tõde, üks koht.** Ära kopeeri sama sisu kahte faili; viita. Genereeritav sisu (OpenAPI, mock-andmed,
   ekraanipildid, tehnoloogia ülevaate versioonid) genereeritakse ja kontrollitakse (`--check`), mitte ei kirjutata käsitsi.
3. **Kirjuta lugejale.** Iga dokument nimetab sihtrühma ja eesmärgi esimeses lõigus.
4. **Lähtefailid on repos.** Confluence'i jt koopiad uuendatakse repo lähtefailide põhjal; kunagi vastupidi.
5. **Dokument peab olema kontrollitav:** käsud töötavad, lingid lahenevad, näited vastavad koodile.

## 2. Dokumendiliigid

| Liik | Sihtrühm | Keel | Asukoht | Märkus |
|---|---|---|---|---|
| Kasutusjuhend | ametnik, ettevõtja esindaja | eesti | `docs/user-guide/` | peatükid sammudena, ekraanipildid genereeritud |
| Administraatori juhend | administraator | eesti | `docs/admin-guide/` | kasutajad, õigused, seadistus, andmed |
| Andmehalduse juhend | andmehaldur | eesti | `docs/andmehaldus/` | klassifikaatorid, õigused, algandmed |
| Arhitektuur ja töödokumendid | arendajad | eesti või inglise (üks keel dokumendis) | `docs/architecture/`, `docs/workingdocs/` | kategooriad indeksis |
| ADR (arhitektuuriotsus) | arendajad, ülevaatajad | vt [07](07-keeled.md) | `docs/architecture/decisions/` | §4 |
| Runbook | valvetöö | inglise | `docs/runbooks/` | sümptomid, diagnoos, lahendus, eskaleerimine |
| API / leping | integreerijad | inglise | OpenAPI / JSON Schema repos | genereeritud mock ja kliendid |
| README | uus arendaja | vt [07](07-keeled.md) | iga komponendi juures | "mida, miks, kuidas käivitada" |
| Muudatuste logi | kasutajad, tellija | eesti | `docs/muudatused.md` | §6 |
| Töölogi | agent, arendaja | vaba | `wip/` | **ei commiti** ([12](12-toologi.md)) |

## 3. Kirjutamisreeglid

Keel, täpitähed, em-dash ja identifikaatorite reegel: [07](07-keeled.md). Lisaks:

- **Tehnilises tekstis järgi ASD-STE100 põhimõtteid** (ka eesti keeles): lühike lause, üks juhis lause kohta,
  tegija nimetatud, tegumood vältida, sama mõiste = sama termin, seletamata lühendeid ei kasutata.
- **Toimingud käskudena**, eeltingimus enne toimingut: "Käivita Docker. Seejärel käivita `make ci`."
- **Pöördumine on ühtne dokumendi sees.** Kasutaja- ja administraatorijuhendites mitmuse viisakusvorm
  ("Klõpsake nuppu Salvesta"); arendajadokumentides käskiv kõneviis ("Käivita …").
- **Terminid:** eestikeelses selgituses eestikeelne termin ("lõpp-punkt", "seanss"), identifikaator originaalis
  (`endpoint`). Hoia projekti terminiloend ja kasuta seda järjepidevalt.
- **Lühendid** seleta esmakordsel kasutamisel; kasutusjuhendi sissejuhatuses on lühendite tabel.
- **Kasutajaliidese nupu- ja välja nimed** säilita täpselt nii, nagu need ekraanil on.
- **Ei eksitavaid üldistusi** ("kõik väljad on kohustuslikud"). Kui reegel sõltub tüübist, kirjuta tüübid välja.
- **Näited peavad töötama**: käsk on kopeeritav, väljund vastab tegelikule. Sünteetilised andmed, mitte päris
  isikuandmed ([04](04-turvalisus.md)).
- **Tabel** võrdluseks ja loendiks, **numbriline loend** sammudeks, **kood-plokk** käskudeks (ühes plokis üks käsk).
- **Kõik joonised on Mermaid** ([§11](#11-joonised-alati-mermaid)): tekstina, kommenteeritavad ja diffitavad.

## 4. Struktuur ja mallid

**Juhendi peatükk:** pealkiri → mida see peatükk selgitab (1-2 lauset) → eeltingimused → sammud →
oodatav tulemus → levinumad vead → seotud peatükid.

**Töö- või arhitektuuridokument:** eesmärk → kontekst → otsus või kirjeldus → tagajärjed ja piirangud → viited.

**ADR** (hoia 1 lehekülg): pealkiri ja number → staatus → kontekst → otsus → tagajärjed → alternatiivid.
Uus otsus, mis muudab varasemat, **uuendab seda ADR-i**, ei lisa dubleerivat. Sidecar'i, uue kolmanda osapoole
komponendi, murdva lepingu või turvamudeli muutuse kohta on ADR kohustuslik ([02](02-sidecar.md), [13](13-planeerimine.md)).

**Runbook:** sümptomid → diagnoos (käsud) → lahendus → eskaleerimine → tagantjärele kontroll.

**README:** mida see on, miks eraldi, kuidas käivitada, kuidas testida, kuhu edasi.

## 5. Millal dokumenti uuendada

| Muutus | Uuenda |
|---|---|
| Uus või muudetud API / marsruut / leping | OpenAPI / lepinguskeem, API dokument, mock ([01](01-komponendid.md)), `errors` loend |
| Skeem, uus tabel või veerg | andmemudeli dokument, ERD |
| Uus või muudetud kasutajale nähtav käitumine | **kasutusjuhendi toorik enne PR-i ja ülelugemine (§10)**, muudatuste logi (§6), ekraanipildid |
| Uus komponent, sidecar, versioon | tehnoloogia ülevaade ([11](11-versioonimine.md)), README, ADR |
| Uus saladus, token, keskkonnamuutuja | paigalduse ja saladuste dokument ([04](04-turvalisus.md)), `.env.example` |
| Uus käsk, test või skript | AGENTS.md "Käsud", [09](09-testimine.md), [10](10-testide-kirjutamine.md) |
| Kood-, SQL-, DSL-, skeemi- või konfiguratsioonimuutus | **testitav kirjeldus** ([10 §8](10-testide-kirjutamine.md)) PR-i lõigus (dokumendi-PR: "Ei kehti") |
| Reegel või protsess | AGENTS.md ja `docs/harness/` ([AGENTS.md](../../AGENTS.md), "Hoolda seda faili") |
| Rike tootmises | runbook (uus rida või uus fail) |

Uuenda **enne PR-i loomist**, mitte hiljem. PR-i kirjelduses nimeta uuendatud dokumendid.

## 6. Muudatuste logi (`docs/muudatused.md`)

- Ainult **kasutajale nähtavad** muudatused; refaktor, CI ja testid ei kuulu.
- Päeva pealkiri `## YYYY-MM-DD`, **üks plokk päeva kohta**, uusim ülal. Sama päeva eri muudatused
  eraldi `###` teema all, tühi rida vahel.
- Kasuta sõna "parendused", mitte "parandused", kui kirjeldad täiendusi.
- Iga punkt kirjeldab **mõju kasutajale**, mitte implementatsiooni.
- Rakenduse versiooni muutusel viita versioonile ([11](11-versioonimine.md)).

## 7. Ekraanipildid ja genereeritud sisu

- Ekraanipildid genereeritakse skriptiga (Playwright), mitte ei tehta käsitsi; skript logib ise sisse, kasutab
  sünteetilisi andmeid ja fikseeritud keelt.
- **Pilt on testi samm.** Ekraanipilt tehakse samast Playwright stsenaariumist, mis on test (happy path, corner case,
  jama sisend); pilte ei tehta stsenaariumist, mida ei testita ([10 §4](10-testide-kirjutamine.md)).
- Pildid asuvad peatüki kõrval kaustas `images/<jaotis>/`; viide suhtelise teega.
- Mock-andmed, OpenAPI-st tulevad failid ja tehnoloogia tabeli versioonid on **genereeritud**: ära muuda käsitsi,
  muuda allikat ja käivita generaator (`--check` kontrollib triivi CI-s).
- Joonised: Mermaid ([§11](#11-joonised-alati-mermaid)); Confluence/Jira jaoks renderdatud pildifailid.
- Mdbook või sarnane: sisukord (`SUMMARY.md`) on kontrollitud; uus peatükk lisatakse sinna.

## 8. Keeletoimetus

- Enne väljalaset vaata juhendid läbi: kirjavead, ebaühtlased terminid, ebaselged juhised, keelte segamine,
  vastuolulised tabelid.
- Salvesta toimetuse ülevaade (`docs/quality/YYYY-MM-DD-keeletoimetus.md`): mis vaadati, mis leiti, mis parandati,
  mis jäi vaatamata.
- Koodinäited, identifikaatorid, API väärtused, logisõnumid ja nupunimed jäävad muutmata.

## 9. Kontrollid (enne PR-i)

Käivita `make test-fast` (sisaldab dokumendikontrolli `scripts/check-docs.py`):
- kõik suhtelised Markdowni lingid lahenevad (fail olemas)
- iga `docs/harness/*.md` fail on lingitud failist AGENTS.md
- sisukorra fail (`SUMMARY.md`) viitab ainult olemasolevatele failidele

Käsitsi:
- [ ] sihtrühm ja eesmärk on esimeses lõigus
- [ ] lühikesed laused, ühtne termin, ühtne pöördumine
- [ ] käsud ja näited töötavad, andmed sünteetilised
- [ ] uuendatud kõik §5 tabeli dokumendid; muudatuste logi, kui muutus on kasutajale nähtav
- [ ] ADR olemas, kui §4 seda nõuab
- [ ] genereeritud sisu on genereeritud, mitte käsitsi muudetud

## 10. Kasutusjuhend: toorik funktsionaalsusega kaasa

Kasutusjuhend ei ole hilisem lisa. Seda **kirjutatakse samal ajal, kui funktsionaalsus valmib**.

**Reeglid**
1. **Enne PR-i on vähemalt esmane kasutusjuhendi toorik olemas** igale kasutajale nähtavale funktsioonile (uus või muudetud
   vorm, vaade, toiming). PR-i lõik "Kasutusjuhend" nimetab peatüki; kui funktsioon ei ole kasutajale nähtav, kirjuta "Ei kehti".
2. **Toorikuks on mdbook.** Peatükk on fail `docs/user-guide/NN-teema.md` ja rida failis `docs/SUMMARY.md`; raamat ehitatakse
   `mdbook build docs` käsuga (`docs/book.toml`: `language = "et"`, `src = "."`). Algus: mall
   [`wip/_kasutusjuhendi-peatukk-mall.md`](../../wip/_kasutusjuhendi-peatukk-mall.md).
3. **Toorik sisaldab ainult kontrollitud käitumist.** Allikas on [testitav kirjeldus](10-testide-kirjutamine.md) ja
   tegelik funktsioon, mitte oletus ega kood. Mida ei tea, märgi avatud küsimusena PR-is, mitte kirjuta ära.
4. **Toorik on luu, mitte valmis juhend.** Peatükis on sihtrühm, eeltingimused, sammud, oodatav tulemus, levinud vead ja
   seotud peatükid; ekraanipildi koht on märgitud kommentaariga `<!-- EKRAANIPILT: <stsenaarium> -->`.
5. **Nahk ja liha hiljem:** lõplik tekst ja **ekraanipildid Playwrightiga** (§7) lisatakse eraldi sammuna (sama PR või järgmine).
   Toorik ei blokeeri funktsiooni PR-i, kui see on olemas ja üle loetud.

**Ülelugemine on kohustuslik.** Kasutusjuhendis on vigade sattumine väga halb praktika: kasutaja usaldab seda sõna-sõnalt.
**Pärast koostamist loe iga peatükk ja iga lõik uuesti läbi**, enne commit'i.

| Kontrolli | Küsimus |
|---|---|
| Käitumine | Kas iga samm vastab sellele, mida funktsioon tegelikult teeb? Proovi sammud läbi (UI/API/`make pw-watch`). |
| Nimed | Kas nupu-, välja-, menüü- ja staatusenimed on täpselt nagu ekraanil ([§3](#3-kirjutamisreeglid))? |
| Järjekord | Kas sammude järjekord ja eeltingimused on õiged; kas eeltingimus on enne toimingut? |
| Tabelid ja loendid | Kas need on omavahel ja teiste peatükkidega vastuolus (nt staatuste loend, kohustuslikud väljad)? |
| Üldistused | Kas on eksitavaid üldistusi ("kõik väljad on kohustuslikud") või tüübist sõltuvaid reegleid kirjutamata? |
| Terminid | Üks termin ühe mõiste kohta; lühendid seletatud ([07 §1](07-keeled.md)). |
| Lingid | Kas sisemised lingid ja ristviited lahenevad (`scripts/check-docs.py`, `mdbook build docs`)? |
| Andmed | Kas näited on sünteetilised ega sisalda isikuandmeid ega tokeneid? |

Soovitus: **teine agent või mudel** loeb peatüki sõltumatult läbi ja võrdleb funktsiooniga; autor kirjutab töölogisse, mida
kontrollis ja mida parandas ([12](12-toologi.md)).

**Kontroll automaatselt.** `make test-fast` ja `make ci` käivitavad `mdbook build docs`, kui `docs/book.toml` on olemas;
puuduv `mdbook` on **viga** (fail-closed), mitte vahelejätmine. CI paigaldab `mdbook`-i kinnitatud versiooniga
(`ci.yml`), nagu muud sõltuvused ([04 §5](04-turvalisus.md)).

## 11. Joonised: alati Mermaid

**Kõik joonised on Mermaid.** Ei Graphviz, PlantUML, draw.io ega käsitsi tehtud pilti allikana. Joonis elab repos tekstina:
kommenteeritav, diffitav ja uuendatav.

**Tüübid:** `flowchart` (põhivoog, otsused), `sequenceDiagram` (kes kellele mida kutsub, sh mandaat), `stateDiagram-v2`
(olekud), `erDiagram` (andmemudel), `classDiagram` (struktuur).

**Kus:** Markdownis koodiplokk keelega `mermaid`. Kui joonist kasutatakse mitmes kohas või see läheb Confluence'i või Jirasse, on see
eraldi fail `docs/diagrams/<nimi>.mmd`.

**Plaanides on joonis kohustuslik.** Põhivoog ja andmete liikumine peavad olema visuaalselt tuvastatavad ([13](13-planeerimine.md)):
- **tavaline plaan:** vähemalt üks joonis, kui muudatus puudutab 2 või rohkem komponenti; triviaalsel muudatusel pole vaja;
- **megaplaan:** arhitektuuri- ja andmevoo joonis on kohustuslik; keerulisel voos ka `sequenceDiagram`;
- joonisel on **põhivoog** (kes kellele mida teeb), **andmete liikumine** (millised andmed liiguvad kuhu) ja **kus andmed
  salvestatakse** (append-only tabel), vajadusel **mandaat** igal kanalil ([04 §3a](04-turvalisus.md)).

```mermaid
flowchart LR
  K[Kasutaja] -->|HTTP| R[Ruuter]
  R -->|SQL| S[Resql]
  S -->|INSERT| D[(PostgreSQL)]
  R -->|X-Internal-Service-Token| C[Sidecar]
```

```mermaid
sequenceDiagram
  participant K as Kasutaja
  participant R as Ruuter
  participant S as Resql
  K->>R: päring + õigused
  R->>R: guard kontrollib kutsujat
  R->>S: SQL (allowlist)
  S-->>R: viimane rida
  R-->>K: vastus
```

**Joonise reeglid**
- Pealkiri või selge ülesanne; **üks mõte ühe joonise kohta**; tükelda suur joonis.
- Sõlme silt ≤ 25 märki rea kohta (`<br/>` reavahetuseks); **ei `;` märkuses** (Mermaidi lause lõpp).
- Nimed vastavad koodi nimedele (komponent, tabel, marsruut); tähendus ei sõltu ainult värvist.
- Vaata joonis **renderdatult** enne commit'i; vigane Mermaid ei renderda ja on viga.

**Confluence ja Jira: alati eraldi pildifailid.** Need ei toeta Mermaidi otse; Mermaid-koodiplokk jääks tekstina nähtavale.
1. **Allikas jääb repos** (`.mmd`); pilti ei joonistata käsitsi.
2. **Renderda pildid** `scripts/render-diagrams.sh`-iga (mermaid-cli, kinnitatud versioon): **SVG** (Confluence, mdbook) ja
   **PNG** (Jira) failid `docs/diagrams/<nimi>.svg` ja `.png`.
3. **Lae pilt manusena üles** ja lisa lehele või tiketile pildina koos **alt-tekstiga**; ära kleebi Mermaid-koodi.
4. **Uuendamine:** muuda `.mmd`, renderda uuesti, laadi sama failinimega uuesti üles. Pilti ei muudeta käsitsi.
5. Genereeritud pildid commit'itakse koos `.mmd`-ga samas PR-is; pilt ja allikas ei tohi lahkneda.
6. Confluence'i/Jira sünkroonimise skript ([14 §1](#1-põhimõtted): lähtefailid on repos) laeb üles **pildid**, mitte `.mmd`.

**Kontroll.** `scripts/check-docs.py` keelab muud joonisekeeled koodiplokis (`dot`, `graphviz`, `plantuml`, `puml`, `ditaa`).
**Avatud kohustus:** esimene PR, mis toob Confluence'i või Jira, lisab renderdussammu CI-sse ([16 §6](16-uus-projekt.md)).
