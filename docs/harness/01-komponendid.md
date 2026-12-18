# 01 Komponendid ja valikuredel

Allikas: `efti-gate-ee` ja `ljvis-2` (AGENTS.md, ADR-id, docker/, CI). Versioonid ei ole siin:
tegelikud versioonid on `docs/architecture/technology_overview.md` ja Dockerfile'ides (digestiga kinnitatud).

## Valikuredel

Vali **esimene** samm, mis ülesande lahendab. Järgmisele sammule liigu alles siis, kui eelmine
on tõendatult võimatu. Kirjuta põhjus PR-i kirjeldusse.

1. **Ruuter DSL** (YAML): marsruut, valideerimine, autoriseerimine, orkestreerimine.
2. **Resql**: iga andmebaasi lugemine ja kirjutamine (SQL-fail = HTTP-lõpp-punkt).
3. **DMapper** (Handlebars): JSON-kuju teisendus ja väljundmallid.
4. **CronManager**: ajastatud töö. Töö kutsub alati Ruuteri lõpp-punkti.
5. **Olemasolev tootekomponent**: TIM, XTR, **FileFerry (S3)**, Liquibase, nginx, Prometheus/Grafana.
6. **Sidecar**: ainult siis, kui 1-5 ei saa. Vt [02-sidecar.md](02-sidecar.md).

## Komponendid

| Komponent | Kasuta, kui | Tugevused | Piirangud (tea ette) |
|---|---|---|---|
| **Ruuter** (Rust, YAML DSL) | HTTP API, auth-guard, töövoog, välisteenuste kutsed | Marsruut = failitee (`GET /v1/x` → `GET/v1/x.yml`); `declaration.allowlist` valideerib sisendi enne esimest sammu (puuduv väli = 400, tüüp jõustatud); `.guard.yml` ahel (sügavaim keeldub viimasena); `template:` alamprogrammid; `parallel_http` piiratud paralleelsus; `detach` jätkab pärast vastust; `dsl-lint --audit` ja `dsl-test` CI-s; väike mälujälg | **Pole tsükleid.** Pole räsi-, krüpto- ega base64-funktsioone. Pole env-asendust (`constants.ini` loetakse käivitusel, muutus vajab restart'i). Pole multipart-töötlust. Vastuses lubatud HTTP-koodid tuleb `http_codes_allow_list`-i lisada |
| **Resql** (Rust) | Iga SQL | Üks `.sql`-fail = üks päring = üks lõpp-punkt; parametriseeritud; distroless; usaldab ainult sisevõrku; eraldi andmeallikad (nt `archive`); päringu allowlist ja `returns` failipäises | Tagastab vea korral `[]` + `X-Resql-Error-*` päise: **kontrolli staatust enne tühjuse tõlgendamist**. Tehingupiirid on ühe faili sees |
| **DMapper** (Handlebars) | Andmeväljade kujundamine, mallid, nt Resql-vastus → API-vastus või dokumendimall | Deklaratiivne, testitav, ei vaja koodi; ei pea kirjutama sidecar'i lihtsa teisenduse jaoks | Mitte loogika-keel: keerukas tingimuslik arvutus kuulub SQL-i |
| **CronManager** | Perioodiline töö, arhiveerimine, puhastus, sünkroonimine | Konfiguratsioon failina; SSRF-kaitse (`allowed_private_hosts`); admin-token | Töö = HTTP-kutse. Töö peab olema idempotentne ja partiidena (üks partii ühe kutse kohta) |
| **FileFerry** (`turnerrainer/FileFerry`, Rust) | **Igasugune S3 (objektihoidla) ligipääs**: failide lugemine, kirjutamine, kopeerimine | Valmis S3 backend, kõvendatud konteiner, bearer-token (`security.inter_service_token_env`), auditilogi, konfiguratsioon failist; Ruuter ei oska S3 ega binaarset keha, FileFerry on selle vahekiht | **Ära kirjuta oma S3 sidecar'it.** Võimekus sõltub versioonist: versioonis 0.2.2-alpha on `POST /v1/files/copy` (backendite vahel, tee järgi, ilma sisuta kehas); üleslaadimine JSON-ist (base64), presigned GET, MIME-kontroll ja kokkupõrkevabad võtmed on ettepanek (opt-in `/v1/objects`, mustand ljvis-2 poolt). **Kontrolli enne kasutust FileFerry praegust versiooni ja võimekust**; puuduva võimekuse kohta tee ettepanek FileFerry'le (issue), mitte oma sidecar |
| **Liquibase** | Skeemi muutus | Versioonitud, rollback-faili tugi, `context:dev` seemned | Rakendatud changeset'i muutmine rikub kontrollsumma: lisa alati uus |
| **PostgreSQL** | Ainus püsiv andmeallikas | Osaline indeks, GIN, `DISTINCT ON`, advisory lock, JSONB; arvutus lähemal andmetele kui sidecar | Append-only: vt [03](03-andmebaas-append-only.md) |
| **TIM** | TARA/OIDC identiteet, JWT | Valmis; eraldi DB; introspection | Eraldi migratsioonid (TIM migreerib ise): ära puutu selle skeemi |
| **XTR** (Rust) | X-tee väljuv/sisenev SOAP/REST | Valmis X-tee kliendi/teenuse tugi; väike | Konfiguratsioon failis; ära kirjuta uut X-tee klienti |
| **nginx** | Staatilised failid, proksi, SPA | Väga väike, kiire | Ei tee äriloogikat. Registri-stiilsed read-only andmed võib teenindada staatilise JSON-ina |
| **React + TS + Vite** (või Svelte) | Kasutajaliides | Tüübikontroll (`tsc --noEmit`), vitest, Playwright | i18n kõik keeled korraga; ei sisalda saladusi |
| **Prometheus / Grafana / Alertmanager** | Mõõdikud, häired | Standard | Iga uus teenus avaldab `/metrics` ja liigub dashboard'i |
| **Kotlin/Java teenus** | Ainult kui teek on olemas ainult JVM-is (nt AS4) | Küps ökosüsteem | Raske mälu ja käivitus; vt 02 |

## Mustrid, mis töötavad (kasuta uuesti)

- **Sisemine ja avalik Ruuter on eraldi.** Avalik API ei saa kutsuda sisemisi lõpp-punkte.
- **Ruuter ei tee tsükleid.** Kui vajad "iga N kirje kohta": tee üks SQL-päring, mis tagastab kõik
  (`jsonb_agg`), või üks "terve registri" dokument. Ära tee N HTTP-kutset.
- **Tõe allikas failina.** Aeglaselt muutuv konfiguratsioon (register, klassifikaator) võib olla
  YAML repos, mis valideeritakse ehitusajal ja serveeritakse staatilise JSON-ina.
- **Deklaratsioon on leping.** Iga Ruuteri marsruut kuulutab `declaration` (`allowlist`, `returns`,
  `internal`). `dsl-lint --audit` peab andma 0 hoiatust.
- **Muudatuste järjekord kihtide kaupa** (nt uus väli): Liquibase → Resql → DMapper → Ruuter →
  Frontend. Kõik kihid samas PR-is, et API ja andmemudel ei lahku.
- **Mock = sama leping.** X-tee/välisteenuse mock on genereeritud samast allikast kui päris
  marsruut ja kontrollitakse CI-s (`--check`). Ära kirjuta käsitsi kahte versiooni.

## Kui sa pole kindel

Ruuteri piirang (tsükkel, räsi, binaar, voogedastus, raske arvutus) ei ole piisav põhjus sidecar'iks,
enne kui oled proovinud: SQL-is arvutamist, `parallel_http`-i, DMapper'it ja olemasolevat tootekomponenti.
