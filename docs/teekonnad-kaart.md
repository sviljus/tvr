# EPR I etapi mock – kaart: teekond → issue → endpoint → ekraan

Allikad: tehniline kirjeldus (p 5.1), GitHub milestone `kemit-ee/epr` „I etapp – akude tootja" (44 issue'd).
**Endpointide nimed ja ekraanid on ettepanek** (kavand), mitte Tellija kinnitatud. Täpsustatakse analüüsietapis.

## Konventsioonid

- **Baastee:** `/epr/v1/...` (Ruuter, DSL-fail `DSL/epr/<METHOD>/v1/<path>.yml`).
- **Roll:** päis `x-role` (väiketähtedega, vt Ruuteri katsetus). Väärtused: `producer`, `community` (TVO/TKO), `waste-handler`, `authorised-rep`, `registrar-chief`, `registrar-viewer`, `supervisor`.
- **Stsenaarium:** `✔` õnnestumine, `✘` ebaõnnestumine. Konkreetne vastus valitakse sisendi järgi (nt registrikood `00000000` → viga), mitte Ruuteri konfiguratsiooni muutmisega.
- **Olek:** GUI hoiab `sessionStorage`'is registreeringu, aruande, mandaadi jm staatused. Ruuter tagastab ainult staatilise vastuse, GUI saadab senise staatuse päringus kaasa (`currentStatus`), mille järgi `switch` valib vastuse.
- **Iga DSL-fail** täidab `declaration` (description, `returns`, `allowlist.body`) ja viitab issue'dele, et OpenAPI tuleks automaatselt.

## Teekondade ülevaade

```mermaid
flowchart LR
  J1[J1 Sisenemine ja kohustus] -->|kohustus on| J2[J2 Eesti tootja registreerimine]
  J1 -->|välismaa| J3[J3 Välismaa tootja]
  J2 --> J4[J4 Andmete esitamine]
  J3 --> J4
  J4 --> J6[J6 Registreeringu lõpetamine]
  J5[J5 Registripidaja: peakasutaja / vaatleja] -.vaated.- J2
  J5 -.vaated.- J4
  J5 -.vaated.- J6
```

---

## J1. Tootja sisenemine (5.1.1)

Issue'd: #2, #3, #4, #5, #23, #24, #25, #26, #115, #134

| # | Samm / ekraan | Endpoint | ✔ / ✘ stsenaarium | Issue |
|---|---|---|---|---|
| 1.1 | Avaleht, „Logi sisse" | `GET /auth/tara/login` | ✔ suunab TARA mocki; ✘ — | #25 |
| 1.2 | TARA mock, tagasipöördumine | `POST /auth/tara/callback` | ✔ isik tuvastatud, konto loodud; ✘ 401 tühistatud / eIDAS tunnus puudub | #25, #23 |
| 1.3 | Minu profiil ja rollid | `GET /me` | ✔ roll(id) ettevõtete kaupa; ✘ 401 | #24, #26 |
| 1.4 | Rolli taotlus (esmane sisselogimine) | `POST /me/role-requests` | ✔ 201; ✘ 400 puudub ettevõte | #25, #26 |
| 1.5 | Ettevõtte valik ja eeltäitmine | `GET /companies/lookup?registryCode=` | ✔ äriregistri andmed + EMTAK + esindusõigus; ✘ 404 | #4 |
| 1.6 | Dubleeringu kontroll | `POST /registrations/duplicate-check` | ✔ vaba; ✘ 409 olemasolev registreering (viide) | #5 |
| 1.7 | Küsimustik (otsustuspuu, samm-sammult) | `GET /questionnaires/battery` | ✔ puu versioon; ✘ 404 tundmatu kategooria | #3, #134 |
| 1.8 | Vastuste esitamine | `POST /questionnaires/battery/answers` | ✔ tulemus `PRODUCER` / `PRIVATE_LABEL` / `NOT_PRODUCER_*`; ✘ 400 tarnija registrikood puudub („ostab Eesti tarnijalt") | #134, #3 |
| 1.9 | Akutüübi valik ja täitmisviis | `GET /classifiers/battery-categories`, `GET /classifiers/chemical-compositions` | ✔ 6 kategooriat versiooniga; ✘ — | #115, #22 |
| 1.10 | Otsuse ekraan (kohustus on / puudub) | `GET /questionnaires/battery/result` | ✔ „kohustus on" → suuna registreerimisele; ✔ „puudub" → selgitus; ✘ 404 vastused puuduvad | #134, #3 |

## J2. Eesti akutootja registreerimine (5.1.2)

Issue'd: #1, #6, #7, #8, #9, #10, #11, #12, #22, #46, #142

| # | Samm / ekraan | Endpoint | ✔ / ✘ stsenaarium | Issue |
|---|---|---|---|---|
| 2.1 | Registreerimisvorm (eeltäidetud) | `POST /registrations` | ✔ 201 `DRAFT`; ✘ 409 duplikaat | #6, #1 |
| 2.2 | Vormi salvestamine (draft) | `PUT /registrations/{id}` | ✔ 200; ✘ 400 | #6 |
| 2.3 | Täitmisviisi reeglid | `GET /rules/fulfilment?category=` | ✔ ühendus kohustuslik / SLI → ise; ✘ — | #22 |
| 2.4 | Dokumendi (finantstagatis) üleslaadimine | `POST /registrations/{id}/documents` | ✔ 201; ✘ 415 vale tüüp / 413 liiga suur | #8 |
| 2.5 | Valideerimine ja esitamine | `POST /registrations/{id}/submit` | ✔ 202 `SUBMITTED`; ✘ 422 vead väljade kaupa (art 55 lg 3) | #7, #46 |
| 2.6 | Kokkuleppe andmete sisestus (TVO valik) | `POST /registrations/{id}/agreements` | ✔ 201 `PENDING_CONFIRMATION`; ✘ 400 / 409 kategooria jaoks ühendus nõutud | #10 |
| 2.7 | Ootab kinnitust (staatuse ekraan) | `GET /registrations/{id}` | ✔ staatus + järgmine samm; ✘ 404 | #1, #10 |
| 2.8 | TVO töölaud: kinnitamist ootavad kokkulepped | `GET /community/agreements?status=pending` | ✔ nimekiri; ✘ 403 vale roll | #11 |
| 2.9 | Kinnitaja volituste kontroll | `GET /agreements/{id}/authority-check` | ✔ juhatuse liige / kehtiv Pääsuke volitus; ✘ 403 volitus puudub + juhis Pääsukese juurde | #142 |
| 2.10 | TVO kinnitab või lükkab tagasi | `POST /agreements/{id}/approve`, `POST /agreements/{id}/reject` | ✔ registreering `ACTIVE`; ✘ 403 volitus aegunud / 409 juba otsustatud | #10, #12, #142 |
| 2.11 | Teavitused (süsteemisisene) | `GET /notifications` | ✔ nimekiri; ✘ — | #12 |
| 2.12 | Registripidaja: erandjuhud | `GET /registrar/applications` | ✔ nimekiri; ✘ 403 | #9 |
| 2.13 | Registripidaja otsus | `POST /registrar/applications/{id}/decision` | ✔ kinnita / lükka tagasi / määra puuduste tähtaeg; ✘ 403 vaatleja | #9 |

## J3. Välismaa akutootja (5.1.3)

Issue'd: #14, #18, #19, #20, #21, #22 (+ viited #15, #16 väljaspool milestone'i)

| # | Samm / ekraan | Endpoint | ✔ / ✘ stsenaarium | Issue |
|---|---|---|---|---|
| 3.1 | Välisettevõtte registreerimine (eIDAS) | `POST /foreign/registrations` | ✔ 201; ✘ 400 / 409 | #14 |
| 3.2 | Välisriigi tunnused ja tõendid | `GET`/`POST /foreign/{id}/identifiers` | ✔ 201 kehtivusajaga; ✘ 400 tõend puudub | #18 |
| 3.3 | Volitatud esindaja valik (kategooria reegel) | `GET /rules/fulfilment?category=` | ✔ „volitatud esindajaga"; ✘ — | #22 |
| 3.4 | Mandaadi loomine (välisettevõte algatab) | `POST /mandates` | ✔ 201 `PENDING_REP`; ✘ 400 ulatus/aeg puudub | #20 |
| 3.5 | Esindaja kinnitab (kahesuunaline) | `POST /mandates/{id}/confirm`, `POST /mandates/{id}/reject` | ✔ `ACTIVE`; ✘ 409 juba otsustatud / 403 | #20 |
| 3.6 | Mandaatide haldus (nimekiri) | `GET /mandates` | ✔ nimekiri; ✘ 403 | #19 |
| 3.7 | Mandaadi lõpetamine | `POST /mandates/{id}/terminate` | ✔ lõpukuupäev fikseeritud; ✘ 400 etteteatamine puudub | #21 |
| 3.8 | Mandaadi vahetamine | `POST /mandates/{id}/replace` | ✔ uus algab vana lõpuga kattuvalt; ✘ 409 | #21, #19 |
| 3.9 | Käsitsi ettevõtte kontroll (registripidaja) | `POST /registrar/foreign-checks/{id}` | ✔ kontrollitud; ✘ 422 puudulikud tõendid | #14, #18, #9 |
| 3.10 | Registreerimise esitamine | `POST /registrations/{id}/submit` | sama mis 2.5 (✔ / ✘) | #6, #7 |

## J4. Andmete esitamine (5.1.4)

Issue'd: #32, #33, #34, #35, #36, #37, #39, #41, #42, #43, #45, #46, #47, #48, #115

| # | Samm / ekraan | Endpoint | ✔ / ✘ stsenaarium | Issue |
|---|---|---|---|---|
| 4.1 | Välise planeerija mock: periood avatakse | `POST /planner/periods/{id}/open` | ✔ `OPEN`; ✘ 409 juba avatud | #41, #32 |
| 4.2 | Välise planeerija mock: periood suletakse | `POST /planner/periods/{id}/close` | ✔ `CLOSED`; ✘ 409 | #41 |
| 4.3 | Perioodi ja tähtaja ekraan (tootja) | `GET /periods` | ✔ aktiivne periood; ✘ — (ei ole avatud perioodi) | #41, #32 |
| 4.4 | Perioodide seadistus (admin) | `GET`/`POST`/`PUT`/`DELETE /admin/periods` | ✔ 200/201; ✘ 400 tähtaeg minevikus / 403 vaatleja | #42 |
| 4.5 | Meeldetuletused (30 p ja 7 p) | `GET /admin/reminders`, `GET /notifications` | ✔ logitud meeldetuletused; ✘ — | #43 |
| 4.6 | Aruande kategooria vorm | `GET /report-templates/battery` | ✔ väljad + klassifikaatorid; ✘ 404 | #34, #37, #39, #115 |
| 4.7 | Aruande draft salvestus | `POST /reports`, `PUT /reports/{id}` | ✔ `DRAFT`; ✘ 409 periood suletud | #34 |
| 4.8 | Reaalajas valideerimine | `POST /reports/validate` | ✔ ok; ✘ 422 vead (väli, väärtus, reegel, soovitus) | #45, #46, #47 |
| 4.9 | Aruande esitamine vormiga | `POST /reports/{id}/submit` | ✔ `ACCEPTED`; ✘ 422 `REJECTED_VALIDATION` / 409 periood suletud | #33, #34 |
| 4.10 | Failimalli allalaadimine | `GET /report-templates/battery.csv`, `GET /report-templates/battery.xsd` | ✔ 200; ✘ — | #35 |
| 4.11 | CSV/XML üleslaadimine | `POST /reports/upload` | ✔ 202 vastu võetud; ✘ 422 rea-tasemel vead (rida, väli) / 415 | #35, #33 |
| 4.12 | Vigade fail (CSV veeruga „viga") | `GET /reports/{id}/errors.csv` | ✔ 200; ✘ 404 | #35, #47 |
| 4.13 | X-tee API (masin-masin) | `POST /xroad/v1/reports` | ✔ 202; ✘ 401 / 422 | #36, #33 |
| 4.14 | Esitamise staatus ja ajalugu | `GET /reports?periodId=` | ✔ staatuste nimekiri; ✘ — | #32 |
| 4.15 | Reeglite haldus (admin) | `GET`/`PUT /admin/rules` | ✔ versioonitud; ✘ 403 vaatleja | #46 |
| 4.16 | Registripidaja: valideerimistõrked | `GET /registrar/validation-failures` | ✔ koond filtritega (tootja, kategooria, periood); ✘ 403 | #48 |
| 4.17 | Registripidaja: statistika | `GET /registrar/validation-failures/stats` | ✔ tõrgete arv ajas, sagedasemad reeglid; ✘ — | #48 |

## J5. Registripidaja peakasutaja ja vaatleja (5.1.5)

Sama endpoint annab erineva vastuse päise `x-role` järgi. Issue'd: #9, #23, #24, #26, #27, #42, #46, #48

| # | Ekraan | Endpoint | `registrar-chief` | `registrar-viewer` | Issue |
|---|---|---|---|---|---|
| 5.1 | Registreeringu detail | `GET /registrations/{id}` | 200 + toimingud (kinnita, lükka tagasi, lõpeta) | 200 ainult lugemiseks | #9, #23 |
| 5.2 | Erandjuhtude otsus | `POST /registrar/applications/{id}/decision` | 200 | 403 `FORBIDDEN` | #9 |
| 5.3 | Kasutajate ja rollide haldus | `GET /admin/users`, `POST /admin/users/{id}/roles` | 200 / 201 | 200 (loetelu) / 403 | #24, #26 |
| 5.4 | Audit log | `GET /audit-log` | 200 filtritega (kasutaja, aeg, tegevus, ettevõte) | 200 ainult lugemiseks | #27 |
| 5.5 | Perioodid ja reeglid | `PUT /admin/periods/{id}`, `PUT /admin/rules/{id}` | 200 | 403 | #42, #46 |
| 5.6 | Tõrgete töölaud | `GET /registrar/validation-failures` | 200 | 200 | #48 |

Lisaks `supervisor` (järelevalve inspektor, #26): `GET /registrations`, `GET /audit-log` ainult lugemiseks.

## J6. Registreeringu lõpetamine (5.1.6)

Issue'd: #28, #29, #30, #31

| # | Samm / ekraan | Endpoint | ✔ / ✘ stsenaarium | Issue |
|---|---|---|---|---|
| 6.1 | Lõpetamise algatus, eeltingimuste kontroll | `GET /registrations/{id}/termination-check` | ✔ kõik lahendatud; ✘ 200 blokeeringud (esitamata aruanded, trahvid) koos lahendusviisiga | #29, #28 |
| 6.2 | Lõpetamise kinnitus | `POST /registrations/{id}/terminate` | ✔ `TERMINATED`; ✘ 409 `BLOCKED` | #28 |
| 6.3 | Ressursside vabastamine | `POST /registrations/{id}/release` | ✔ EPR number, TVO seos, mandaadid vabastatud (soft-delete); ✘ 409 | #30 |
| 6.4 | Taastamine (30 päeva) | `POST /registrations/{id}/restore` | ✔ taastatud; ✘ 410 aegunud | #30 |
| 6.5 | Teavituste saajad (admin) | `GET`/`PUT /admin/notification-recipients` | ✔ 200; ✘ 403 | #31 |
| 6.6 | Teavitused järelevalvele ja ühendusele | `GET /notifications` | ✔ saadetud teated | #31 |
| 6.7 | Audit | `GET /audit-log` | sama mis 5.4 | #28, #27 |

---

## Issue → teekond katvus (44 / 44)

| Issue | Pealkiri | Teekond | Põhiendpointid |
|---|---|---|---|
| #1 | Registreeringu elutsükkel | J2 | `GET /registrations/{id}` |
| #2 | Sisenemine ja kohustuse tuvastamine | J1 | 1.1–1.10 |
| #3 | Küsimustiku raamistik | J1 | `GET /questionnaires/battery` |
| #4 | Äriregistri / EMTAK eeltäitmine | J1 | `GET /companies/lookup` |
| #5 | Dubleeringu kontroll | J1 | `POST /registrations/duplicate-check` |
| #6 | Tootja registreerimine | J2, J3 | `POST /registrations`, `PUT …` |
| #7 | Registreerimisandmete valideerimine | J2, J3 | `POST /registrations/{id}/submit` |
| #8 | Dokumentide üleslaadimine | J2 | `POST /registrations/{id}/documents` |
| #9 | Registripidaja kinnitusvoog | J2, J5 | `/registrar/applications` |
| #10 | Kokkuleppe kinnitamine | J2 | `/agreements` |
| #11 | TVO töölaud | J2 | `GET /community/agreements` |
| #12 | Kinnitusvoog ja teavitused | J2 | `approve`, `GET /notifications` |
| #14 | Välisettevõte ja volitatud esindaja | J3 | `POST /foreign/registrations` |
| #18 | Välisriigi tunnused ja tõendid | J3 | `/foreign/{id}/identifiers` |
| #19 | Mandaadi elutsükkel | J3 | `GET /mandates` |
| #20 | Mandaadi loomine ja kinnitamine | J3 | `POST /mandates`, `confirm` |
| #21 | Mandaadi lõpetamine ja vahetamine | J3 | `terminate`, `replace` |
| #22 | Täitmisviisi reeglid | J1, J2, J3 | `GET /rules/fulfilment` |
| #23 | Kasutajad, autentimine, rollid | J1, J5 | `POST /auth/tara/callback` |
| #24 | Kasutajakonto ja rolli haldus | J1, J5 | `GET /me`, `/admin/users` |
| #25 | TARA autentimine ja konto | J1 | `/auth/tara/*` |
| #26 | Rollide määramine | J1, J5 | `/admin/users/{id}/roles` |
| #27 | Audit log | J5, J6 | `GET /audit-log` |
| #28 | Lõpetamine eeltingimustega | J6 | `POST …/terminate` |
| #29 | Eeltingimuste kontroll | J6 | `GET …/termination-check` |
| #30 | Ressursside vabastamine | J6 | `release`, `restore` |
| #31 | Teavitused pädevatele asutustele | J6 | `/admin/notification-recipients` |
| #32 | Perioodiline andmete esitamine | J4 | `GET /periods`, `GET /reports` |
| #33 | Esitamise kanalid | J4 | `submit`, `upload`, X-tee |
| #34 | UI-vormi loogika | J4 | `/report-templates`, `/reports` |
| #35 | Failimall + validaator | J4 | `POST /reports/upload` |
| #36 | X-tee API | J4 | `POST /xroad/v1/reports` |
| #37 | Kategooriapõhine andmemudel | J4 | `GET /report-templates/battery` |
| #39 | Patareide andmemudel | J4 | `GET /report-templates/battery` |
| #41 | Aruandeperioodid ja meeldetuletused | J4 | `/planner/periods/*` |
| #42 | Perioodide seadistus | J4, J5 | `/admin/periods` |
| #43 | Automaatsed meeldetuletused | J4 | `GET /admin/reminders` |
| #45 | Vormiline valideerimine ja veakuva | J4 | `POST /reports/validate` |
| #46 | Reeglimootor | J2, J4, J5 | `/admin/rules` |
| #47 | Vigade kuvamine kasutajale | J4 | 422 vastuse kuju |
| #48 | Registripidaja teavitamine | J4, J5 | `/registrar/validation-failures` |
| #115 | Aku kategooriate klassifikaator | J1, J4 | `GET /classifiers/*` |
| #134 | Akude otsustuspuu | J1 | `/questionnaires/battery/*` |
| #142 | Kinnitaja volituste kontroll | J2 | `GET /agreements/{id}/authority-check` |

## Lüngad ja küsimused Tellijale

1. **Peatamine ja taastamine:** #1 nimetab elutsüklis „peatamise ja taastamise", aga ühelgi milestone'i issue'l seda ei ole. Kas on skoobis? Praegu ei ole kaardil.
2. **PROTO/PAKIS ülekanne:** #1 mainib olemasolevate registreeringute ülekandmist. Tehniline kirjeldus (p 4.3) jätab reaalse migratsiooni skoobist välja. Kas mock peab näitama ainult ekraani?
3. **Viited väljaspool milestone'i:** #15, #16 (välisettevõtte mandaat/tunnused), #114, #135, #138, #140 (teised otsustuspuud, klassifikaatorid). Mock hõlmab ainult akusid.
4. **Jäätmekäitleja roll:** #10 lubab kokkuleppe kinnitajaks jäätmekäitleja, aga #26 rollide loendis teda ei ole. Mis roll tal on?
5. **Järelevalve inspektor:** #26 loetleb rolli, aga ükski kasutusjuht selle vaadet ei kirjelda. Piirdun loetavate vaadetega.
6. **Käsitsi ettevõtte kontroll (5.1.3):** tehniline kirjeldus nõuab seda, aga issue'sid täpselt ei nimeta. Seotud #14, #18, #9 kaudu, vajab kinnitust.
7. **Failivorming (#33, #35):** CSV-mall või PROTO taksonoomia masinvorming ei ole otsustatud (`[L]`).
8. **Klassifikaatorite allikas (#115):** cl2.stat.ee või lokaalne. Mockis on lokaalne JSON.
9. **Pääsukese ja äriregistri andmed:** mock-andmed, vaja näidisregistrikoode, mis käivitavad erinevaid stsenaariume (nt kehtiv/aegunud volitus).
10. **X-tee (#36):** piisab ühest REST endpointist ja OpenAPI-st, kui reaalset X-tee liidestust ei vajata (p 4.3).
