---
name: jira-taskid
description: Koosta Jira EPIC ja selle all konkreetsed LLM-ile täidetavad taskid (kontekst, Confluence'i viited, eeldused, AC-d, DoD) ning tõenda AC-d commit'i, PR-i ja CI-ga. Kasuta, kui kasutaja palub Jira taske, EPIC-it, AC-sid või taski tõendit.
---

# Jira taskid LLM-i jaoks

Üks tõde: [docs/harness/19-jira-taskid.md](../../../docs/harness/19-jira-taskid.md). Loe see enne alustamist.
Sammud on skriptis `scripts/jira_taskid.py` ([18](../../../docs/harness/18-skriptid.md)); skill ei kopeeri käske.

## Kasutus

1. **Kogu sisend.** Küsi kasutajalt või loe Confluence'ist: eesmärk, miks, eeldused, lingid. Puuduv kohustuslik
   info = küsi, ära arva.
2. **Kirjuta spec** JSON-failina (väljad: [näide](../../../docs/harness/jira-spec-naide.json)): üks EPIC AC-dega,
   selle all taskid. Iga AC-d katab vähemalt üks task. Taskid on iseseisvad (19 §3-4).
3. **Kontrolli:** `python3 scripts/jira_taskid.py lint <spec.json>`. Paranda, kuni väljund on `OK`.
4. **Näita kasutajale** kuivjooksu: `python3 scripts/jira_taskid.py create <spec.json>`.
5. **Loo Jirasse** (`--execute`) ainult siis, kui kasutaja on loomise selles ülesandes lubanud. Vajab `--base`,
   `--project` ja keskkonnamuutujat `JIRA_TOKEN`. Tokenit ei küsita ega prindita.
6. **Tõend pärast PR-i:** `python3 scripts/jira_taskid.py evidence --pr <n> --commit <sha> --check "<käsk -> tulemus>" --task <võti>`.
   `--execute` postitab kommentaari ainult loal. Skript ei sulge AC-d: seda teeb teine osapool (19 §2).

## Reeglid

- EPIC ilma taskideta, task ilma EPIC-ita ja AC ilma tõendita ei ole lubatud.
- Tõend = commit + PR + CI + kontroll. "Tehtud" ei ole tõend.
- Taskis ei ole saladusi ega päris isikuandmeid.
- Jira muutmine (loomine, kommentaar) on väljapoole kirjutav: kuivjooks enne, luba enne `--execute`-t.
