# Testitav muudatuse kirjeldus: <ülesande nimi>

Haru: <haru> · Commit: <hash> · Kirjutaja: <agent/inimene> · Kuupäev: YYYY-MM-DD

Seda kirjeldust kasutab testide kirjutaja (ka odavam mudel, **mitte autor**) **ainsa allikana**. Asukoht: töö ajal töölogi lõik, PR-is PR-i kirjelduse lõik "Testitav kirjeldus". Kirjuta nii, et testide kirjutamiseks
ei peaks koodi ära arvama ega vestlust lugema. Üks tähendus, ei sünonüüme, ei "jne".

## 1. Mis muutus (1-3 lauset)
<käitumise muutus kasutaja või kutsuja vaatenurgast>

## 2. Funktsioonid ja lõpp-punktid
| # | Nimi / marsruut | Fail | Uus või muudetud | Mida teeb (üks lause) |
|---|---|---|---|---|
| 1 | | | | |

## 3. Testitavad juhtumid (iga funktsiooni kohta)
Funktsioon 1: `<nimi>`
| Juhtum | Sisend (täpne väärtus) | Oodatud väljund või tegevus (täpne väärtus, staatus, kuju) |
|---|---|---|
| Õnnestumine | | |
| Vigane sisend | | |
| Tühi / null / piirväärtus | | |
| Õigused (õiguseta, vale roll) | | |
| Korduv kutse (idempotentsus) | | |
| Samaaegsus (kaks kirjutust samale id-le) | | |
| Fail-closed (tühi token, ootamatu vastuse kuju) | | |
| Jama sisend (vale tüüp, süstimisstring, liiga pikk, emoji, prügi) | | |
Juhtum, mis ei ole asjakohane: kirjuta "Ei kehti" ja põhjus. Lisa vajadusel rida "Äärejuht" projekti-spetsiifilise juhtumi jaoks.

## 3a. Põhivood (kasutajale nähtav funktsioon, Playwright)
| Voog | Happy path | Corner case'id | Jama sisend | Ekraanipilt (sama stsenaarium) |
|---|---|---|---|---|
| | | | | |
Voo-katvus peab olema 100 %: igal real on kõik kolm testiliiki.

## 4. Andmed ja seis
Sünteetilised andmed, seemned ja eeltingimused (fail või käsk). Mida test peab ise looma.

## 5. Mida EI testita ja miks
(nt genereeritud kood, välisteenuse sisemus)

## 6. Kuidas käivitada
Käsk(ud): `make test T=...`; oodatud tulemus (testide arv, katvus).

## 7. Valmis-kriteerium
- [ ] iga rida §3 tabelites on test
- [ ] katvus ≥ 90 % (rida ja haru), uuel ja muudetud koodil ≥ 90 %
- [ ] `make test-fast` ja `make ci` rohelised
