# 08 Koodistandardid

Üldpõhimõte: kirjuta koodi nii, nagu ümbritsev kood on kirjutatud. Enne kirjutamist loe naaberfaile.
Kommentaaride keel ja kirjutusreeglid: [07](07-keeled.md).

## Üldine

- Lihtsaim lahendus, mis nõude täidab. Ära lisa abstraktsiooni, konfiguratsiooni ega üldistust "igaks juhuks".
- Üks funktsioon teeb ühte asja. Väldi sügavat pesastamist; kasuta varajast tagasipöördumist.
- Nimed ütlevad, mida asi teeb. Ei lühendeid, mis pole projektis levinud.
- Kommentaar selgitab **miks**. Kommentaar ei kordasta koodi ega kirjelda ajalugu.
- Ei kommenteeritud surnud koodi. Ei `TODO` ilma issue-viiteta.
- Ei kõvakodeeritud URL-e, tokeneid, ID-sid ega "maagilisi arve". Kasuta konstanti (`constants.ini`, env, klassifikaator).
- Vigu ei neelata. Käsitle või anna edasi koos kontekstiga; ei `catch {}` tühjalt.
- Formaat tuleb tööriistast (`.editorconfig`, prettier, eslint, gofmt, ktlint). Käsitsi formaati ei vaielda.
- Uus sõltuvus vajab põhjendust PR-is (vt [04 §5](04-turvalisus.md)).

## Shell ja skriptid

- **Ära kasuta `sed -i`.** GNU (Linux, CI) ja BSD (macOS) käituvad erinevalt (`sed -i ''` vs `sed -i`). Kasuta Pythoni
  või `perl -pi -e`, mis töötavad mõlemal.
- Skripti algus: `set -euo pipefail`. Pea meeles, et `cmd | grep -q` võib pipefail'i all SIGPIPE tõttu ebaõnnestuda:
  salvesta väljund esmalt muutujasse.
- Muutujad jutumärkides; failinimed tühikutega peavad töötama.

## Nimetamine

| Asi | Konventsioon |
|---|---|
| SQL tabel/veerg | `snake_case`, ainsus tabelil, `created_at`, `created_by`, `revision` |
| Resql parameeter allowlist'is | `camelCase`; SQL-is `snake_case` |
| Ruuter marsruudi fail | `kebab-case.yml`, tee = URL |
| Liquibase fail | `YYYYMMDDHHMMSS-kirjeldus.sql` |
| TypeScript | `camelCase` muutuja/funktsioon, `PascalCase` tüüp/komponent, `UPPER_SNAKE` konstant |
| Go / Rust / Kotlin | keele tavad (`gofmt`, `rustfmt`, ktlint) |
| Haru, commit | vt [05](05-git-commit-pr.md) |

## SQL (Resql)

- Üks fail = üks päring. Failipäises YAML-kommentaar: `description`, `params` (allowlist), `returns`.
- Parametriseeritud, **kunagi stringide liitmist**. Tüübid selgelt: `::DATE`, `::BOOLEAN`, `NULLIF(:p,'')`.
- Uued väljad lisatakse allowlist'i, `INSERT` veergude ja `VALUES` **lõppu**.
- `INSERT`, `get` ja `update`-sarnane (uus versioon) päringud hoitakse sünkroonis.
- Append-only mustrid ja kontroll: [03](03-andmebaas-append-only.md).
- Selgesõnaline veergude loetelu; `SELECT *` ainult väikesel sisetabelil.

## Ruuter (YAML)

- Iga marsruut kuulutab `declaration`: `allowlist` (tüübiga), `returns`, `internal`.
- Allowlist, `extractRequestData` ja Resql body peavad klappima (kõik kolm kohta).
- Guard on keeldumine vaikimisi; avalik marsruut on põhjendatud erand.
- Veakoodid läbi `validate_input` (domeeni kood), mitte ainult mootori üldine 400.
- Kontrolli Resql vastuse **staatust** enne tühja vastuse tõlgendamist.
- Ei kommentaare, mis kuuluvad commit-sõnumisse. Ei em-dash'i.

## DMapper (Handlebars)

- Mall vastab Resql `get` väljundile (nimed, tüübid, null-käsitlus).
- Muudatus mallis → uuenda vastav test.

## Liquibase

- Idempotentne (`IF NOT EXISTS`, `CREATE OR REPLACE VIEW`); alati rollback-fail.
- Rakendatud changeset'i ei muudeta. VIEW-migratsioonidele `ignore:true`, kui projekt nii nõuab.
- Suure tabeli indeks: `CREATE INDEX CONCURRENTLY`.

## Frontend (React + TypeScript)

Kasutajaliides ehitatakse TEDI-ga ja oma CSS on minimaalne: [15](15-kasutajaliides.md).

- `strict` TS; ei `any` ilma põhjenduseta; ei `// @ts-ignore`.
- Komponendid järgivad olemasolevaid prop-mustreid; loogika hookidesse, kuvamine komponenti.
- Kõik tekstid i18n-ist, **mõlemas keeles** (`et.json` ja `en.json`).
- Kuupäevad: tühi string → `null`; boolean otse.
- Ligipääsetavus: label igal väljal, klaviatuur, kontrast (WCAG 2.1 AA).
- Õigusi frontend ei otsusta; ta peidab ainult nupu, server keeldub.
- Ei saladusi, ei API-võtmeid bundle'is.

## Sidecar'i kood

- Keele tavad + [02](02-sidecar.md). Konfiguratsioon env-ist, mitte failidest repos.
- Iga väljuv kutse: ajalõpp, kontekst, piiratud kordus. Iga sisend: valideeritud, suurusega piiratud.
- Tulemus ja tõrge on struktureeritud JSON-logis ilma isikuandmeteta.

## Dokumentatsioon

- Uus teenus/komponent: README ("mida, miks, kuidas käivitada") + rida tehnoloogia ülevaates.
- Arhitektuuriotsus: ADR (probleem, valik, tagajärjed). Muudab ADR varasemat, uuenda seda, ära lisa dubleerivat.
- Joonised on alati Mermaid, plaanides ka põhivoog ja andmete liikumine ([14 §11](14-dokumentatsioon.md)); read ≤ 25 märki.
