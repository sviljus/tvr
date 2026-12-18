# 13 Planeerimine: plaan ja megaplaan

**Enne koodikirjutamist tee plaan.** Suure muudatuse puhul tee **megaplaan** ja saa see kasutajalt kinnitatud.
Plaan on odavam kui vale suunas kirjutatud kood.

## 1. Milline plaan

| Muudatus | Plaan |
|---|---|
| Triviaalne: kirjaviga, ühe rea parandus, kommentaar, mis ei muuda käitumist | Plaani ei vaja. Ütle, mida teed |
| **Tavaline**: üks funktsioon või veaparandus, 1-3 faili, üks kiht, ei muuda lepingut; skeem ainult lihtne tagasiühilduv muudatus | **Plaan** (§2) töölogis |
| **Suur**: vähemalt üks alljärgnevast | **Megaplaan** (§3) |

Suure muudatuse tunnused:
- puudutab 3 või rohkem kihti (Liquibase, Resql, DMapper, Ruuter, Frontend, sidecar)
- suur või riskantne skeemimuudatus (murdev muutus, andmete migratsioon suurele tabelile, tabeli ümberstruktureerimine)
  või uus/muudetud päring kuumal teel; lihtne tagasiühilduv muudatus (nt uus veerg või tabel) üksi megaplaani ei vaja
- uus sidecar või uus kolmanda osapoole komponent
- murdev leping (MAJOR, [11](11-versioonimine.md)) või turvamudeli muutus
- ligikaudu üle 400 rea diffi või rohkem kui üks PR
- mitu repot või keskkonna/saladuste muutus

Kahtlusel vali suurem. Kui töö kasvab käigu pealt tavalisest suureks, **peata ja tee megaplaan**.

## 2. Plaan (tavaline muudatus)

Kirjuta töölogisse ([12](12-toologi.md)) lõik "Plaan" **enne** esimest koodirida:

1. **Eesmärk ja valmis-kriteerium:** mis muutub ja kuidas ma tean, et see on tehtud.
2. **Lähenemine:** valitud viis ja põhjus (komponentide redel, [01](01-komponendid.md)). **Joonis (Mermaid):** põhivoog ja andmete liikumine, kui muudatus puudutab 2+ komponenti ([14 §11](14-dokumentatsioon.md)).
3. **Failid ja kihid:** mida muudan.
4. **Testid:** mis testid lisan ja jooksutan ([09](09-testimine.md)); veaparandusel test, mis enne parandust kukub. **Testitav kirjeldus** ([10 §8](10-testide-kirjutamine.md)) on osa plaanist: mõõdetava koodi katvus ≥ 90 % ja test iga loogikat sisaldava funktsiooni jaoks (erandid 09 §2); SQL/DSL/mallide puhul juhtumi-katvus; dokumendi-PR: "Ei kehti".
5. **Päringud ja turvalisus:** kas puudutan SQL-i ([03](03-andmebaas-append-only.md)) või auth/andmeid ([04](04-turvalisus.md)).
6. **Kasutusjuhend:** peatükk ja toorik kasutajale nähtava funktsiooni jaoks ([14 §10](14-dokumentatsioon.md)); ekraanipildid Playwrightiga hiljem.
7. **Versioon:** millist tõusu see vajab ([11](11-versioonimine.md)).
8. **Riskid ja küsimused:** mis võib valesti minna, mida pean kasutajalt küsima.

Pikkus: 5-15 rida. Kui plaanis on avatud küsimus, mis muudab lahendust, **küsi kasutajalt enne koodi**.

## 3. Megaplaan (suur muudatus)

Eraldi fail `wip/<nimi>-megaplan.md` (kasuta [mallina](../../wip/_megaplan-mall.md)). Sisaldab:

| Lõik | Sisu |
|---|---|
| 1. Kontekst ja eesmärk | probleem, kasutaja nõue sõnasõnalt, miks nüüd |
| 2. Ulatuseta | mida siin tahtlikult **ei tehta** |
| 3. Praegune seis | mida uurisid koodist ja dokumentatsioonist (faktid, viited `fail:rida`) |
| 4. Variandid | vähemalt kaks varianti, kompromissid, **soovitus ja põhjendus** |
| 5. Arhitektuur | komponendid ([01](01-komponendid.md)); sidecar'i puhul ADR-mall ([02](02-sidecar.md)); **Mermaid-joonis põhivoost ja andmete liikumisest on kohustuslik** ([14 §11](14-dokumentatsioon.md)) |
| 6. Andmemudel ja päringud | **andmevoo joonis (Mermaid, kuhu andmed salvestatakse)**, append-only mudel, mustrid, indeksid, mahuhinnang, `EXPLAIN` plaan ([03](03-andmebaas-append-only.md)) |
| 7. Turvalisus | auth, andmed, saladused, ründepind ([04](04-turvalisus.md)) |
| 8. Etapid ja PR-id | jaotus **iseseisvalt väljastatavateks** PR-ideks, järjekord, sõltuvused, mida saab paralleelselt |
| 9. Testiplaan | tasemed ja juhtumid etappide kaupa ([09](09-testimine.md), [10](10-testide-kirjutamine.md)) |
| 10. Versioonimine | mõju komponentidele ja rakendusele ([11](11-versioonimine.md)) |
| 11. Väljalase ja tagasivõtt | migratsioonid, konfiguratsioon, kuidas tagasi pöörata |
| 12. Ressursid | arm64 mälu/CPU, uued pildid, maksumus |
| 13. Riskid | tõenäosus, mõju, leevendus |
| 14. Avatud küsimused | mida kasutaja peab otsustama |

**Kinnitus:** esita megaplaan kasutajale kokkuvõttena (eesmärk, soovitatud variant, etapid, riskid, avatud
küsimused) ja **oota selget kinnitust enne koodi kirjutamist**. Töö ei alga vaikimisi kinnitusena. Kui kasutaja
kinnitab muudatustega, uuenda megaplaani ja jätka.

Pärast kinnitust võib megaplaan minna repo dokumentatsiooni (`docs/planning/` või ADR) eraldi PR-is; `wip/`
sisu ise ei commiti ([12 §3](12-toologi.md)). Etapp-PR-id viitavad megaplaani etapile.

## 4. Plaan töö ajal

- **Plaan on elav.** Kui avastad midagi, mis muudab lähenemist, uuenda plaani esimesena, märgi muudatus
  ja põhjus (töölogi "Otsused"), ja anna kasutajale märku, kui see mõjutab ulatust, riski või versiooni.
- Ära kirjuta koodi, mis plaanist kõrvale kaldub, ilma plaani uuendamata.
- Lõpus võrdle tulemust plaaniga: mis jäi tegemata ja miks (töölogi lõpuülevaatus, [12 §4](12-toologi.md)).
- Kui tööriist toetab plan-režiimi, kasuta seda plaani koostamiseks ja kinnitamiseks.

## 5. Mida plaan ei ole

- Mitte bürokraatia: triviaalne töö ei vaja plaani.
- Mitte kood ega pikk essee: täpne, kontrollitav ja nii lühike kui võimalik.
- Mitte tõend: plaan ei asenda teste ega review'd.
