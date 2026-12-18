# 19 Jira: EPIC ja taskid, mida LLM saab üksi täita

Jira task on **töökäsk**. Teostaja on sageli LLM-agent, kellel pole vestluse ajalugu ega ligipääsu inimeste peadele.
Task peab seetõttu sisaldama kogu info, mida töö vajab, ja viiteid, kust kontekst leiab. Mall:
[jira-task-mall.md](jira-task-mall.md). Agent kasutab seda skillina `jira-taskid` (`.claude/skills/jira-taskid/SKILL.md`), mis kutsub skripti `scripts/jira_taskid.py`.

## 1. Hierarhia: EPIC ja selle all konkreetsed taskid

```mermaid
flowchart TD
  E[EPIC: eesmärk, miks, EPIC-i AC-d] --> T1[Task 1: teostusjuhis, task-i AC-d, DoD]
  E --> T2[Task 2: teostusjuhis, task-i AC-d, DoD]
  T1 --> P1[PR + commit-id + CI = tõend]
  T2 --> P2[PR + commit-id + CI = tõend]
  P1 --> C[EPIC-i AC suletakse]
  P2 --> C
```

1. **Iga töö alustab EPIC-ist.** Taskid ilma EPIC-ita ei ole lubatud.
2. **EPIC ei sisalda teostust.** EPIC kirjeldab eesmärki, põhjust (miks), ulatust, ulatusest väljajäävat ja **EPIC-i AC-sid**.
3. **Taskid on EPIC-i all ja konkreetsed.** Üks task = üks eesmärk = üks PR ([AGENTS.md](../../AGENTS.md) reegel 11).
4. **Iga EPIC-i AC-d katab vähemalt üks task**, ja iga task viitab AC-le (`Katab: AC-2`), mida ta täidab.
   AC, mida ükski task ei kata, on viga: lisa task enne töö algust.
5. **Sõltuvused on selged.** Task nimetab, millised taskid peavad enne valmis olema (`Blokeeritud: PRJ-12`).
6. **Suur task jagatakse.** Task, mis vajab rohkem kui ühte PR-i, tükeldatakse. Reegel: kui teostusjuhis ei mahu
   ühele ekraanile või puudutab rohkem kui ühte komponenti ([01](01-komponendid.md)), tükelda.

## 2. Tõenduspõhine sulgemine (EPIC-i AC)

**AC läheb kinni ainult kinnitatud tõendiga.** Sõna "tehtud" ei ole tõend.

Tõend koosneb alati kõigist neljast osast:

| Osa | Nõue |
|---|---|
| Commit | Täis SHA (või link), mis tegi muudatuse; commit-sõnum viitab taskile (`PRJ-123`) |
| PR | Link PR-ile, mis sisaldab selle commit'i; PR on `merged` või vähemalt `APPROVED` ([06](06-review-ja-valmis.md)) |
| CI | Link rohelisele CI jooksule sellel commit'il ([05 §6a](05-git-commit-pr.md)) |
| Kontroll | Käsk ja tulemus või testi nimi, mis tõestab selle AC (nt `make test T=tests/foo.http` -> 5 passed); UI puhul Playwrighti jooksu tõend |

Reeglid:

1. **Tõend on taski all, AC sulgub tõendist.** Teostaja lisab taskile "Tõendi" lõigu (mall). EPIC-i AC märgitakse
   täidetuks alles siis, kui kõik teda katvad taskid on tõendiga.
2. **Tõendi kontrollib teine osapool.** Review-agent või inimene kontrollib, et commit on tõesti PR-is, CI on roheline ja
   kontroll tõestab just seda AC-d ([06 §3a](06-review-ja-valmis.md)). Teostaja ei sulge omaenda AC-d.
3. **Tõend peab olema tuvastatav.** Viide, mida ei saa avada (kustutatud haru, privaatne link), ei lähe arvesse.
4. **Osaline täitmine ei sulge midagi.** Pooleldi täidetud AC jääb lahtiseks; lisa uus task jääkosa jaoks.
5. **Tõendita sulgemine on viga.** Kui leiad AC, mis on suletud ilma neljaosalise tõendita, ava see uuesti ja kirjuta märkus.
6. **EPIC suletakse**, kui kõik tema AC-d on tõendiga ja kõik taskid on valmis ([06 §5](06-review-ja-valmis.md)).
7. Tõendi osa "Commit" ja "PR" täidab teostaja **pärast PR-i loomist**; Jira staatus "Done" nõuab täidetud tõendit.

## 3. Mida task peab sisaldama (LLM-i vaates)

LLM teostab ainult selle, mis on taskis ja viidetes. Kõik, mis on "kõigile teada", puudub tema jaoks.

| Lõik | Sisu | Miks |
|---|---|---|
| Kokkuvõte | Üks lause käskivas kõneviisis: mida ja kus | Üheselt arusaadav pealkiri |
| Kontekst | 2-5 lauset: miks see on vaja; viide EPIC-ile | Ilma põhjuseta teeb LLM valesti kompromissid |
| Confluence'i viited | Lingid lehtedele (nõue, ADR, disain, API leping), iga lingi juures **üks lause, mida sealt lugeda** | Kontekst, eeldused, otsused |
| Eeldused | Mis peab enne olema tõsi (taskid, andmed, õigused, keskkond) ja kuidas seda kontrollida | Teostaja ei hakka tööle tühjalt |
| Ulatus ja mitte-ulatus | Mida teha ja mida **ei** tee | Hoiab ära kõrvalrefaktorid ([AGENTS.md](../../AGENTS.md) reegel 11) |
| Teostusjuhis | Failid ja kaustad, komponendi redeli valik ([01](01-komponendid.md)), liidesed, päringud, nimed, näidissisend ja -väljund | Teostaja ei pea ära arvama |
| Piirangud | Append-only, fail-closed, turvalisus, versioonid ([03](03-andmebaas-append-only.md), [04](04-turvalisus.md), [11](11-versioonimine.md)) | Repo reeglid kehtivad ka taskis |
| AC-d | Nummerdatud, testitavad, binaarsed (täidetud või mitte) | Mõõdetav valmisolek |
| DoD | Viide [06 §5](06-review-ja-valmis.md) + taski eripunktid | Ühtne valmisoleku määratlus |
| Testimine | Mida testida, millise käsuga ([09](09-testimine.md), [10 §8](10-testide-kirjutamine.md)) | Teine, odavam mudel saab üheselt aru |
| Tõend | Tühi mall, täidetakse pärast PR-i (§2) | Sulgemine vajab tõendit |
| Avatud küsimused | Mida teostaja peab enne alustamist küsima (või `Puuduvad`) | Küsimus enne koodi, mitte pärast |

## 4. Kirjutamisreeglid LLM-i jaoks

1. **Iseseisev tekst.** Task loetakse ilma vestluseta. Ära kirjuta "nagu arutasime" ega "vt eelmine task".
2. **Absoluutsed viited.** Failid repo juurest (`docs/harness/19-jira-taskid.md`), lehed linkidega, taskid võtmega (`PRJ-12`).
   Ei "ülal", "allpool", "see leht".
3. **Üks mõiste = üks termin** ([07](07-keeled.md)). Lühikesed käsulaused, aktiiv, eeltingimus enne toimingut.
4. **AC on testitav lause**, mis algab kontrollitava väitega: "Kui X, siis Y". Keelatud sõnad: "sobiv", "kiire",
   "korralik", "vajadusel", "jne".
5. **Näited sisse.** Iga AC juures vähemalt üks konkreetne sisend ja oodatav väljund; vähemalt üks negatiivne juhtum.
6. **Ei saladusi ega päris isikuandmeid** taskis ega Confluence'i viites ([04](04-turvalisus.md)). Kasuta fikstuuri nimesid.
7. **Confluence on kontekst, Jira on käsk.** Käsu jaoks vajalik info kopeeritakse taskisse; Confluence'i link annab
   tausta ja otsuse põhjenduse. Kui lehe sisu muutub, task viitab versioonile või kuupäevale.
8. **Fail-closed taskis:** kui kohustuslik lõik puudub, on task `Not Ready` ja teostaja ei alusta, vaid küsib.
9. **Joonised:** Jirasse lähevad renderdatud pildid, mitte Mermaid-kood ([14 §11](14-dokumentatsioon.md)).

## 5. Töövoog

1. **Koosta EPIC.** Eesmärk, miks, ulatus, EPIC-i AC-d, Confluence'i viited. Kasuta EPIC-i malli.
2. **Jaga taskideks.** Kata iga AC vähemalt ühe taskiga; kontrolli sõltuvused ja järjekord.
3. **Täida iga task mallist** (§3). Iga task viitab AC-le ja EPIC-ile.
4. **Enne teostust:** kontrollnimekiri (§6). Puudu = ei alusta.
5. **Teostus:** haru nimi sisaldab võtit (`feature/PRJ-123-lühiselgitus`), commit-sõnum viitab taskile
   ([05](05-git-commit-pr.md)), PR kirjeldus viitab taskile ja AC-dele.
6. **Pärast PR-i:** täida taski "Tõend" (commit, PR, CI, kontroll). Review-agent kontrollib tõendi (§2.2).
7. **EPIC-i AC sulgemine** ainult tõendist (§2). EPIC sulgub, kui kõik AC-d on suletud.
8. Jira kirjutamine (task loomine, staatuse muutmine) on väljapoole kirjutav tegevus: agent teeb seda ainult siis, kui
   kasutaja on selle ülesande jaoks Jira muutmise lubanud, ja kuivjooksus näitab enne sisu ([04](04-turvalisus.md), [18](18-skriptid.md)).
   Token tuleb keskkonnamuutujast, mitte käsurealt.

## 6. Kontrollnimekiri enne taski väljastamist

Skript `scripts/jira_taskid.py lint <spec.json>` kontrollib suurema osa sellest nimekirjast masinaga (näide:
[jira-spec-naide.json](jira-spec-naide.json)); `create` loob EPIC-i ja taskid alles pärast rohelist kontrolli;
`evidence` kontrollib §2 tõendi. Register ja lipud: [18](18-skriptid.md). Skript ei sulge AC-sid ega muuda staatust.

- [ ] Task on EPIC-i all ja viitab AC-le, mida ta täidab (`Katab: AC-n`)
- [ ] Kokkuvõte on käsk; üks task = üks eesmärk = üks PR
- [ ] Kontekst ütleb, **miks**; Confluence'i lingid olemas, iga juures üks lause, mida sealt lugeda
- [ ] Eeldused loetletud, kontrollitavad; sõltuvused nimetatud võtmega
- [ ] Ulatus ja mitte-ulatus kirjas
- [ ] Teostusjuhis nimetab failid, liidesed, nimed, näidissisendi ja -väljundi
- [ ] Iga AC on testitav, binaarne, näitega; vähemalt üks negatiivne juhtum
- [ ] DoD viitab [06 §5](06-review-ja-valmis.md)-le; eripunktid lisatud
- [ ] Testimise käsk ja oodatav tulemus kirjas
- [ ] "Tõend" lõik on olemas (tühi mall)
- [ ] Puuduvaid lõike pole; avatud küsimused on kirjas või `Puuduvad`
- [ ] Taskis pole saladusi ega päris isikuandmeid

## 7. Tüüpvead

| Viga | Tagajärg | Paranda |
|---|---|---|
| "Tee login korda" | LLM arvab, mida see tähendab | Nimeta fail, käitumine, AC |
| Ainult Confluence'i link, teostusinfo puudub | LLM ei pääse lehele või tõlgendab valesti | Kopeeri vajalik taskisse |
| AC "töötab hästi" | Pole kontrollitav | "Kui sisend X, siis väljund Y" |
| EPIC sisaldab teostusjuhist | Taskid lähevad lahku | Teostus taskidesse, EPIC jääb eesmärgiks |
| AC suletud sõnaga "tehtud" | Vale valmisolek | Neljaosaline tõend (§2) |
| Üks task, mitu PR-i | Review ja tõend segunevad | Tükelda |
| Task ilma põhjuseta | Vale kompromiss teostuses | Lisa "miks" ja EPIC |
