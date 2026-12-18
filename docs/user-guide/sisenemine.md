# Sisenemine ja kohustuse tuvastamine

See peatükk kirjeldab, kuidas tootja logib sisse ja saab teada, kas tal on akude tootjavastutuse kohustus.
Kõik andmed on väljamõeldud (mock). Sisselogimine ei kasuta päris TARA-t.

## Sammud

1. **Avaleht.** Vajutage „Logi sisse". Nupp „Simuleeri TARA tõrget" näitab veateadet „TARA mock ei vasta".
2. **TARA mock.** Valige isik. „Mari Maasikas" logib sisse. „Isik ilma eIDAS tunnuseta" annab vea. „Tühista" katkestab sisselogimise.
3. **Minu profiil.** Leht näitab nime ja rolle ettevõtete kaupa. Vajutage „Jätka ettevõtte valikuga".
4. **Ettevõtte valik.** Sisestage registrikood ja vajutage „Otsi äriregistrist".
   - `12345678` leitakse, ettevõte on vaba.
   - `87654321` on juba registreeritud. Teade näitab olemasoleva registreeringu viidet.
   - Mis tahes muu kood annab teate „Sellist ettevõtet äriregistris ei leitud."
5. **Küsimustik.** Vastake kolmele küsimusele. Kui ostate akusid Eesti tarnijalt, sisestage tarnija registrikood. Ilma koodita tuleb viga.
6. **Otsus.** Leht näitab, kas kohustus on. Kui on, vajutage „Jätka registreerimisega". Registreerimine valmib hilisemas etapis.

## Demo roll

Lehe ülaservas valib „Demo roll", millise rolli nimel päringud tehakse. See ei ole autoriseerimine.
„Lähtesta demo" kustutab kogu oleku.
