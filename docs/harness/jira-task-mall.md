# Jira EPIC-i ja taski mall

Kopeeri, täida `<...>` kohad. Reegel: [19](19-jira-taskid.md). Puuduv kohustuslik lõik = task on `Not Ready`.

## EPIC

```
Tüüp: Epic · Võti: <PRJ-n> · Pealkiri: <tulemus, mitte tegevus>

## Eesmärk
<1-3 lauset: milline olukord on pärast EPIC-i valmimist>

## Miks
<probleem, kasutaja või äri põhjus>

## Kontekst ja viited
- <Confluence'i link>: <üks lause, mida sealt lugeda>
- <ADR / disain / API leping>: <üks lause>

## Ulatus
Sees: <...>
Väljas: <...>

## AC-d (suletakse ainult tõendiga, 19 §2)
- [ ] AC-1: Kui <sisend/olukord>, siis <täpne tulemus>. Näide: <sisend> -> <väljund>.
- [ ] AC-2: ...
Iga AC sulgemisel: viide tõendiga taskile (commit + PR + CI + kontroll).

## Taskid
| Võti | Kokkuvõte | Katab | Blokeeritud | Staatus |
|---|---|---|---|---|
| <PRJ-n> | <käsk> | AC-1 | - | <...> |

## Riskid ja avatud küsimused
<...> | Puuduvad
```

## Task

```
Tüüp: Task · Võti: <PRJ-n> · EPIC: <PRJ-n> · Katab: <AC-1, AC-2> · Blokeeritud: <PRJ-n | -> 

## Kokkuvõte
<Üks käsk: mida ja kus>

## Kontekst (miks)
<2-5 lauset; mida EPIC taotleb ja mis roll on sellel taskil>

## Confluence'i viited
- <link>: <üks lause, mida sealt lugeda; versioon või kuupäev>

## Eeldused
- <tingimus> - kontroll: <käsk või koht>

## Ulatus
Teha: <...>
Mitte teha: <...>

## Teostusjuhis
- Komponent (redel, 01): <Ruuter | Resql | DMapper | CronManager | ...>
- Failid: <repo-suhtelised teed>
- Liidesed/päringud/nimed: <...>
- Näidissisend ja -väljund: <...>
- Piirangud: append-only (03), fail-closed ja mandaat (04), versioonid (11): <mis neist siin kehtib>

## AC-d
- [ ] AC-1: Kui <sisend>, siis <väljund>. Näide: <...>
- [ ] AC-2 (negatiivne): Kui <vigane sisend>, siis <keeldumine/viga>.

## DoD
Kehtib kõik [06 §5](06-review-ja-valmis.md). Taski eripunktid: <...>

## Testimine
- <test/fail> - käsk: `make test T=<...>` - oodatav: <tulemus>
- Teine mudel peab saama ilma arutluseta aru, mida testida (10 §8).

## Avatud küsimused
<küsimus | Puuduvad>

## Tõend (täidetakse pärast PR-i; ilma selleta ei ole Done)
- Commit: <täis SHA / link>
- PR: <link> (staatus: merged | APPROVED)
- CI: <link rohelisele jooksule sellel commit'il>
- Kontroll: <käsk -> tulemus | testi nimi | Playwrighti jooksu tõend>
- AC-de vastavus: AC-1 -> <kontroll>; AC-2 -> <kontroll>
- Tõendi kontrollis: <review-agent | inimene> · <kuupäev>
```
