# 07 Keeled

**Otsus (kasutaja, 2026-10-28):** **juhendid, PR-i tekstid ja commit-sõnumid on eesti keeles**, kirjutatud
**ASD-STE100 (Simplified Technical English) põhimõtete järgi**, nagu `ljvis-2` `AGENTS.md` lõik "Tehnilise
dokumentatsiooni keel". Üks keel ühe asja jaoks; ära sega keeli ühes repos.

## Jaotus

| Artefakt | Keel | Märkus |
|---|---|---|
| **Juhendid ja harness'i dokumendid** (kasutajajuhend, administraatori juhend, `docs/harness/`, ADR-id, runbook'id) | **eesti** | ASD-STE100 põhimõtted (§1) |
| **Commit-sõnumid** | **eesti** | prefiks `tüüp(skoop):` jääb inglise keelde (tööriistad); kokkuvõte käskivas kõneviisis ([05 §3](05-git-commit-pr.md)) |
| **PR pealkiri ja kirjeldus** | **eesti** | pealkirjas sama prefiks `tüüp(skoop):`; mall on eestikeelne |
| Kasutajale nähtavate muudatuste logi (`docs/muudatused.md`) | **eesti** | |
| Kasutajaliidese tekstid | **eesti + inglise** | `et.json` ja `en.json` alati koos |
| Identifikaatorid (muutujad, tabelid, veerud, marsruudid, failid, haru nimi) | **inglise** | tööriistad, otsing; ASCII |
| Logi- ja veateated (tehnilised) | **inglise** | otsitavad; ei muudeta keeletoimetuses |
| API väärtused, koodinäited, käsud | **originaalis** | ei tõlgita |
| **Koodikommentaarid** | **inglise** | otsustatud (kasutaja, 2026-10-28); kommentaar selgitab "miks", mitte "mida" ([§2](#2-kirjutamisreeglid)) |
| Ametlikud pealkirjad ja õigusterminid | **eesti, originaalis** | lisa vajadusel sulgudes ingliskeelne vaste |
| Vestlus agendiga | kasutaja keel | |

Tehnilised terminid, mille eesti vaste on ebaselge, jäävad originaalkujul (`endpoint`, `commit`); eestikeelses selgituses
kasuta eestikeelset terminit ("lõpp-punkt", "seanss"), kui see on projekti terminiloendis.

Dokumendiliigid, struktuur, uuendamise reeglid ja kontrollid: [14](14-dokumentatsioon.md).

## 1. ASD-STE100 põhimõtted (eesti keeles)

Eestikeelne tekst rakendab standardi lauseehituse, terminoloogia ja selguse põhimõtteid:
- **Lühikesed, üheselt mõistetavad laused.** Üks juhis või üks põhisõnum lause kohta.
- **Tegija on nimetatud**; eelista aktiivi ("Agent jooksutab testid"), väldi tegumoodi ("testid jooksutatakse").
- **Üks mõiste = üks termin** kogu dokumendis; ei sünonüüme, kõnekeelt, ebamääraseid viiteid ega seletamata lühendeid.
- **Toimingud käskudena, eeltingimus enne toimingut:** "Käivita Docker. Seejärel käivita `make ci`."
- **Ära muuda** tehnilisi identifikaatoreid, API väärtusi, failinimesid, koodinäiteid ega logisõnumeid keeletoimetuse käigus.
- Üks lause ei sisalda mitut sõltuvat tingimust: tükelda; tabel või loend on parem kui pikk lause.

## 2. Kirjutamisreeglid

- **Lühikesed laused.** Üks juhis või üks väide lause kohta.
- **Üks mõiste = üks termin** kogu dokumendis. Väldi sünonüüme.
- **Käsud käskivas kõneviisis**; eeltingimus enne tegevust.
- **Ära tõlgi** identifikaatoreid, API väärtusi, failinimesid, koodinäiteid ega logisõnumeid.
- **Täpitähed on kohustuslikud** eestikeelses tekstis (ä, ö, ü, õ, š, ž).
- **Ei em-dash'i (—) koodis, DSL-is ega kommentaarides.** Kasuta sidekriipsu `-`. (Rakendatud changeset'e ei puutu.)
- Kasuta sõna "parendused", mitte "parandused", kui kirjeldad täiendusi muudatuste logis.
- Kommentaar selgitab **miks**, mitte mida. Ära jäta koodi kommentaare, mis kuuluvad commit-sõnumisse
  ("lisasin X", "parandasin Y"). Ära jäta `TODO` ilma issue-viiteta.

## Muudatuste logi (`docs/muudatused.md`)

- Päeva pealkiri `## YYYY-MM-DD`, uusim üleval; päeva kohta üks plokk.
- Iga teema `###` pealkirjaga; punktid kirjeldavad **kasutaja nähtavat** mõju.
- Mitte-nähtav muudatus (refaktor, CI) logisse ei lähe.
