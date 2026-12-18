## Miks

<!-- Probleem või vajadus. Link issue'le. 1-3 lauset. -->

## Mida

<!-- Muudatused kihtide kaupa: Liquibase / Resql / DMapper / Ruuter / Frontend / sidecar -->

## Kuidas kontrollisin

<!-- Käsud ja tulemused. UI muudatusel ekraanipilt. -->

## Testitav kirjeldus

<!-- Mall: wip/_testitav-kirjeldus.md. Funktsioonid, juhtumid (täpne sisend -> täpne oodatud tulemus), andmed,
     mida ei testita, käsk, katvus. Nii, et odavam mudel kirjutab testid ainult sellest. Dokumendi-PR: "Ei kehti". -->

## Kasutusjuhend

<!-- Kasutajale nähtava funktsiooni puhul: peatüki fail (docs/user-guide/...), staatus (toorik / üle loetud), avatud küsimused.
     Mall: wip/_kasutusjuhendi-peatukk-mall.md. Kui funktsioon pole kasutajale nähtav: "Ei kehti". -->

## Päringute kontroll (append-only) / Query review
## Päringute kontroll (append-only)

<!-- Iga uue/muudetud SQL kohta: muster, indeks, EXPLAIN (ANALYZE, BUFFERS) võtmeread, aeg 1M rea juures.
     Kui SQL-i ei puudutata, kirjuta "Ei puuduta SQL-i". -->

## Turvalisus

<!-- Auth-guard, sisendi valideerimine, saladused, isikuandmed. Kui mõju puudub, põhjenda. -->

## Migratsioon ja tagasivõtt

<!-- Liquibase fail, rollback, keskkonna muudatused (env, Secret, konstant). -->

## Sõltumatu review

<!-- Review-agent (mudel/sessioon), voorude arv, vaidlustatud leiud, lõpp-verdikt APPROVED. -->

## Kontrollnimekiri

- [ ] Review tehtud enne PR-i, 0 märkust
- [ ] Sõltumatu review-agent kinnitas (APPROVED) või dokumendi-PR (ei nõuta)
- [ ] CI roheline
- [ ] Katvus ≥ 90 % (rida ja haru) ja test iga loogikat sisaldava funktsiooni jaoks (dokumendi-PR: ei kehti)
- [ ] Päringukontroll tehtud (03)
- [ ] Turvakontroll tehtud (04)
- [ ] Versioonid tõstetud (muudetud komponendid ja rakendus), vt `docs/harness/11-versioonimine.md`
- [ ] `docs/muudatused.md` uuendatud, kui vaja
- [ ] Kasutajaliidese muudatus: Playwright katab kõik põhivood (happy path, corner case'id, jama sisend), voo-katvus 100 %
- [ ] Kasutusjuhendi toorik olemas ja iga peatükk ja lõik uuesti üle loetud (kasutajale nähtav funktsioon)
- [ ] AGENTS.md / `docs/harness/` uuendatud, kui vaja
- [ ] AGENTS.md ja `docs/harness/` uuendatud, kui vaja
- [ ] Saladusi ei ole; testandmed sünteetilised
