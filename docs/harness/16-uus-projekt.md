# 16 Uus projekt: käivitus ja CI

Kasuta seda nimekirja **iga uue projekti alguses**. Eesmärk: **CI on alati olemas, töötab automaatselt ja seda jälgitakse
iga PR-i järel.** Projekt, kus CI puudub või ei jookse, ei ole valmis esimeseks koodiks.

## 1. Mida kopeerida

| Fail või kaust | Otstarve |
|---|---|
| `AGENTS.md`, `CLAUDE.md` (`@AGENTS.md`) | sisenemispunkt agentidele |
| `docs/harness/` | kõik peatükid (01-16) ja `review-agendi-juhis.md` |
| `.github/pull_request_template.md` | PR-i mall |
| `.github/workflows/ci.yml` | **CI: jookseb automaatselt, kutsub `make ci`** |
| `Makefile`, `scripts/` | `make test`, `test-fast`, `ci`, `pw-watch`, `pw-ui`, `stack-down`; `lib.sh`, `suites.sh`, kontrollskriptid |
| `wip/README.md`, `wip/_mall.md`, `wip/_megaplan-mall.md`, `wip/_testitav-kirjeldus.md` | töölogi ja mallid |
| `.gitignore` | rida `wip/*` ja erandid mallidele |

## 2. Mida kohandada

- AGENTS.md "Projekti kokkuvõte" ja stack; `docs/architecture/technology_overview.md` ([11](11-versioonimine.md)).
- **Keel** ([07](07-keeled.md)) ja **sidecar'i vaikekeel** ([02](02-sidecar.md)): kinnita kasutajaga.
- **Alus-haru** (`main` või `dev`) failides `ci.yml` (`pull_request.branches`, `push.branches`) ja 05; `BASE` lähtub PR-i alusest.
- `scripts/suites.sh`: lisa projekti komplektid (frontend, DSL, SQL, sidecar'id); `docker-compose.ci.yml` ja `http-tests` ([10 §7](10-testide-kirjutamine.md)).

## 3. CI: kohustuslik ja tõendatud

1. **`ci.yml` kutsub `make ci`.** Ära kopeeri teststeppe töövoogu: lisa need `scripts/`-i, et lokaalne ja CI jooks oleksid identsed.
2. **Tõend esimese PR-iga.** Esimene PR peab näitama **vähemalt ühte kontrolli, mis jookseb ja on roheline**
   (`get_status`: `checks.passing ≥ 1`). **0 kontrolli = CI ei tööta: peatu ja paranda enne järgmist PR-i**
   ([05 §6a](05-git-commit-pr.md)).
3. **CI jookseb automaatselt** PR-idel ja alus-haru push'idel. Käsitsi käivitamine (`workflow_dispatch`) on lisa, mitte asendus.
4. **GitHubi seaded (teeb inimene, agent ei muuda seadeid):**
   - peaharu kaitse: PR on kohustuslik, **nõutud kontroll `make ci`** peab olema roheline, force-push keelatud;
   - Actions lubatud ainult vajalikele toimingutele; töövoo vaikeõigused `contents: read`;
   - kontrolli seadeid: `gh api repos/{owner}/{repo}/branches/main/protection`.
5. **CI toimingud ja sõltuvused on kinnitatud** (commit'i SHA, versioon) ([04 §5](04-turvalisus.md)).
6. **Punane CI ei jää seisma.** Kuni see on punane, ei merge'ita ega alustata uut PR-i samal harul.

## 4. Agent jälgib CI-d alati

Iga PR-i järel, **automaatselt ja ilma küsimata** ([05 §6a](05-git-commit-pr.md)):
1. seo PR sessiooniga (`get_status`, vajadusel `bind_pr`);
2. lülita sisse auto-fix (`set_monitor`, `auto_fix: true`, `address_comments: true`);
3. ära polli; sündmuse korral paranda, `make ci` roheliseks, push'i;
4. merge ja auto-merge ainult kasutaja loal.

**Kui auto-fix tööriista pole** (teine keskkond): pärast push'i **üks blokeeriv käsk**
`gh run watch "$(gh run list --branch <haru> --limit 1 --json databaseId -q '.[0].databaseId')" --exit-status`
(mitte polli-tsükkel); ebaõnnestumisel loe `gh run view <id> --log-failed`, paranda, `make ci` roheliseks, push'i ja korda.
Kirjuta PR-i, et automaatset jälgimist ei olnud.

## 5. Esimese päeva kontrollnimekiri

- [ ] Failid §1 on kopeeritud, §2 kohandatud
- [ ] `make test-fast` ja `make ci` jooksevad lokaalselt (dokumendikontroll on esimene samm)
- [ ] `ci.yml` on repos ja jookseb: esimese PR-i kontroll on roheline (§3 p2)
- [ ] Harukaitse ja nõutud kontroll seadistatud (inimene)
- [ ] Auto-fix sisse lülitatud esimesel PR-il; tööriist töötab või §4 asendus on valitud
- [ ] Hookid paigaldatud (`make hooks-install`, `.claude/settings.json`) ja nende testid rohelised ([17](17-hookid.md))
- [ ] AGENTS.md "Käsud" vastavad tegelikele käskudele
- [ ] Töölogi (`wip/`) ja `.gitignore` on paigas

## 6. Avatud kohustused (kehtivad esimesest koodi-PR-ist)

Need on kirjas peatükkides ja **esimene PR, mis toob vastava koodi, täidab need**:
- **Katvus:** tööriist, 90 % lävi, `diff-cover` samm; puuduv raport ebaõnnestub ([09 §2](09-testimine.md)). Pythoni jaoks on olemas: `.coveragerc`, `requirements-dev.txt`, `scripts/run-python-tests.sh`, `.venv`-i loomine failis `scripts/lib.sh`; muu keel lisab oma tööriista samamoodi.
- **Testi olemasolu kontroll** marsruutidele ja päringutele (`check-test-presence.py`) ([09 §2](09-testimine.md)).
- **Tokenid:** `token-init`, käivitusvalvurid, mandaadi tabel ([04 §3a-3b](04-turvalisus.md)).
- **CSS-eelarve:** baasjoon `frontend/css-budget.json` (`--update`) ([15 §6](15-kasutajaliides.md)).
- **Resqli päise ja SQL-i vastavuse kontroll** ([03](03-andmebaas-append-only.md)).
- **Kasutusjuhend:** `docs/book.toml`, `docs/SUMMARY.md`, `mdbook` kinnitatud versiooniga CI-s ja `mdbook build docs` samm ([14 §10](14-dokumentatsioon.md)).
- **Joonised:** kui Confluence või Jira on kasutusel, `scripts/render-diagrams.sh` ja renderdussamm CI-s; pildid, mitte Mermaid-kood ([14 §11](14-dokumentatsioon.md)).
- **Põhivoogude loend ja voo-katvus:** kasutajale nähtavate voogude loend ja kontroll, et igal voolul on happy path, corner case'id ja jama sisendi Playwright test ([10 §4](10-testide-kirjutamine.md)).
- **Playwright:** `playwright.config.ts` toetab `PW_SLOWMO` ([10 §7](10-testide-kirjutamine.md)).

## 7. Hoolda

Kui harness'i kopeeritakse uude projekti ja midagi selles ei sobi, **paranda harness esmalt siin** ([12 §4](12-toologi.md)
lõpuülevaatus) ja kopeeri uuesti, et projektid ei lahkneks.

## 8. Käivitusskript `scripts/uus_projekt.py`

Skript küsib samm-sammult (üks ekraan sammu kohta, nooleklahvid valikutes): projekti nimi, töörepo (GitHub, GitLab, muu git),
kasutaja konto või mujal, lisa sünkimiskohad, kohalik kaust. Seejärel kirjutab `.minu_teadmised` ja hoiab tokenid eraldi hoidlas.
Küsimusteta: `--vaikimisi --nimi NIMI [--kaust TEE] [--klooni] [--harness] [--claude]`. Kontroll: `--kontrolli KAUST`.
Ligipääsud: `ligipaas kontrolli` ja `ligipaas run` (§8.2). Kasutajaliidese kirjeldus: kasutusjuhend
`docs/user-guide/01-uus-projekt.md`, `02-repod-ja-harness.md` ja `03-ligipaasud.md` (ainult Huxley repos).

| Etapp | Mida skript teeb | Peatükk |
|---|---|---|
| 1-2 | metaandmed `.minu_teadmised`, tokenihoidla, küsimused ja efektid | §8 |
| 3 | repod ja harness'i kopeerimine | §8.1 |
| 4 | ligipääsu kontroll, `ligipaas run`, seadistuse lõpus agendi käivitus | §8.2, §8.3 |
| 5 | AGENTS.md plokk kirjeldab agendile token-käske (`--kaust` osutab metaandmete kaustale) | §8.1 |

Käsk `ligipaas run` ei asu kopeeritud harness'is (`scripts/uus_projekt*` ei kopeerita). AGENTS.md plokis on seetõttu kohatäide
`<huxley>`: Huxley repo asukoht on kasutaja masinas ja seda faili ei kirjutata plokki (fail läheb võib-olla git'i).

### 8.1 Repod ja harness uues projektis

Pärast metaandmete kirjutamist pakub skript kaks sammu; kumbki näitab enne plaani ja küsib kinnitust
(`--vaikimisi` puhul lipud `--klooni` ja `--harness`):

1. **Repod:** `git clone` ilma hookideta (`core.hooksPath=/dev/null`, `protocol.ext.allow=never`), ilma parooliküsimiseta;
   lisakohad lähevad sama kloonimise remote'ideks; repota projektil `git init`. URL-is pole kunagi mandaati.
2. **Harness töörepo kausta** (esimese repo alamkaust; metaandmete fail jääb sellest ühe taseme võrra kõrgemale):
   kopeeritakse ainult nimekirja failid (`harness.FILES`, `harness.DIRS`), **olemasolevat ei kirjutata kunagi üle**.
   Erinev olemasolev fail jääb alles ja satub faili `docs/harness/KOHANDUSED.md` (erandid ei nõrgenda turva-, review- ega testireegleid).

| Fail | Kui puudub | Kui on olemas |
|---|---|---|
| `AGENTS.md` | kopeeritakse, lõppu hallatav ligipääsude plokk | olemas: harness'i sisenemispunkt läheb faili `AGENTS.harness.md`; `AGENTS.md` lõppu lisatakse ainult plokk markeritega `HUXLEY:BEGIN/END`; esmalt varukoopia `AGENTS.md.huxley-bak` |
| `.gitignore` | kopeeritakse | puuduvad read lisatakse lõppu |
| `.env.local` | **ei looda** | sisu jääb puutumata; skript võib kirjutada **ainult lõppu** ühe markerploki (`HUXLEY_PROJECT`, `HUXLEY_METADATA`; ei mingit saladust); sisu ei trükita; hoiatus, kui fail pole `.gitignore`'is; kehtib nii töörepo kui ka projekti kausta (üks tase kõrgemal) `.env.local`'ile |
| muud failid | kopeeritakse | jäävad alles, loetakse `KOHANDUSED.md`-sse |

`--kontrolli KAUST` hoiatab, kui töörepos puudub `AGENTS.md` või ligipääsude plokk. Tokeneid ei kopeerita ega kirjutata
mitte kuhugi peale tokenihoidla.

### 8.2 Ligipääsud: `ligipaas kontrolli` ja `ligipaas run`

```mermaid
flowchart LR
  C[uus_projekt.py ligipaas ...] --> P[check_project: metaandmed, git, tokenifaili õigused]
  P -->|viga| X[keeldu]
  P --> K[kontrolli: 1 GET, https, 10 s, ei järgi ümbersuunamist]
  P --> R[run: token env ainult alamprotsessile, väljund maskeeritud]
```

| Käsk | Mida teeb |
|---|---|
| `uus_projekt.py ligipaas kontrolli [NIMI] [--kaust K] [--luba-kohalik]` (ilma `--kaust`-ita otsitakse `.minu_teadmised` jooksvast ja ülemistest kaustadest) | Üks lugemispäring iga ligipääsu kohta: github `GET /user`, gitlab `GET /api/v4/user`, jira `GET /rest/api/2/myself`, confluence `GET /rest/api/user/current`. Päis: gitlab `PRIVATE-TOKEN`, ülejäänud `Authorization: Bearer` (isiklik ligipääsutoken; Basic-autentimist ei toeta, sest metaandmetes puudub kasutaja). |
| `uus_projekt.py ligipaas run NIMI [--kaust K] -- KÄSK ...` | Käivitab käsu ilma shell'ita. Keskkonda lisatakse ainult selle ligipääsu muutujad (github `GH_TOKEN` ja `GITHUB_TOKEN`, gitlab `GITLAB_TOKEN`, jira `JIRA_TOKEN`, confluence `CONFLUENCE_TOKEN`); teiste ligipääsude muutujad eemaldatakse. Stdout ja stderr maskeeritakse (`***`). Väljumiskood on käsu oma (127 = käsku pole, 126 = ei saa käivitada). |

Reeglid (fail-closed, 04 §3):
- Enne kumbagi käsku jookseb `--kontrolli` loogika: iga viga (puuduv metaandmete fail, jälgitav või ignoreerimata `.minu_teadmised`, tokenifaili õigused ≠ 0600, kausta õigused ≠ 0700) keelab käsu.
- Ainult `https://`. Hostid `localhost`, `*.localhost` ja IP-aadressid, mis pole globaalselt marsruutitavad (loopback, privaat, link-local, CGNAT, määramata; ka lühikujud `127.1`, `2130706433`, `0x7f.0.0.1` ja `::ffff:127.0.0.1`), keelatakse, kui puudub lipp `--luba-kohalik`. DNS-nimesid ei lahendata (sisevõrgu GitLab-hostid on privaatsed ja lahendamine annaks võidujooksu). Keskkonna proksit (`HTTP_PROXY`) ei kasutata.
- Ümbersuunamist ei järgita: 3xx on viga, token ei lähe teisele hostile. Ajalõpp 10 s.
- Token ei ole kunagi argv-s, erandis ega logis. `run` maskeerib väljundis tokeni täpse väärtuse (kaitse juhusliku lekke vastu). `run` **ei ole liivakast**: käsk saab tokeni ja võib selle edastada; agent kasutab tokenit ainult käsuga `ligipaas run`, ja käivitatavad käsud peavad olema usaldatud. Käsk ei päri muutujaid, mille nimes on `TOKEN`, `SECRET`, `PASSWORD` või `API_KEY`, ega muutujaid `GH_HOST`, `GITLAB_HOST`, `GIT_ASKPASS`, `SSH_ASKPASS`. Väljund puhverdatakse, stdin on suletud (pikaajalised ja interaktiivsed käsud ei sobi).
- Kasutusjuhend: `docs/user-guide/03-ligipaasud.md` (tavatekst, sest `docs/harness/` kopeeritakse ilma kasutusjuhendita).

### 8.3 Seadistuse lõpp: ligipääsu kontroll ja `claude`

- Interaktiivselt: kui seadistuses sisestati uus token, pakub skript ligipääsu kontrolli (§8.2 loogika, ainult uued tokenid). Ebaõnnestumine on hoiatus, väljumiskood ei muutu.
- Käsk `claude`: interaktiivselt küsimus (vaikimisi "jah"), küsimusteta režiimis lipp `--claude` (vajab `--vaikimisi`). Skript otsib `claude` enne kausta vahetamist `PATH`-ist, teeb tee absoluutseks ja käivitab `os.execv(tee, ["claude"])` töörepo kaustas (puudumisel projekti kaustas) pärast lõpuefekte ja ainult väljumiskoodiga 0. Nii ei saa suhteline `PATH`-i kirje (`.`) käivitada projekti kaustas olevat teist `claude` faili. Töörepo kaust võetakse metaandmete alamkaustast; sümbolviidet järgitakse. Kui `claude` puudub `PATH`-ist, trükib skript käsu. Tokeneid `claude` keskkonda ei lisata.
