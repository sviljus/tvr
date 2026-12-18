# 18 Korduvad tegevused on skriptid

Tegevus, mida tehakse kolmandat korda (või mis on mitme sammu käsujada), kirjutatakse **skriptiks**. Skill
või juhis, mis loetleb käsud sammudena, läheb lahku ja ei ole testitud. Skript on üks tõde; skill või
[hook](17-hookid.md) kutsub skripti.

## 1. Reeglid

1. **Muutujapõhine.** Kõik projektispetsiifiline on lipp või keskkonnamuutuja (`--branch`, `SYNC_BRANCH`,
   `CONFLUENCE_SPACE`). Ei kõvakodeeritud hoste, repo nimesid, lehe id-sid ega eesliiteid. Puuduv kohustuslik
   väärtus peatab käivituse.
2. **Kuivjooks on vaikimisi.** Väljapoole kirjutav samm (push, MR, avaldamine, kustutamine) vajab selget lippu
   (`--execute`, `--publish`, `--prune`). Ilma liputa skript ainult raporteerib. Fail-closed ([04](04-turvalisus.md)).
3. **Saladus ainult keskkonnast.** Token tuleb keskkonnamuutujast või saladuste hoidlast, mitte käsurealt
   ega logist ([04 §1](04-turvalisus.md)). Skript ei küsi ega prindi tokenit.
4. **Idempotentne** ja **ei hävita vaikimisi**: kaitstud haru force-push on keelatud, kustutamine on eraldi lipu taga.
5. **Testitud** ([09](09-testimine.md)): võrk ja käsud (`git`, `glab`, `pandoc`) on süstitavad, nii et testid
   ei puuduta välist süsteemi. Katvus ≥ 90 %.
6. **Märge registris** (§2) samas PR-is: mis, millal kasutada, kohustuslikud muutujad, kes tohib käivitada.
7. Skript ei asenda loa küsimist: `--execute` käivitab agent alles siis, kui kasutaja on push'i või
   avaldamise selles ülesandes lubanud ([05 §5](05-git-commit-pr.md)).
8. Kui märkad enda töös korduvat käsujada, lisa see töölogi lõpuülevaatuse kandidaatidesse ([12 §4](12-toologi.md))
   ja paku kasutajale skriptiks tegemist.

## 2. Register

| Skript | Mida teeb | Kohustuslikud muutujad | Kuivjooks |
|---|---|---|---|
| `scripts/gh_gl_sync.py` | Viib haru allikast (GitHub) sihtmärki (GitLab) fast-forward'iga, uuendab `sync/*` haru ja avab MR-i (või teatab olemasolevast). Eelnev sammude jada `sync-gl-mr` / `uuenda-gitlabi` skillides | `--target-remote`/`SYNC_TARGET_REMOTE` (vaikimisi `gitlab`), `glab auth login` tehtud inimese poolt. Valikulised: `--branch`, `--mr-target`, `--sync-branch`, `--gitlab-repo`, `--title`, `--no-mr` | jah, `--execute` kirjutab |
| `scripts/confluence_publish.py` | Avaldab mdBook-i `SUMMARY.md` järjekorras Confluence'i numbreeritud lehepuuna (pildid, Mermaid, lehelingid, eelmine/järgmine). Eelnev: ljvis-2 `publish-guide-to-confluence.py` | `--base`, `--space`, `--root-id`, `--title-prefix` (või `CONFLUENCE_*`), `CONFLUENCE_TOKEN`. Valikulised: `--docs-dir`, `--summary`, `--sections`, `--source-note`, `--no-mermaid`, `--force-images`, `--prune` | jah, `--publish` kirjutab |
| `scripts/jira_taskid.py` | Jira EPIC ja taskid LLM-i jaoks ([19](19-jira-taskid.md)): `lint` kontrollib JSON-speci (kontrollnimekiri 19 §6, võrguta), `create` loob EPIC-i ja taskid koos sõltuvuste lingiga (silt `jira-<spec-id>-<id>` teeb loomise idempotentseks), `evidence` kontrollib commit'i, PR-i ja CI ning trükib tõendi (või postitab taskile kommentaari) | `create --execute`: `--base`/`JIRA_BASE`, `--project`/`JIRA_PROJECT`, `JIRA_TOKEN` (+ valikuline `JIRA_EMAIL` Basic-autentimiseks). `evidence`: `--pr`, `--commit`, `--check`; postitamiseks `--task`, `--base`. Valikulised: `--epic-type`, `--task-type`, `--epic-link-field`, `--epic-name-field`, `--repo`. Näide: [jira-spec-naide.json](jira-spec-naide.json) | jah, `--execute` kirjutab; `lint` ei kirjuta kunagi |
| `scripts/pr_loo.py` | Kontrollib enne PR-i: pealkiri `tüüp(skoop): ...`, kirjeldus sisaldab `## Testitav kirjeldus`, haru ei ole kaitstud, töökaust puhas, HEAD on push'itud (kontrollitakse kohalikku jälgimisviidet: tee enne `git fetch`), pealkirjas ja kirjelduses pole AI-omistuse rida ([17 §2.1](17-hookid.md)); siis `gh pr create`. Ei push'i ise. Pärast seo PR sessiooniga ja lülita CI-jälgimine sisse ([05 §6a](05-git-commit-pr.md)) | `--title`, `--body-file`. Valikulised: `--base`/`PR_BASE` (main), `--protected`/`PR_PROTECTED`, `--remote`/`PR_REMOTE`; `gh auth login` tehtud inimese poolt | jah, `--execute` loob PR-i |
| `scripts/epr_dsl_check.py` | Kontrollib EPR mocki Ruuteri DSL-faile: `declaration` (kirjeldus, issue-viide või `Issue: tehniline`, `returns`) ja vähemalt üks õnnestumis- (2xx) ja üks ebaõnnestumisvastus (4xx/5xx) endpointi kohta (TK 5.1.7). Käivitub `make test-fast` osana | vaikimisi `DSL`-kaust (argument) | ei kirjuta kunagi |
| `scripts/epr_openapi.py` | `generate`: ehitab Ruuteri pildi, käivitab ajutise konteineri `RUUTER_ADMIN_ENABLED=true` ja loopback-pordiga, loeb `/_/openapi.json`, kirjutab `docs/specs/openapi.json`; `--check` kukub, kui fail on aegunud (`make ci`). `validate`: kontrollib spetsifikatsiooni `openapi-spec-validator`-iga ja et iga DSL-endpoint on selles (`make test-fast`) | `docker` (generate); valikulised `--output`, `--spec`, `--dsl` | jah, `generate --execute` kirjutab |

Kasutus:

```bash
python3 scripts/gh_gl_sync.py                       # kuivjooks: mis puudub, mis juhtuks
python3 scripts/gh_gl_sync.py --execute             # push dev, sync/dev-to-main, MR main'i
python3 scripts/jira_taskid.py lint docs/harness/jira-spec-naide.json   # võrguta kontroll
python3 scripts/jira_taskid.py create spec.json                          # kuivjooks; --execute loob Jirasse
python3 scripts/pr_loo.py --title 'feat(x): ...' --body-file wip/pr-body-x.md   # kuivjooks; --execute loob PR-i
python3 scripts/jira_taskid.py evidence --pr 20 --commit <sha> --check "make ci -> ok" --task PRJ-5
CONFLUENCE_TOKEN=... python3 scripts/confluence_publish.py --base https://wiki.example --space DOC --root-id 123 --title-prefix PRJ --docs-dir docs
```

Koodi asukoht: kerge sisenemisfail `scripts/<nimi>.py` ja loogika `scripts/skriptid_lib/`; testid `tests/skriptid/`.

## 3. Uus skript

Enne uue skripti kirjutamist vaata registrit: sama tegevuse variant tehakse parameetriga, mitte koopiaga.
Uus skript ilmub registrisse samas PR-is, kus ta tekib.
