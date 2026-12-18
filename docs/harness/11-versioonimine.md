# 11 Versioonimine (SemVer)

Kasutame [Semantic Versioning 2.0.0](https://semver.org/) (`MAJOR.MINOR.PATCH`) **kolmel tasandil**:

1. **Komponent: kasutajaliides** (frontend)
2. **Komponent: sidecar** (iga sidecar eraldi)
3. **Rakendus tervikuna** (kogu süsteemi väljalase)

Komponendi muutus tõstab alati ka rakenduse versiooni.

## 1. Mis on versioon ja kus see elab

| Üksus | Versiooni allikas (üks koht) | Märkus |
|---|---|---|
| Rakendus | `VERSION` projekti juures (või Helm chart `appVersion`) | Selle järgi märgitakse väljalase ja pildid |
| Kasutajaliides | `frontend/package.json` | |
| Sidecar | sidecari oma manifest: `Cargo.toml`, `pyproject.toml`, `gradle.properties` või `VERSION` (Go) | Üks allikas sidecari kohta |
| Kolmanda osapoole komponent (Ruuter, Resql, DMapper, CronManager, TIM, PostgreSQL, baaspilt) | Dockerfile / compose / Helm (tag + digest) | Meie ei versioonita neid, aga nende muutus tõstab rakenduse versiooni (§3) |

Rakenduse versioonile vastav komponentide versioonide tabel on failis `docs/architecture/technology_overview.md`
(veerud: komponent, versioon, allikas, kasutusel alates). Uuenda seda samas PR-is.

Versioon on **üks tõde**: ära kirjuta sama versiooni kahte kohta käsitsi. Kui tööriist vajab seda mujal,
genereeri see.

## 2. Mida tõsta

| Muutus | Tase | Näide |
|---|---|---|
| Murdev muutus lepingus (API, sündmuse kuju, andmemudel, konfiguratsioon, eemaldatud väli/lõpp-punkt) | **MAJOR** `X.0.0` | `1.4.2 → 2.0.0` |
| Uus tagasiühilduv funktsionaalsus (uus vorm, lõpp-punkt, väli, sidecar'i uus operatsioon) | **MINOR** `x.Y.0` | `1.4.2 → 1.5.0` |
| Veaparandus, turvaparandus, UI-täpsustus, sõltuvuse väike uuendus ilma lepingumuutuseta | **PATCH** `x.y.Z` | `1.4.2 → 1.4.3` |

Reeglid:
- **Üks tõus PR-i kohta üksuse kohta.** Mitme muutuse korral vali kõige suurem tase.
- Tõus tehakse **samas PR-is**, kus muutus on. Mitte hiljem, mitte eraldi "versiooni PR-is".
- Kui PR ei muuda ühegi komponendi ega rakenduse käitumist (ainult `docs/harness/`, CI, testid), versiooni ei tõsteta.
- Avaldatud versiooni ei muudeta. Viga parandab uus versioon.
- Eelväljalase: `1.5.0-rc.1`. Eelväljalase ei lähe tootmisse.
- `0.y.z` ei kasuta. Enne esimest tootmisväljalaset on versioon `1.0.0-rc.N` (N kasvab iga PR-iga, mis versiooni tõstab);
  esimene tootmisväljalase on `1.0.0`.
- HTTP API versioon URL-is (`/v1/…`) muutub ainult MAJOR-tõusul. Vana versioon elab üleminekuperioodi.

## 3. Rakenduse versioon: ülekanne komponentidest

**Rakenduse tõus ≥ kõige suurem tõus muudetud komponentide seas.**

| Muutus | Komponendi tõus | Rakenduse tõus |
|---|---|---|
| Frontend uus funktsioon | MINOR | MINOR |
| Frontend veaparandus | PATCH | PATCH |
| Sidecar murdev leping (ja kõik, mis seda kasutavad, kohandatakse) | MAJOR | MAJOR |
| Sidecar uus funktsioon | MINOR | MINOR |
| Skeemi migratsioon (Liquibase), uus tabel/veerg | | MINOR (tagasiühilduv) / MAJOR (murdev) |
| Ruuter/Resql/DMapper/Cron DSL uus lõpp-punkt või väli | | MINOR |
| DSL veaparandus | | PATCH |

### Kolmanda osapoole komponendi uuendus

Kui uuendad kasutatavat komponenti (nt Ruuter `0.12.1-rc → 0.13.0-rc`, baaspilt, PostgreSQL), **tuleb tõsta ka rakenduse versiooni**:

| Uuenduse laad | Rakenduse tõus |
|---|---|
| Ainult turva- või veaparandus, meie leping ja konfiguratsioon muutumatud | PATCH |
| Uus funktsioon, mida me kasutame, või tähelepanuväärne käitumise/konfiguratsiooni muutus | MINOR |
| Murdev muutus, mis nõuab meie DSL-i, konfiguratsiooni või andmete muutmist | MAJOR |

Kontrolli komponendi muudatuste logi enne taseme valikut ja kirjuta valik PR-i kirjeldusse
("Ruuter 0.12.1-rc → 0.13.0-rc, ainult parandused → rakendus PATCH"). Uuenda ka tabelit
`technology_overview.md` ja kinnita uus pilt **digestiga**.

## 4. Kuidas tõsta (kontrollnimekiri PR-is)

- [ ] Millised üksused muutusid? (frontend / iga sidecar / DSL / skeem / kolmanda osapoole komponent)
- [ ] Iga muutunud komponendi versioon tõstetud õiges tasemes
- [ ] Rakenduse versioon tõstetud ≥ kõige suurem komponenditõus
- [ ] `technology_overview.md` tabel uuendatud
- [ ] `docs/muudatused.md`-i kuupäevaplokk viitab rakenduse uuele versioonile (kui projekt logi peab)
- [ ] Pildi tag = komponendi versioon; baaspilt digestiga
- [ ] PR-i pealkirja/commit'i tüüp vastab tasemele: `feat` → MINOR, `fix`/`perf`/`sec` → PATCH, `!` või `BREAKING CHANGE` → MAJOR;
      `docs`, `test`, `ci`, `chore`, `refactor` (käitumist muutmata) → **versiooni ei tõsta**

## 5. Kontroll ja väljalase

- CI kontrollib, et muudetud komponendi failide puhul on selle versioon tõstetud ja rakenduse versioon ≥ nõutav.
  (Kui kontrolli veel pole, loo see samas PR-is, mis esimese versioonitud komponendi toob.)
- Väljalase: git-tag `vX.Y.Z` rakendusele; komponendi tag `<komponent>-vX.Y.Z` (nt `frontend-v1.5.0`).
  **Tagi loob inimene või väljalase-pipeline, mitte agent.**
- Pildid ehitatakse väljalase-pipeline'is arm64-le ja märgistatakse versiooniga.
