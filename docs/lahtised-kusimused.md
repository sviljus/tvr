# EPR I etapi mock – lahtised küsimused Tellijale

Allikas: milestone „I etapp – akude tootja" 44 issue'd (märked `[L]` ja jaotis „Avatud küsimused") ning tehnilise kirjelduse võrdlus issue'dega.
Veerg **Vaikimisi eeldus** on see, mida mock teeb, kui Tellija ei vasta. Küsimused tuleb saata esimesel nädalal, sest p 4.2 järgi peab Täitja mõjutatud osas töö peatama.

Prioriteet: **A** = blokeerib teekonna või endpointi kuju, **B** = mõjutab stsenaariume või tekste, **C** = üksikasi, saab hiljem muuta.

## A. Skoop ja teekonnad

| # | Küsimus | Issue | Vaikimisi eeldus |
|---|---|---|---|
| A1 | „Peatamine ja taastamine" on #1 elutsüklis, aga ühelgi milestone'i issue'l seda ei ole. Kas on skoobis? | #1, #41, #14 | Ei ole, mock ei näita |
| A2 | Ühenduse (TVO/TKO) ja jäätmekäitleja roll puudub tehnilise kirjelduse rollide loendis ja #26-s. Kuidas kinnitus prototüübis mängitakse? | #10, #26 | Roll `community` ja `waste-handler` mockis olemas |
| A3 | Millised erandjuhud lähevad registripidaja töölauale (automaatse registreerimise erandid)? | #1, #9 | Kolm näidisjuhtu: duplikaat, puuduv dokument, välisettevõte |
| A4 | Käsitsi ettevõtte kontroll välismaa tootja jaoks (5.1.3): milline issue seda katab ja mis on sisu? | #14, #18 | Registripidaja märgib „kontrollitud" või „puudulik" |
| A5 | PROTO ja PAKISe registreeringute ülekanne (#1) on skoobist väljas (p 4.3). Kas mock näitab ainult ekraani? | #1 | Ainult ekraan, ilma andmeteta |
| A6 | Skoobis on ainult akud? #3, #22, #37 viitavad ka pakendile, rehvidele, elektroonikale (#135, #138, #140, #114) ja #15, #16 pole milestone'is. | #3, #14, #37 | Ainult akud |
| A7 | Kas volitatud esindaja esitab andmed iga tootja kohta eraldi või ühe failiga mitme kohta? | #33 | Eraldi |
| A8 | Faili vorming: CSV-mall või PROTO taksonoomia masinvorming? | #33, #35 | Lihtne CSV-mall + XSD |
| A9 | X-tee API sünkroonne või asünkroonne (ticket + polling)? Kas lisaks tuleb avalik REST API? | #33, #36 | Sünkroonne 202 vastus, ainult X-tee |

## B. Äriloogika, mis mõjutab stsenaariume

| # | Küsimus | Issue | Vaikimisi eeldus |
|---|---|---|---|
| B1 | Oma tarbeks Eestisse tooja: kas ei ole tootja? Kas teenust oma seadmega osutav (rent) on tootja? Kas erandiga elektriseadme aku on välja jäetud? | #134 | Ei ole tootja (KLIM kinnitamata) |
| B2 | Mida ühendus kinnitades kontrollib: ainult seost või ka akutüüpe ja keemilist koostist? Kas süsteem kontrollib ühenduse luba automaatselt? | #10, #7 | Ainult seos ja akutüübid |
| B3 | Ühendus ei vasta: tähtaeg, meeldetuletuste arv, aegumine? Pakutud 14 päeva. | #10, #11, #12, #20 | 14 päeva, 2 meeldetuletust |
| B4 | Kas ühendus võib olla välisriigi tootja volitatud esindaja ja kas see on üks või kaks seost? | #19, #22 | Ei saa olla |
| B5 | Kas teise liikmesriigi tootja saab registreeruda ilma esindajata (EL lihtsustamisettepanek)? | #22, #14 | Esindaja kohustuslik |
| B6 | Mandaadi kohustuslik sisu, kas skannitud volitus piisab, kes kontrollib allkirjastaja õigust, kas digiallkiri (QES) on vaja, eIDAS High või Substantial? | #20, #14, #8 | Ulatus + aeg + üleslaaditud fail, ilma digiallkirjata, Substantial |
| B7 | Esindaja loobumisel registreering peatub: kohe või tähtajaga? Lubatud „orbu" periood? Kattuv mandaadi vahetus? | #14, #21, #19 | Registreering jätkub kuni uue mandaadini, kattuvus lubatud |
| B8 | Registreerimise ja keeldumise tähtajad (PROTO 12 nädalat, 45 päeva), uued menetlustähtajad? | #9 | 12 nädalat / 45 päeva |
| B9 | Aegumine või peatamine on automaatne või vajab haldusakti? Kes otsustab lõpetamise? | #1, #28 | Registripidaja otsustab |
| B10 | Lõpetamine: mis saab esitamata aruannetest (null või „esitamata")? Lõpetamine enne perioodi lõppu? SLA menetlemisele? | #29, #28, #23 | Esitamata aruanded blokeerivad |
| B11 | Ressursside vabastamine: 30-päevane taastamine sobib? Sama numbriga uuesti registreerimine? | #30 | 30 päeva, sama number |
| B12 | Hilja liitunud tootja: tagasiulatuvad kogused, kas esitamine on lubatud ja millal läheb juhtum Keskkonnaametile? Tootja, kelle registreering on perioodi jooksul peatatud? | #32, #41 | Lubatud, märge „hilinenud" |
| B13 | Aruandeperioodid: ainult kvartalid või ka pool-aasta/aasta? Kellele meeldetuletus läheb? SMS skoobis? | #42, #41, #43 | Ainult kvartalid, kontaktisikule, SMS-i ei ole |
| B14 | Kas osaliselt vigast faili aktsepteeritakse (hea osa vastu)? Kas reegli muutus kehtib tagasiulatuvalt? | #35, #46 | Terve fail lükatakse tagasi, ei kehti tagasiulatuvalt |
| B15 | Kas tootja esitab ka kogumise ja käitluse andmed või ühendus? Kas ühikuna on tükiarv vajalik? | #39 | Ainult kg, tootja esitab |
| B16 | Maksunumber: mida esitab mitte-käibemaksukohustuslane? Kas küsitakse kaugmüügi andmeid? Kust tuleb KMKR? | #6, #4 | Väli valikuline, kaugmüüki ei küsita |
| B17 | Kas vastus „kohustust ei ole" kehtib tähtajatult? Kas vastuseid saab tagantjärele muuta? | #3 | Kehtib, muutmine ei ole lubatud |

## C. Andmed, turvalisus ja detailid

| # | Küsimus | Issue | Vaikimisi eeldus |
|---|---|---|---|
| C1 | Klassifikaatorid cl2.stat.ee-st või lokaalselt? Kes annab üle akutüüpide ja keemilise koostise loendi? | #115, #37 | Lokaalne JSON |
| C2 | Millised täiendavad registrid peale ÄR, EMTAK ja Tarviku/MTR eeltäitmiseks? Millised väljad on muudetavad? Kui värsked andmed? | #2, #4 | Ainult ÄR + EMTAK, kõik väljad muudetavad |
| C3 | Dubleerimise korral (M&A) kahe õigusjärglase protseduur | #5 | Kuvatakse olemasolev registreering |
| C4 | Kinnitaja volituste kontroll: kuidas mock Pääsukese volitust imiteerib? Kooskõlastus RIA-ga | #142 | Registrikoodi järgi: juhatuse liige / kehtiv / aegunud |
| C5 | Rolli muutmine 4-silma põhimõttel? Mida teeb Admin-rolli omanik? Kas vaatleja katab Keskkonnaameti vajaduse? | #26, #24 | Üks registripidaja piisab; vaatleja = ainult lugemine |
| C6 | Logide ja dokumentide säilitustähtaeg: 7, 10 või 20 aastat? Kas kasutaja näeb oma andmete muutmise ajalugu (GDPR)? | #27, #8, #6 | 10 aastat, ajalugu nähtav |
| C7 | Teavituste adressaatide loend: milline kohustuslik, milline valikuline? | #31 | Keskkonnaamet + ühendus |
| C8 | Välisriigi registrid: milliseid kolmandaid riike toetatakse? Kas tõendeid valideerib registripidaja või automaatselt? | #18 | Näidisriigid, käsitsi kontroll |
| C9 | Kas tootja saab ühest sisselogimisest sisestada mitme ettevõtte andmeid? | #34 | Jah, ettevõtte valik |
| C10 | Konto taastamine e-posti kaotuse korral. Kas kasutaja saab registripidajalt süsteemisiseselt tuge küsida? | #25, #47 | Ei ole mockis |
| C11 | Statistika reaalajas või vahemäluga? Küsimustiku versioneerimine: uus versioon uutele või ka olemasolevatele? Küsimustiku omanik? | #48, #3 | Reaalajas; ainult uutele |
