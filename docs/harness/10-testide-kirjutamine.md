# 10 Testide kirjutamine

[09](09-testimine.md) ütleb, **millal** ja **mida** jooksutada. See fail ütleb, **kuidas** testi kirjutada.

## 1. Põhimõtted

- **Kirjuta test koos koodiga**, sama PR-is. Veaparanduse puhul kirjuta test esimesena ja veendu, et see
  ebaõnnestub; seejärel paranda.
- **Testi käitumist, mitte implementatsiooni.** Test peab püsima rohelisena sisemise refaktori järel.
- **Üks test, üks põhjus ebaõnnestuda.** Nimi ütleb, mida kontrollitakse ja mis on oodatud tulemus.
- **Iseseisev ja korratav.** Ei sõltu teisest testist, järjekorrast, kellaajast, võrgust ega juhuslikkusest.
  Kasuta fikseeritud kella ja seemet.
- **Kontrolli tulemust, mitte seda, et midagi juhtus.** Iga test sisaldab vähemalt ühe sisulise väite.
- **Mock ainult piiril** (võrk, kell, väline teenus). Oma koodi ei mockita.
- **Sünteetilised andmed.** Ei päris isikukoode ega prod-andmeid ([04 §2](04-turvalisus.md)).

## 2. Struktuur: Arrange / Act / Assert

```
nimi:  <tegevus>_<tingimus>_<oodatud tulemus>
       nt  rejects_request_without_token_with_401
           returns_latest_revision_when_two_versions_exist
```

1. **Arrange:** seadista andmed ja olek (seemne- või fikstuurifailist).
2. **Act:** üks tegevus.
3. **Assert:** konkreetne väide (väärtus, staatus, kuju). Vältida `assert(true)` ja ainult "ei visanud viga".

## 3. Mida iga juhtumi puhul katta

Iga uue käitumise jaoks vähemalt:

| Juhtum | Näide |
|---|---|
| Õnnestumine | õige sisend, õiged õigused → oodatud vastus |
| Vigane sisend | puuduv kohustuslik väli → 400; vale tüüp; liiga pikk |
| Tühi / null / äärmus | tühi massiiv, piirväärtus, `LIMIT` ülempiir |
| Õigused | õiguseta kasutaja → 403; autentimata → 401; teise objekti omanik → 403/404 |
| Korduv kutse | sama päring kaks korda annab sama tulemuse (idempotentsus) |
| Samaaegsus | kaks kirjutust samale id-le ei riku "viimane rida võidab" |
| Fail-closed | tühi token, tühi vastus, mitte-array Resql-vastus → keeldumine, mitte lubamine |
| **Jama sisend** | vale tüüp, tähemärgid ja süstimisstringid (`<script>`, `'; DROP`, `../`), liiga pikk, emoji ja nulltähed, vale kodeering, hiiglaslik fail, juhuslik prügi → selge viga, ei krahhi, ei salvesta, ei lekita |

## 4. Tüübipõhised juhised

### SQL ja append-only (SQL-regressioon)
- Kirjuta kaks versiooni sama id-ga → päring tagastab uuema ([03](03-andmebaas-append-only.md)).
- Kirjuta tombstone → kirje ei ole otsingus.
- Muuda identiteeti/volitust → vana volitus ei ärka.
- Rakenduse roll proovib `UPDATE`/`DELETE` → viga.
- Mahutest (`EXPLAIN (ANALYZE, BUFFERS)` 1 M rea juures) kuumale teele; asserti plaanisõlm (`Index Only Scan`) ja piir ajale.

### Ruuter DSL (`dsl-test`)
- Fail `DSL-tests/<marsruut>.test.yml`, üks stsenaarium juhtumi kohta.
- Kata guardi keeldumised ja `validate_input` 400-d (need on saavutatavad enne esimest `call:`-i).
- Välisteenused (Resql, sidecar) `mode: mock-http`.
- Kõik, mis jõuab andmebaasini, kuulub API-testi (allpool).

### API / integratsioon (`.http`, Newman)
- Uus päring algab `###`. Assert'id: staatus, vastuse kuju, võtmeväljad.
- Test loob ise oma andmed ja ei sõltu teise faili seemnest.
- Iga marsruudi kohta vähemalt üks positiivne ja üks negatiivne (õiguseta) juhtum.

### Frontend (vitest + Testing Library)
- Testi, mida kasutaja näeb ja teeb (roll, silt, tekst), mitte komponendi sisemist olekut.
- Hookid: `renderHook`; võrk mockitud piiril (`msw` või projekti valik).
- i18n: test ei sõltu tõlketekstist, kui võimalik; vähemalt üks test kontrollib, et mõlemad keeled sisaldavad uusi võtmeid.

### E2E (Playwright)
- **Katta kõik põhivood.** Põhivoog on iga kasutajale nähtav töövoog, mida kasutusjuhend kirjeldab (sisselogimine, vormi
  loomine, muutmine, kinnitamine, avalikustamine, otsing, failid jne). Voogude loend on testitavas kirjelduses
  ([§8](#8-testitav-muudatuse-kirjeldus-nii-et-odavam-mudel-saab-üheselt-aru)); **voo-katvus** on testitud voogude arv jagatud voogude arvuga ja peab olema 100 %.
- **Igal vool on kolm testiliiki:** (1) **happy path**; (2) **corner case'id** (tühi, piirväärtus, pikim lubatud, dubleerimine,
  topeltklikk, tagasi- ja värskendusnupp, aegunud seanss, õigusteta roll); (3) **jama sisend** (§3 rida "Jama sisend": vale
  tüüp, süstimisstringid, liiga pikk, emoji, prügi): lehel on selge veateade, midagi ei salvestata, JS-viga ei teki.
- **Ekraanipildid ja testid on samad stsenaariumid:** kuna kasutusjuhendi pildid tehakse Playwrightiga, siis iga pilt on
  mõne testi samm; pilt ei teki stsenaariumist, mida ei testita ([14 §7](14-dokumentatsioon.md)).
- Iga test kontrollib ka, et brauseri konsoolis ei ole vigu ja võrgupäringud ei ole 5xx.
- Kasuta rolli/sildi lokaatoreid, mitte CSS-klasse. Ootamine sündmusele, mitte `sleep`.
- Test peab olema jälgitav: käivitatav `make pw-watch`-iga (§7).
- Iga test alustab puhtast olekust.

### Sidecar
- Ühiktestid teegi- või keele-standardiga (`go test`, `cargo test`, `pytest`, JUnit).
- **Lepingutest:** päring/vastus vastab OpenAPI/JSON Schema'le; sama skeemi kasutab mock.
- Integratsioonitest Ruuteri kaudu; `/health`, `/ready`, `/metrics` vastavad.

### CronManager töö
- Käivita töö kaks korda järjest: teine kord ei muuda tulemust (idempotentsus).
- Partii piir: töö töötleb ühe partii ja teatab, kui palju jäi.

## 5. Mida mitte teha

- Ei `skip`, `xit`, `@Ignore` ega väljakommenteeritud testi ilma issue-viiteta.
- Ei nõrgenda väidet (`toBeTruthy` asemel täpne väärtus), et test läbiks.
- Ei suurenda ajalõppu ega lisa `retry`-d, et peita ebastabiilsus. Leia põhjus.
- Ei kopeeri prod-andmeid fikstuuri.
- Ei testi mock'i enda käitumist.
- Ei jäta testi, mis jookseb 0 väitega.
- Ei kirjuta veateksti dokumentatsiooni ega testi **mälu järgi**: käivita viga päriselt ja kopeeri tegelik väljund.

## 6. Kui testide käivitamise failid puuduvad: loo need

Projekt peab saama käivitada kolm taset ühe käsuga ([AGENTS.md "Käsud"](../../AGENTS.md)). Kui järgmisi faile
pole või need on tühjad skeletid, loo/täienda need **enne esimese funktsionaalsuse PR-i**:

| Fail | Ülesanne |
|---|---|
| `Makefile` | käsud `test`, `test-fast`, `ci` |
| `scripts/lib.sh` | ühised abifunktsioonid; "0 sammu jooksis" = viga |
| `scripts/suites.sh` | komplektide definitsioonid (ühine kiirele komplektile ja CI-le) |
| `scripts/test-fast.sh` | kiire komplekt: tüübid, lint, ühiktestid, DSL, SQL staatiline |
| `scripts/test-one.sh` | üks fail või kaust; runner valitakse tee järgi |
| `scripts/test-ci.sh` | kiire komplekt + CI pinu käivitus + integratsioon + e2e |
| `scripts/check-diff-coverage.sh` | uue ja muudetud koodi katvus ≥ 90 % (`diff-cover`), jookseb `make ci` osana |
| `scripts/jooksuta_nahtavalt_ui_testid.sh` | Playwright nähtava brauseriga ja viitega (`make pw-watch`, `make pw-ui`) |
| `scripts/validate-dsl.sh` | `dsl-lint --audit` ja `dsl-test` Ruuteri pildist |
| `docker-compose.ci.yml` | CI pinu (ainult CI jaoks vajalikud erinevused) |
| `.github/workflows/ci.yml` | CI-pipeline, mis jookseb **automaatselt** PR-ide ja `main`-i push'i peal ja **kutsub `make ci`** (ei kopeeri samme); toimingud kinnitatud commit'i SHA-ga, `BASE` = PR-i alus |

Reeglid:
1. Skriptid tuvastavad olemasolevad komplektid ja jätavad puuduvad vahele (`skip`), kuid **kui ükski
   samm ei jooksnud, on tulemus viga**.
2. Lisades uue komplekti (nt esimene sidecar), lisa selle samm skriptidesse **ja** CI-sse samas PR-is.
3. CI kutsub `make ci`, mitte ei korda samme käsitsi. Nii on lokaalne ja CI jooks identsed konstruktsiooni poolest;
   uus komplekt lisatakse ainult `scripts/`-i.
4. Iga skript on käivitatav (`chmod +x`), kasutab `set -euo pipefail` ja annab nullist erineva exit-koodi vea korral.
5. Skriptid ei sisalda saladusi ega kõvakodeeritud versioone; versioonid tulevad Dockerfile'ist/lockfile'ist.
6. Kontrolli skripte ka **puhtast checkout'ist** (`git clone` uude kausta, käivita `make ci`).

## 7. `http-tests` teenuse leping ja Playwright'i konfiguratsioon

**`http-tests` teenus (docker-compose.ci.yml)**
- `profiles: ["test"]`, et `up -d --wait` seda pikaealise teenusena ei käivitaks; `docker compose run` käivitab selle ikkagi.
- `environment: TEST_FILES: ${TEST_FILES:-}`, et `make test T=tests/foo.http` jookseks ainult selle faili; tühi väärtus = kõik.
- `depends_on` teenuste peal `condition: service_healthy`.

**Playwright (`frontend/playwright.config.ts`)** peab toetama käsitsi, jälgitavat jooksu
([09 §3.3a](09-testimine.md)):

```ts
import { defineConfig } from '@playwright/test';

const slowMo = Number(process.env.PW_SLOWMO ?? 0);

export default defineConfig({
  use: {
    launchOptions: { slowMo },          // PW_SLOWMO=800 -> viide iga tegevuse vahel (ms)
    trace: 'retain-on-failure',
    video: 'retain-on-failure',
  },
  retries: 0,                           // sama lokaalselt ja CI-s; ebastabiilsust ei peideta kordustega
});
```

Reeglid:
- Peata režiim on vaikimisi (`slowMo = 0`), nii et CI ei aeglustu. Käsitsi režiim lisab viite ainult `PW_SLOWMO` kaudu.
- `pw-watch` kasutab 1 töötajat, ilma kordusteta ja pika ajalõpuga (120 s), et inimene jõuaks jälgida.
- Testid ei sisalda `page.waitForTimeout`-e ega kõvakodeeritud viiteid selleks, et "jälgitavamaks" teha; kasuta `PW_SLOWMO`.
- Iga uus Playwright'i test peab töötama nii peata kui `pw-watch` režiimis.

## 8. Testitav muudatuse kirjeldus (nii, et odavam mudel saab üheselt aru)

**Reegel.** Iga **kood-, SQL-, DSL-, skeemi- või konfiguratsioonimuudatuse** kohta kirjutatakse **testitav kirjeldus** (mall: [wip/_testitav-kirjeldus.md](../../wip/_testitav-kirjeldus.md)).
Testide kirjutaja, **ka odavam mudel**, kasutab seda kirjeldust **ainsa allikana**: ta ei pea koodi ära arvama ega vestlust lugema.
Kirjeldus tehakse **enne koodi** (osa plaanist, [13](13-planeerimine.md)) ja uuendatakse töö käigus. **Asukoht:**
töö ajal töölogi lõigus "Testitav kirjeldus" (`wip/` ei commiti), **PR-is PR-i kirjelduse lõigus "Testitav kirjeldus"**
(see on testide kirjutaja allikas teises sessioonis või masinas); alamagendile antakse kirjeldus **tema juhises tervikuna**.
**Dokumendi-PR** (ainult dokumendid, mallid, harness'i skriptid ilma rakenduskoodita) ei vaja testitavat kirjeldust: kirjuta
PR-i lõiku "Ei kehti".

**Sisu (kohustuslik).**
1. **Mis muutus:** 1-3 lauset käitumise muutusest kutsuja vaatenurgast.
2. **Funktsioonid ja marsruudid:** nimi, fail, uus või muudetud, üks lause "mida teeb".
3. **Juhtumid iga funktsiooni kohta, tabelina:** juhtum, **täpne sisend** (väärtused, mitte "sobiv väärtus"),
   **täpne oodatud tulemus** (väärtus, staatus, kuju). Katta **kõik §3 juhtumid**: õnnestumine, vigane sisend,
   tühi/null/piirväärtus, õigused, korduv kutse, samaaegsus, fail-closed. Juhtum, mis ei ole asjakohane, märgi "Ei kehti"
   koos põhjusega (mitte tühi rida).
4. **Andmed ja seis:** sünteetilised andmed, seemned, eeltingimused; mida test ise loob.
5. **Mida ei testita ja miks.**
6. **Kuidas käivitada:** käsk ja oodatud tulemus (testide arv, katvus).
7. **Valmis-kriteerium:** iga juhtumi rida on test; katvus ≥ 90 %.

**Kirjutamisreeglid üheseks mõistmiseks.**
- Täpsed väärtused ja nimed, mitte kirjeldused ("kuupäev `2026-10-23`", mitte "tänane kuupäev").
- Üks termin ühe mõiste kohta ([07](07-keeled.md)); ei "jne", "sarnane", "vastavalt vajadusele".
- Iga juhtum on **iseseisev**: sisend + oodatud tulemus ühel real, ilma viiteta teisele juhtumile.
- Oodatud tulemus on **kontrollitav** (väide), mitte "töötab korrektselt".
- Viited koodile `fail:funktsioon`, mitte "see funktsioon".
- Kui juhtum sõltub otsusest, mida kasutaja pole teinud, kirjuta see **avatud küsimusena**, mitte oletusena.

**Kontroll enne testide kirjutamist.** **Teine agent või mudel** (mitte kirjelduse autor) saab kirjelduse **ilma muu
kontekstita** ja kirjutab sellest testid. Kui ta küsib selgitust või peab midagi ära arvama, on kirjeldus puudulik:
täienda kirjeldust, mitte ära selgita suuliselt. Kui teist agenti pole, kirjuta testid ise **ainult kirjelduse põhjal**
ja märgi PR-i, et sõltumatut kontrolli ei tehtud.
