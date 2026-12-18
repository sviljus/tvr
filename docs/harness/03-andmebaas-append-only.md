# 03 Append-only andmebaas ja päringukontroll

Kogu süsteem on append-only. See tähendab, et "praegune seis" on **viimane rida loogilise id kohta**.
Halb päring loeb kogu ajalugu. Seetõttu on iga päring kontrollitav.

## 1. Reeglid

1. **Operatiivtabelid on INSERT-only.** "Uuendus" lisab uue rea sama loogilise id-ga. Kehtiv rida =
   suurim `(created_at, revision)`. Järjestus on alati `created_at DESC, revision DESC` (ka anti-join'is).
2. **Rakenduse roll on `SELECT, INSERT`.** Ei `UPDATE`, ei `DELETE`, ei `TRUNCATE`.
3. **Erandid on kaks ja nimetatud:** arhiveerimise retention-`DELETE` ja arhiivi anonümiseerimise `UPDATE`.
   Need asuvad `…/archive/` kaustas, sisaldavad ühte lauset ja on kirjas `.sql-rule-exemption` failis
   põhjendusega. Muu kaudu erandit ei lisata. CI keeldub aegunud kirjetest.
4. **Kustutatud olek on rida**, mitte kustutus (`is_active=FALSE`, `status='DELETED'`, tombstone).
   Kustutus-rida ei tohi kunagi minna arhiivi.
5. **Arhiveerimine** käib CronManager → Ruuter → Resql kaudu, partiidena. Järjekord:
   *SELECT töö-DB-st → INSERT arhiivi (idempotentne, `ON CONFLICT DO NOTHING`) → kontrolllugemine arhiivist →
   ainult 100 % kinnitusel DELETE* (ainult primaarvõtmete järgi, ainult asendatud ridu, `EXISTS newer sibling`).
   Mittevastavus logitakse `FAILED` ja midagi ei kustutata.
6. **Muutuvate atribuutide filter tuleb pärast latest-lahendust.** Muidu muudab identiteedi muutus
   ajaloolise (kehtetu) volituse uuesti kehtivaks.
7. **Turvakriitilisi või kirjutamisjärgseid lugemisi ei tehta read-mudelist.** Read-mudel (`rm_*`)
   on INSERT-only põlvkonna-snapshot koos osutiga (`read_model_pointer`).
8. **Lehekülg on piiratud.** Kõikidel kasutaja-kontrollitud päringutel on `LIMIT` ≤ 1000, negatiivne
   limit/offset kärbitakse nulliks, ja ORDER BY on deterministlik (sh primaarvõti).
9. **Cross-table JOIN pole kuumal teel.** Otsingu veerud on denormaliseeritud. Lubatud on enda-korrelatsiooniga
   anti-join sama tabeli vastu (ADR "latest row NOT EXISTS").

## 2. Kanoonilised mustrid

**Üks id (või väike hulk), kus WHERE kitsendab juba:**

```sql
SELECT DISTINCT ON (id) *
FROM   consignments
WHERE  id = :id
ORDER  BY id, created_at DESC, revision DESC;
```

**Otsing/kuum tee (filtreeri esmalt, siis "pole uuemat"):**

```sql
SELECT c.*
FROM   consignments c
WHERE  c.created_at >= :from                 -- indeksiga kitsendatud
  AND  c.country = :country
  AND  NOT EXISTS (
         SELECT 1 FROM consignments n
         WHERE  n.dataset_id = c.dataset_id
           AND  (n.created_at, n.revision) > (c.created_at, c.revision))
ORDER  BY c.created_at DESC, c.revision DESC
LIMIT  :limit;
```

**Keelatud:** `DISTINCT ON` üle kogu tabeli enne filtrit (materialiseerib kogu viimaste ridade hulga
igal kutsel).

**Indeksid** peavad toetama nii filtrit kui "latest" lahendust, nt `(dataset_id, created_at DESC, revision DESC)`,
`(created_at DESC, revision DESC)`, GIN massiivi `@>` jaoks. Sega indeks ja sortimise võti arvesta
planeerija hinnanguga (GIN hindab haruldast elementi ~0,5 %: vajadusel muuda sortimisvõti avaldiseks).

## 3. Päringukontroll: kohustuslik iga uue või muudetud SQL-i jaoks

Agent teeb need sammud **enne commiti** ja lisab tõendi PR-i kirjeldusse.

**A. Staatiline kontroll (kiire, CI-s)**
- [ ] Ei sisalda `UPDATE`, `DELETE`, `TRUNCATE`, `DROP` (v.a. `.sql-rule-exemption` kirjed)
- [ ] `INSERT` on idempotentne, kui kutse võib korduda (`ON CONFLICT … DO NOTHING` või unikaalne võti)
- [ ] "Latest" on lahendatud ühe kanoonilise mustriga (§2); ORDER BY sisaldab `created_at DESC, revision DESC`
- [ ] Filter pärast latest-lahendust, kui väli on muutuv (volitus, staatus, isikukood)
- [ ] `LIMIT` olemas ja ≤ 1000; deterministlik ORDER BY
- [ ] Pole `SELECT *` väljundis, mida frontend ei vaja (eriti JSONB/XML väljad)
- [ ] Pole `LIKE '%…%'` / `ILIKE` ilma trigramm- või FTS-indeksita
- [ ] Parameetrid tüübistatud (`::DATE`, `::BOOLEAN`), `NULLIF(:p,'')` valikuliste jaoks
- [ ] Resql failipäis (allowlist + returns) klapib päringuga

**B. Plaanikontroll (kohustuslik kuumal teel ja alati kui päring puudutab tabelit > 100 000 rida)**

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE) <päring päris parameetritega>;
```

Jooksuta realistliku mahuga (vähemalt **1 000 000 rida** peamises tabelis, pärast `VACUUM ANALYZE`;
generaator on `tests/sql/regression.py --performance --rows 1000000` või projekti ekvivalent).

Hülga plaan, kui ta sisaldab:
- `Seq Scan` suurel tabelil, mille filter on selektiivne
- `Sort` kogu tabeli üle (peab olema `Index Scan` / `Index Only Scan`, mis lõpeb `LIMIT`-iga)
- `HashAggregate` / `Materialize` üle kõigi viimaste ridade enne filtrit
- `Rows Removed by Filter` ≫ tagastatud ridu (viitab puuduvale indeksile)
- `Buffers: shared read` suurusjärgus tabeli suurus
- hinnangu ja tegeliku ridade arvu lahknevus > 10×

Aktsepteeritav tulemus: **Index (Only) Scan**, lõpetab LIMIT-iga, tegelik aeg < ~50 ms 1 M rea juures
(kuumal teel < 10 ms). Kirjuta PR-i mõõdetud aeg ja plaani võtmeread.

**C. Käitumiskontroll**
- [ ] Test, mis kirjutab kaks versiooni sama id-ga ja kontrollib, et loetakse uuem
- [ ] Test, mis kirjutab tombstone'i ja kontrollib, et rida ei ole otsingus
- [ ] Test, mis muudab identiteeti/volitust ja kontrollib, et vana volitus ei ärka
- [ ] Test, et rakenduse roll ei saa `UPDATE`/`DELETE` (SQL-regressioon)

**D. Mahu- ja elutsükli kontroll**
- [ ] Kui palju ridu see tabel kasvab aastas? Millal arhiveeritakse? Kas arhiveerimise kandidaadipäring on indekseeritud?
- [ ] Kas uus päring suurendab kirjutuste hulka (nt "rida iga päringu kohta")? Kui jah, põhjenda ja piira

## 4. Migratsioonid

- Fail `YYYYMMDDHHMMSS-kirjeldus.sql` + `.xml` + `-rollback.sql`; ajatempel on päris kellaaeg
- Idempotentne: `IF NOT EXISTS`, `CREATE OR REPLACE VIEW`
- Indeksid suurele tabelile: `CREATE INDEX CONCURRENTLY` (eraldi changeset, `runInTransaction: false`)
- Rakendatud changeset'i ei muudeta. Konsolideeritud `init.sql` hoitakse sünkroonis
- Uus tabel: loo rolli õigused ainult `SELECT, INSERT`

## 5. Kui kahtled

Kui päring on aeglane ja sa ei oska seda kiirendada, ära peida seda read-mudeli taha ilma
mõõtmiseta. Kirjuta tulemus PR-i ja küsi ülevaatajalt. Aeglane päring on teadaolev defekt, mitte
"hiljem parandamise" asi.
