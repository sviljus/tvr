# 17 Hookid: kontrollid ja üleslaadimised käivitab masin, mitte mälu

Reegel, mida saab skriptiga kontrollida, **peab** olema hook. Tekstiline juhis jääb ainult nende asjade jaoks,
mida masin ei kontrolli. Agent unustab sammu; hook ei unusta.

## 1. Põhimõtted

1. **Hook kutsub samu käske mis CI** (`make test-fast`, `make ci`, `scripts/…`). Loogikat ei dubleerita.
2. **Fail-closed.** Puuduv skript, tühi väljund või ootamatu viga blokeerib tegevuse, mitte ei luba seda.
3. **Hook ei asenda CI-d.** Lokaalne hook on möödapääsetav (`--no-verify`, teine klient). Autoriteet on CI ja
   harukaitse ([16 §3](16-uus-projekt.md)). Hook annab kiire tagasiside ja välistab vead enne push'i.
4. **Hooki ei nõrgendata ega eemaldata ülesande käigus.** Agent ei muuda `.claude/settings.json` ega `.githooks/`
   ilma kasutaja selge loata; samamoodi ei muuda autor review-agendi juhist ([06 §3a](06-review-ja-valmis.md)).
5. **Hook ütleb, miks blokeeris ja mida teha.** Veateade nimetab reegli (nt "05 §5") ja järgmise sammu.
6. Hook on kiire: `PreToolUse` alla 1 s; aeglane kontroll (testid) kuulub `PostToolUse`, `pre-commit` või
   `pre-push` hooki.

## 1a. Mida näitavad olemasolevad projektid (ljvis-2, efti-gate-ee)

Vaatlus 2026-10-28; mustrid, mida see juhis tahab asendada:

| Leid | Probleem | Lahendus siin |
|---|---|---|
| Projektidel pole oma hooke. Üks kasutaja globaalne `PreToolUse(Bash)` hook (`~/.claude/hooks/block-ai-attribution.sh`) kontrollib commit'i ja PR-i teksti | Kaitse kehtib ainult ühe inimese masinas, uus kaastööline ei saa seda | Projekti versioon `scripts/hooks/` all, mõlemad kehtivad (§2.1 rida "commit/PR tekst") |
| `.claude/settings.local.json` lubab laiad mustrid (`git push *`, `git commit *`, `python3 *`, `docker compose *`) ja kasvab sadade ühekordsete käskudega | Luba ei kaitse midagi; ainus kaitse on agendi mälu | Lühike lubatud-nimekiri + `PreToolUse` keelud (§2.1). Ühekordseid käske ei lisata |
| Korduv töö on **skill**'is, mis kirjeldab käsud sammudena (`sync-gl-mr`, `uuenda-gitlabi`) | Kaks koopiat (`.claude/`, `.devin/`) on lahku läinud: üks nõuab push'i eel kinnitust, teine ütleb "ära küsi" | Sammud on skriptis, skill või hook kutsub skripti ([18](18-skriptid.md)). Üks tõde, testitud |
| Confluence'i uuendus on projektipõhine skript (425 rida, kõvakodeeritud juurleht, eesliide) | Iga projekt kopeerib ja muudab | Parameetriseeritud `scripts/confluence_publish.py` ([18](18-skriptid.md)) |

## 2. Mis hook kuhu kuulub

### 2.1 Claude Code hookid (`.claude/settings.json`, skriptid `scripts/hooks/`)

| Sündmus | Sobitaja | Kontroll | Reegel |
|---|---|---|---|
| `PreToolUse` | Bash | blokeeri `git push` harusse `dev`/`main`/`release/*`, `--force` (v.a. `--force-with-lease` oma harul), `--no-verify`, `git reset --hard`, `git clean -fd`, `docker compose down -v`, `gh pr merge`, auto-merge | [05 §5](05-git-commit-pr.md), AGENTS.md |
| `PreToolUse` | Bash | blokeeri `git add -A` ja `git add .` | [04 §1](04-turvalisus.md) |
| `PreToolUse` | Bash | `git commit`, `gh pr create/edit/comment`, `git tag`: keela AI-omistuse read ("Co-Authored-By: Claude", "Generated with …", tööriistade nimed). Näide: kasutaja `block-ai-attribution.sh` | kasutaja alaline reegel |
| `PreToolUse` | Bash `scripts/gh_gl_sync.py … --execute`, `scripts/confluence_publish.py … --publish` | luba ainult siis, kui kasutaja on selle ülesande jaoks sünkroonimise või avaldamise palunud (kuivjooks on alati lubatud) | [05 §5](05-git-commit-pr.md), [18](18-skriptid.md) |
| `PreToolUse` | Bash `git push`, `gh pr create` | nõua marker `ci-ok` praeguse HEAD kohta (§3) | [05 §5](05-git-commit-pr.md), [09 §3.3](09-testimine.md) |
| `PreToolUse` | Bash `gh pr ready` | nõua marker `review-approved` praeguse HEAD kohta; dokumendi-PR erand ([06](06-review-ja-valmis.md)) | [06 §3a](06-review-ja-valmis.md) |
| `PreToolUse` | Read, Edit, Write, Bash | blokeeri `.env`, `*.p12`, `*.pem` (privaat), `id_*`, `credentials*` | [04 §1](04-turvalisus.md) |
| `PreToolUse` | Edit, Write | blokeeri juba rakendatud Liquibase changeset'i muutmine | AGENTS.md |
| `PostToolUse` | Edit, Write | käivita muudetud failiga seotud test (`make test T=…`) ja anna tulemus agendile | [09 §3](09-testimine.md) |
| `PreCompact` | | tuleta meelde: uuenda `wip/` logi (haru, commit, järgmine samm) | [12 §1a](12-toologi.md) |
| `SessionStart` | | prindi aktiivse `wip/` logi tee; "loe logi esimesena" | [12 §1a](12-toologi.md) |
| `Stop` | | hoiata, kui `git status` on must või `wip/` logi on vanem kui viimane commit | [12 §1](12-toologi.md) |

### 2.2 Git hookid (`.githooks/`, `git config core.hooksPath .githooks`)

| Hook | Kontroll |
|---|---|
| `pre-commit` | `make test-fast`; saladuste skanner (`gitleaks`) lavastatud muudatusel ([04 §1](04-turvalisus.md)) |
| `commit-msg` | Conventional Commits, eesti keel, reapikkus ([05](05-git-commit-pr.md), [07](07-keeled.md)) |
| `pre-push` | keela push kaitstud harusse; nõua marker `ci-ok` praeguse HEAD kohta |

Git hookid kehtivad ka inimesele ja teisele agendile, Claude Code hookid ainult Claude Code'ile. Seepärast on
mõlemad vaja: git hook katab lubamatu push'i sõltumata kliendist, Claude hook katab agendi käitumise (lugemine,
muutmine, `gh` käsud), mida git ei näe.

### 2.3 CI (autoriteet)

CI kordab iga hooki kontrolli serveris ([16 §3](16-uus-projekt.md)): testid, saladuste skaneerimine, päringukontroll.
Hook, mida CI ei kordaks, on soovituslik; CI kontroll, mida hook ei kordaks, on lubatud.

## 3. Markerid

Hook ei saa teada, kas `make ci` jooksis, kui see pole kuhugi kirja pandud. Seepärast:

- `make ci` kirjutab eduka lõpu korral faili `.git/huxley/ci-ok` sisuga `HEAD`-i commit'i hash ja `git diff HEAD`
  kontrollsumma. Ebaõnnestunud käivitus kustutab faili.
- `scripts/review-kinnita.sh <hash>` kirjutab `.git/huxley/review-approved`. Seda käivitab **orkestreerija või
  inimene** pärast seda, kui review-agent andis `VERDICT: APPROVED` ([06 §3a](06-review-ja-valmis.md)).
  Autor-agent ei käivita seda.
- Marker kehtib ainult sama HEAD-i ja puhta töökausta kohta. Uus commit või muudatus muudab markeri kehtetuks.
- Marker on **tõend ja meeldetuletus, mitte turvapiire**: agent saab faili kirjutada. Päris värav on inimese
  PR-review ja harukaitse ([06 §3a](06-review-ja-valmis.md) viimane lõik).

## 4. Hookide enda kvaliteet

Hook on kood: kehtivad [08](08-koodistandardid.md) ja [09](09-testimine.md).

- Iga hooki skriptil on test: lubatud käsk läheb läbi, iga keelatud käsk blokeeritakse, tühi või vigane sisend
  blokeeritakse (fail-closed).
- Skript loeb sisendi stdin'ist (JSON), tagastab exit-koodi 2 blokeerimisel ja kirjutab põhjuse stderr'i.
- Hookide muudatus on eraldi PR; PR-i kirjeldus märgib, millist reeglit hook jõustab.
- Kui sama viga korratakse teist korda, lisa selle jaoks hook, mitte ainult tekstiline reegel.

## 5. Paigaldus

- `.claude/settings.json` on repos (jagatud); isiklikud eelistused lähevad `.claude/settings.local.json`-i
  (`.gitignore`).
- `make hooks-install` seab `core.hooksPath` ja kontrollib, et skriptid on käivitatavad. `make test-fast`
  kontrollib, et `.claude/settings.json` viitab ainult olemasolevatele skriptidele.
- Uues projektis tehakse see esimesel päeval ([16 §5](16-uus-projekt.md)).
- Kui hook blokeerib käsu, vaata `git status` ja haru enne kordamist ([05 §4](05-git-commit-pr.md)).
- AI-omistuse hook kontrollib kogu `Bash`-käsu teksti. Dokumendi lause, milles on AI-toote nimi, blokeeritakse ka siis,
  kui see ei ole commit'i sõnum. Kirjuta selline dokument Edit/Write tööriistaga, mitte `cat <<EOF`-iga.
