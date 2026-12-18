# 12 Töölogi (`wip/`)

Iga ülesande kohta peab agent kirja **töölogi**: ühe md-faili, kus on tema seis ja leiud. Logi aitab jätkata pärast
katkestust või konteksti kokkuvõtet, annab kasutajale ülevaate ja on sisend lõpuülevaatusele (§4).

## 1. Reegel

1. **Enne töö alustamist** loo fail `wip/<ülesande-lühiselgitus>.md` (väiketähed, sidekriipsud, ASCII, nt
   `wip/etoimik-sync-otsuse-kaitse.md`). Mall: [wip/_mall.md](../../wip/_mall.md).
2. **Töö ajal hoia seda ajakohasena**, mitte lõpus tagantjärele: uuenda pärast iga loogilist sammu, leidu, otsust
   ja ebaõnnestumist.
3. **Lõpus** tee ülevaatus (§4) ja pane tulemus faili.
4. Üks ülesanne = üks fail. Jätkuva ülesande puhul jätka sama faili.
5. Kasutaja sõnum "mis seis on?" vastatakse selle faili põhjal.
6. **Enne teise repo või haru analüüsi loe värskeimat seisu:** `git fetch`, seejärel loe `origin/<alus-haru>`
   (nt `git show origin/dev:fail`, `git grep ... origin/dev`), mitte aegunud lokaalset haru ega vana
   `node_modules`-i. Kirjuta logisse, **millist commit'i ja kuupäeva** luged. Aegunud seis annab valed järeldused
   (näide: TEDI versioon 18.1.0 lokaalselt, tegelik 19.1.1 `origin/dev`-is). Kahtlusel kontrolli faktid üle
   teisest allikast (lockfile, muudatuste logi).

## 1a. Kontekst ja compact

Töölogi on **tõe allikas**, mitte sinu mälu. Kontekst on piiratud ja pikk ülesanne kokkuvõtab selle (compact).
Seepärast:

1. **Kontrolli regulaarselt oma konteksti suurust** (pärast iga suuremat sammu, enne suurt lugemist ja enne
   uue alamülesande algust). Kui kontekst hakkab täis saama, tee compact **ise ja varakult**, mitte siis,
   kui tööriist selle sunnib.
2. **Enne compacti uuenda logi.** Kirjuta faili kõik, mida kokkuvõttes ei tohi kaduda: seis, leiud, otsused
   põhjendusega, ebaõnnestumised, avatud küsimused, **haru nimi, viimase commit'i hash ja järgmine konkreetne samm**.
   Mida pole logis, võib compact'is kaduda.
3. **Pärast compacti (või uues sessioonis) loe logi esimesena.** Jätka logi, mitte mälu järgi. Kui kokkuvõte ja logi
   lähevad lahku, usu logi ja kontrolli fakte (`git log`, `git status`).
4. **Logi peab olema iseseisev:** võõras agent peab selle põhjal saama tööd jätkata ilma vestluse ajaloota.
5. Ära lisa compact'i ettekäändel logisse pikki väljavõtteid (logid, diffid); viita failile, käsule või commit'ile.
6. Kui kasutaja pani sulle uue sõnumi (uus nõue, muudatus), kirjuta see **kohe** logisse, mitte alles lõpus.

## 2. Mis faili kuulub

| Lõik | Sisu |
|---|---|
| Eesmärk | 1-3 lauset: mis on ülesanne ja mis on valmis |
| Plaan | plaan enne koodi ([13](13-planeerimine.md)) |
| Seis | märkeruudud sammude kaupa; mis on tehtud, mis pooleli, mis blokeeritud |
| Leiud | mida avastasid koodist, andmetest, tööriistadest (fakt + kus; mitte oletus) |
| Otsused | mida valisid ja **miks**; hüljatud variandid |
| Ebaõnnestumised | mis ei töötanud, veateade, mida proovisid |
| Avatud küsimused | mida kasutajalt vaja |
| Kontrollid | käsud ja tulemused (testid, `make ci`, EXPLAIN) |
| Jätkamispunkt | haru, viimane commit, **järgmine konkreetne samm** (vt §1a) |
| Lõpuülevaatus | üldistatavad õppetunnid (§4) |

Reeglid: ei saladusi ega isikuandmeid logis ([04](04-turvalisus.md)); fakt eraldi oletusest; kirjuta nii, et
võõras agent saaks tööd jätkata.

## 3. Kus fail asub

`wip/` on **lokaalne töökaust**: selle sisu ei commiti (`.gitignore`). Repos on ainult `wip/README.md`,
`wip/_mall.md` ja `wip/_megaplan-mall.md`. Kui kasutaja palub logi jagada, kopeeri see PR-i kirjeldusse või issue'sse, mitte ära commiti.

## 4. Lõpuülevaatus: mida võiks projektis üldistada

Kui ülesanne on lõppenud, loe oma töölogi läbi ja küsi:

- Kas leidsin **vea, mis võib korduda** teises kohas (mustrit, mida reeglid ei kata)?
- Kas mõni **käsk, kontroll või töövõte** säästis aega ja võiks olla kõigile standard?
- Kas mõni reegel osutus **ebaselgeks, vastuoluliseks või täitmatuks**?
- Kas tekkis **uus kompromiss või otsus**, mis väärib ADR-i?
- Kas mõni skript, mall või fikstuur oleks kasulik **taaskasutatav**?

Siis:
1. Kirjuta kandidaadid logi lõpuülevaatuse lõiku (iga: õppetund, kuhu see kuuluks, mõju).
2. **Paku need kasutajale välja** lühidalt (kandidaat + kuhu lisataks) ja **küsi üle**. Ära lisa reeglit omaalgatuslikult.
3. Kasutaja nõustumisel lisa reegel õigesse faili (`AGENTS.md`, `docs/harness/…`) **eraldi PR-is** või samas, kui
   see on ülesande osa ([05](05-git-commit-pr.md)). Kui ei nõustu, märgi logisse "hüljatud".
4. Kui midagi üldistatavat pole, kirjuta "Üldistatavat polnud" ja ära küsi tühjalt.
