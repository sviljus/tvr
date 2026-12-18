# 09 Testimine

**Agent jooksutab testid ise.** Ei jäta jooksutamist kasutajale ega CI-le.
Kolm taset: (1) muudatusega seotud testid pidevalt, (2) kõik kiired testid enne commiti,
(3) **täielik CI stack ja kõik testid enne PR-i üleslaadimist**.

## 1. Testipüramiid

| Tase | Mida kontrollib | Tööriist (näited) | Kiirus |
|---|---|---|---|
| Staatiline | süntaks, tüübid, DSL-leping, SQL-reeglid | `tsc --noEmit`, eslint, `dsl-lint --audit`, `validate-dsl.py`, SQL-regressioon (staatiline osa) | sekundid |
| Ühik | üksik funktsioon/komponent | vitest, JUnit/MockK, `go test`, `pytest` | sekundid |
| DSL in-process | Ruuteri guardid, sisendi valideerimine, enne esimest `call:` | `dsl-test` (`DSL-tests/**/*.test.yml`) | sekundid |
| Mock-leping | mock vs päris leping | `DSL-mock-tests`, `--check` generaatoritel | sekundid |
| SQL-regressioon | append-only, volitused, latest-semantika, plaanid | `tests/sql/regression.py` (`--init`, `--performance`) | kümned sekundid |
| Integratsioon / API | kogu pinu üle HTTP | `.http` (IntelliJ HTTP Client), Newman/Postman | minutid |
| E2E / UI | kasutaja voog | Playwright | minutid |

## 2. Mida iga muudatus vajab

| Muudatus | Vähemalt need testid |
|---|---|
| Uus/muudetud **SQL** | SQL-regressioon: kaks versiooni, tombstone, volituse muutus, rolli õigused; plaanikontroll ([03](03-andmebaas-append-only.md)) |
| Uus/muudetud **Ruuter marsruut** | `dsl-lint --audit`; `dsl-test`: puuduv väli (400), vale tüüp, guard keeldub (401/403), õnnestumine; API-test |
| **Guard / auth** | negatiivne test iga keeldumisharu jaoks; "tühi token ei sobi"; "õiguseta kasutaja saab 403" |
| **DMapper** mall | test sisendi → oodatud väljund, sh tühjad/null väljad |
| **Liquibase** | migratsioon tühjale DB-le + olemasolevale; rollback; `init.sql` sünkroon |
| **Dokumendid** | `make test-fast` (`scripts/check-docs.py`: lingid lahenevad, harness-failid lingitud AGENTS.md-st); vt [14](14-dokumentatsioon.md) |
| **Frontend** | ühiktest (hook/komponent), `tsc`, lint, i18n mõlemad keeled, Playwright voo muutusel |
| **Sidecar** | ühik + lepingutest + integratsioon Ruuteri kaudu; `/health`, `/ready`, `/metrics` |
| **Veaparandus** | test, mis **enne parandust ebaõnnestub** ja pärast läbib |
| **CronManager töö** | töö idempotentne (kaks käivitust järjest annavad sama tulemuse); partii piir |

Reeglid:
- Test kontrollib **käitumist**, mitte implementatsiooni. Ei testi kaudselt mock'i enda käitumist.
- Iga test on iseseisev ja korratav; ei sõltu teise testi järjekorrast ega ajast.
- **Negatiivsed juhtumid on kohustuslikud** (vigane sisend, õiguseta, tühi, topelt, samaaegne).
- Ainult sünteetilised testandmed ([04 §2](04-turvalisus.md)). Ei päris isikukoode.
- Uus `.http`-fail/päring algab `###`; assert'id `client.assert`-iga.
- Ära nõrgenda, kommenteeri välja ega märgi `skip` testi, et ehitus läbiks. Ebastabiilne (flaky) test
  on viga: leia põhjus või eralda eraldi issue'ga, ära ignoreeri vaikselt.
- **Katvus on ≥ 90 %** (rida ja haru) **koodil, mille jaoks katvuse tööriist on olemas** (frontend, sidecar'id, skriptid
  ja teegid keeles, millel on katvuse mõõtja). Lävi kehtib **kahel tasemel**:
  1. **kogu mooduli/projekti katvus:** lävi seadistatakse testitööriista konfiguratsioonis (vitest `coverage.thresholds`,
     `go test -coverprofile` + kontroll, `cargo llvm-cov --fail-under-lines`, `pytest --cov-fail-under=90`, jacoco `minimum`);
  2. **uue ja muudatud koodi katvus (diff-katvus):** `diff-cover <katvusraport>.xml --compare-branch=origin/<alus-haru>
     --fail-under=90` (raport Cobertura/lcov/jacoco XML-ina; alus-haru on PR-i alus, vajadusel `BASE=origin/dev`). Käsk
     elab `scripts/check-diff-coverage.sh`-is ja jookseb `make ci` osana. Skript jätab vahele **ainult kuni mõõdetavat
     koodi pole**; niipea kui `frontend/src` või `sidecars/` on olemas, **ebaõnnestub puuduv raport** (fail-closed).
  Kogu läve ja diff-läve **ei langeta ega eira** keegi ise. Läve alandamine on **kasutaja selge otsus**, kirjas ADR-is ja
  PR-is, kehtib nimetatud moodulile ja ajutiselt (kuupäevaga); kuni selleni on lävi 90 %.
  **Avatud kohustus:** praegu ei ole selles repos rakenduskoodi, seega katvust ei mõõdeta. Esimene PR, mis toob mõõdetava
  koodi, **seadistab katvuse tööriista, läve ja `make ci` sammu** (vt [10 §6](10-testide-kirjutamine.md)); sellest ajast
  kehtib lävi kõigile.
- **Kood, mille katvust ei mõõdeta** (Resql SQL, Ruuter DSL, DMapper mallid, Liquibase, `.http`-testid): **asendusmõõt on
  juhtumi-katvus.** Iga päring, marsruut ja mall omab testi **iga testitava kirjelduse juhtumi** kohta ([10 §8](10-testide-kirjutamine.md)):
  vähemalt üks õnnestumise ja üks negatiivne test (vigane sisend, õigused, fail-closed). Marsruudil on vähemalt üks
  `dsl-test` stsenaarium; päringul SQL-regressiooni juhtum. **Avatud kohustus:** esimene DSL- või SQL-PR lisab kontrolli,
  mis ebaõnnestub, kui marsruudil või päringul pole testi (skript `scripts/check-test-presence.py`).
- **Iga funktsiooni jaoks on test.** Iga funktsioon, mis sisaldab loogikat (haru, tsükkel, arvutus, valideerimine, vigade
  käsitlus), saab oma testi, ka privaatsed ja abifunktsioonid (otse või avaliku kaudu). Iga uus avalik funktsioon või
  marsruut katab vähemalt [10 §3](10-testide-kirjutamine.md) juhtumid (õnnestumine, vigane sisend, tühi/piirväärtus, õigused,
  korduv kutse, samaaegsus, fail-closed), või kirjeldab, miks mõni neist ei ole asjakohane.
- **Erandid katvusest ja "iga funktsiooni test" nõudest:** genereeritud kood, puhas andmeklass, triviaalne getter,
  käivituspunkt `main`. Nimekiri on projekti konfiguratsioonis ja põhjendus PR-is; nimekiri ei kasva ilma põhjenduseta.
  **Harness'i skeletiskriptid** (`scripts/*`) on erandiks **seni, kuni repos pole rakenduskoodi**. Esimene
  rakenduskoodi toov PR kas lisab nendele testid (nt `tests/scripts/`) ja katvuse või viib need `make`-iga käivitatava
  tööriistade kausta, mis on erandite nimekirjas põhjendusega.
- **Praegune erandite nimekiri** (põhjendatud; faili puudutades lisa sellele test ja eemalda see nimekirjast):
  - `scripts/*.sh` (Bash): katvuse tööriista pole; kontrollitakse `make test-fast`/`make ci` jooksuga ja PR-i negatiivsete katsetega.
  - `scripts/check-docs.py`, `scripts/check-css-budget.py`: harness'i kontrollskriptid; negatiivsed katsed tehtud PR-ides, ühiktestid puuduvad.
  - `scripts/uus_projekt.py` (õhuke käivituspunkt): `run()` on kaetud alamprotsessi testidega, mida katvus ei mõõda.
  Mõõdetav ja kaetud: `scripts/uus_projekt_lib/` (≥ 90 %, `.coveragerc`).
- **Playwright katab kõik põhivood** (voo-katvus 100 %): iga voog omab happy path'i, corner case'id ja jama-sisendi testi
  ([10 §4](10-testide-kirjutamine.md)). Kasutusjuhendi ekraanipildid tulevad samadest stsenaariumidest, mis testid.
- **Katvus ei asenda juhtumite läbimõtlemist.** 90 % tühjade väidetega testidega on tühi number: iga test sisaldab sisulist
  väidet. Kriitilisel loogikal (õigused, autentimine) on **soovitatav** mutatsioonitest, kui keeles on tööriist
  (Stryker, mutmut, cargo-mutants, PIT); see ei ole kohustus ega PR-i blokeerija.
- **Muudatus dokumenteeritakse testitavalt:** vt [10 §8](10-testide-kirjutamine.md).

## 3. Töörütm

**3.1 Arendamise ajal (pidevalt):** jooksuta **ainult muudatusega seotud** testid kohe pärast iga
loogilist sammu.

```bash
# näited, kohanda projektile
npx vitest run src/features/foo                      # üks kaust
TEST_FILES=tests/admin/foo.http docker compose run --rm http-tests
docker run --rm -v "$PWD:/workdir" -w /workdir <ruuter-image> dsl-test --dsl DSL/Ruuter --tests DSL-tests/foo
python3 tests/sql/regression.py --only foo
```

**3.2 Enne commiti:** kõik staatilised, ühiku-, DSL- ja SQL-regressioonitestid (kiire komplekt).

**3.3 Enne PR-i üleslaadimist (push): täielik CI stack, kõik testid.** Kohustuslik.

*Ainus erand:* PR, mis muudab ainult harness'i ja testikäivituse faile (`*.md`, `docs/harness/`, `.github/`,
`Makefile`, `scripts/`) ja repos pole veel ühtegi testikomplekti. Siis ebaõnnestub `make ci` teadlikult
("no test step ran"). Ütle see PR-i "Kuidas kontrollisin" lõigus, kontrolli käsitsi, et lingid ja viited
lahenevad, ja käivita `bash -n scripts/*.sh`. Kui repos on vähemalt üks testikomplekt, erandit ei ole. (Dokumendikontroll `scripts/check-docs.py` on testikomplekt: kui see on olemas, jookseb `make ci` ja erandit pole.)

1. Tõmba harule värske `dev` (`git merge origin/dev`) ja lahenda konfliktid.
2. Käivita `make ci`. See on **ainus tõde**: CI-pipeline kutsub sama käsku, nii et järjekord, pinu ja sammud
   on identsed. Käsk (`scripts/test-ci.sh`) teeb:
   1. kiire komplekt (`scripts/suites.sh`: frontend, DSL, SQL-regressioon, sidekar'id)
   2. käivitab CI pinu oma compose-projektiga (`<kaust>-ci`, `up --build -d --wait`). See hoiab konteinerid ja
      mahud arendus-pinust lahus, **aga mitte hosti porte**: peata arendus-pinu enne (`docker compose stop`) või
      ära avalda CI-override'is hosti porte
   3. integratsioon/API-testid (`http-tests`)
   4. Playwright e2e (peata režiimis)
   5. võtab pinu alla (`docker compose down`, andmeid ei kustutata)
   `docker compose down -v` kustutab andmed ja nõuab **alati kasutaja selget luba**
   ([AGENTS.md](../../AGENTS.md), "Mida agent ei tee").
3. Kui mõni samm ebaõnnestub: **peata, paranda põhjus, alusta uuesti**. Ära pushi punase pinuga.
4. Salvesta tulemuse kokkuvõte (käsk, passed/failed arv) PR-i "Kuidas kontrollisin" lõiku.
5. Kui pinu ei käivitu või testi ei saa jooksutada (keskkonna piirang): **ütle seda otse** PR-is ja
   kasutajale, mida jäi kontrollimata. Ära väida, et kõik on kontrollitud.

**3.3a Playwright käsitsi (inimene jälgib ekraanilt).** Iga Playwright'i komplekt peab olema **alati** käivitatav
nähtava brauseri ja piisava viitega:

```bash
make pw-watch                          # kõik e2e testid, nähtav brauser, 800 ms viide, 1 töötaja
make pw-watch T=e2e/login.spec.ts      # üks test
make pw-watch PW_SLOWMO=1500           # aeglasemalt
make pw-ui                             # Playwright UI-režiim (samm-sammult, ajas tagasi)
PW_DEBUG=1 make pw-watch T=…           # inspektor, peatub igal tegevusel
make stack-down                        # peata pinu, kui oled valmis (pw-watch jätab pinu käima)
```

Peata režiim (CI, `make ci`) on vaikimisi; käsitsi režiim ei asenda seda. Agent kasutab `pw-watch`-i, kui
kasutaja palub testi jälgida või kui UI-testi ebaõnnestumist pole tekstiväljundist võimalik mõista. Nõuded
konfiguratsioonile: [10 §7](10-testide-kirjutamine.md).

**3.4 Pärast pushi:** CI jookseb automaatselt (`.github/workflows/ci.yml` kutsub `make ci` Pythoni 3.11 ja 3.12 peal; lokaalselt vali tõlgendaja: `HUXLEY_PYTHON=python3.11 make ci`) ja auto-fix on sisse lülitatud
([05 §6a](05-git-commit-pr.md)); ära polli. Kui CI on punane ja lokaalne roheline, selgita erinevus (keskkond,
järjekord, aeg, `BASE`, puuduv sõltuvus), ära pelgalt käivita uuesti.

**Käsud:** `make test T=<fail>` (3.1), `make test-fast` (3.2), `make ci` (3.3). Kui neid faile pole, loo need:
[10 §6](10-testide-kirjutamine.md). Testide kirjutamise juhend: [10](10-testide-kirjutamine.md).

## 4. Testitulemuse tõlgendamine

- "0 testi jooksis" on **ebaõnnestumine**, mitte edu (vale filter, vigane path).
- Kontrolli, et test, mida lisasid, tegelikult jooksis (nimi väljundis).
- Ainult exit-kood ei piisa, kui tööriist neelab vigu (`|| true`); vaata ka väljundit.
- Aeglane või ebastabiilne test teata, ära "paranda" ajalõppu pikendades ilma põhjuseta.

## 5. Testide korrashoid

- Test on osa muudatusest: sama PR, sama commit-tsükkel.
- Muudad käitumist → uuenda testi ja põhjenda PR-is, miks vana ootus oli vale.
- Fikstuurid ja seemned on repos ja sünteetilised; lisa, ära kopeeri prod-andmeid.
- Uus kihtidevaheline väli: test kogu ahelas (Liquibase → Resql → DMapper → Ruuter → Frontend).
