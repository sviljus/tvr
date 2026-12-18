# 02 Sidecar

Sidecar on viimane abinõu. Iga sidecar on lisakoormus: pilt, CI, turvaauk, mälu, valve.

## 1. Millal sidecar on lubatud

**S3 (objektihoidla) jaoks ei kirjutata sidecar'it:** selleks on **FileFerry** ([01](01-komponendid.md)). Puuduva võimekuse korral tee ettepanek FileFerry'le (issue); oma S3 sidecar vajab ADR-i, kus on tõendatud, et FileFerry ei saa.

Sidecar on lubatud ainult siis, kui vähemalt üks tingimus on **tõendatult** täidetud ja
[01 redeli](01-komponendid.md) sammud 1-5 ei lahenda ülesannet:

- vajalik on **tsükkel, räsi/krüpto, binaarne või voogedastatud andmetöötlus**, mida Ruuter ei oska
- vajalik on **konkreetne teek**, mis on olemas ainult ühes keeles (PDF, XSD-valideerimine, AS4, XML-DSig, fonoloogilised algoritmid jms)
- vajalik on **püsiv ühendus või sisemine olek** (WebSocket, SOAP-sessioon, S3 voogedastus)
- töö on **CPU-mahukas** ja blokeeriks Ruuteri

Kirjalik põhjendus (ADR, 10-20 rida) on **kohustuslik** enne koodi:

```
Probleem: …
Miks Ruuter/Resql/DMapper/Cron ei sobi: (iga kohta üks lause, mida proovisid)
Valitud keel ja põhjus: (vt tabel allpool)
Hinnang: mälu (req/limit), CPU, arm64 pilt, ligikaudne koodimaht
Liides: lepingu skeem (OpenAPI/JSON Schema)
Väljumisstrateegia: kuidas teenus kaob, kui Ruuter hakkab seda oskama
```

## 2. Keele valik: "odavaim realiseerida"

Odav = (a) kõige rohkem **otse kasutatavaid tükke** (stdlib/teegid), (b) vähim **koodi**,
(c) väikseim **mälu/CPU arm64 klastris**, (d) lihtne **arm64 pildi** ehitus.

| Prioriteet | Keel | Kasuta, kui | Mälu (tüüpiline) | Pilt |
|---|---|---|---|---|
| **1 (vaikimisi)** | **Go** | HTTP/JSON/XML-proksi, S3/AWS, Postgres, krüpto, mallid, toru- ja teisendusteenus | 10-30 MB | `FROM scratch` või `distroless/static` ~10-20 MB; `GOARCH=arm64`, ristkompileerimine ilma emulatsioonita |
| 2 | **Rust** | Teenus on sama keeles kui olemasolev tootekomponent (nt XTR laiendus) või vajab äärmist mälu/latentsust | 5-20 MB | `distroless/cc`; kompileerimine aeglane, koodi rohkem |
| 3 | **Python** | Peamine väärtus on Pythoni teek (PDF/WeasyPrint, pandas, OCR) | 60-150 MB | `python:*-alpine` + digest; kontrolli arm64 wheel'e |
| 4 | **Kotlin/Java** | Teek on olemas ainult JVM-is (AS4, Santuario, XSD 1.1, SAML) | 200-512 MB | `eclipse-temurin:*-jre-alpine`; vt JVM-reeglid |
| Vältida | Node.js | Ainult kui teek on olemas ainult seal. Olemasoleva S3-proksi võib ümber vaadata (Go-s ~100 rida) | 60-120 MB | |

**Vaikimisi Go**, sest: stdlib katab HTTP, JSON, XML, TLS, krüpto, `slog`, `text/template`;
küpsed teegid on olemas (`aws-sdk-go-v2`, `pgx`, `prometheus/client_golang`, OpenTelemetry);
üks staatiline binaar; vähe koodi; väike mälu; arm64 on esimese klassi sihtmärk.

**Tuntud Go lüngad** (siis vali tabelist teine keel): küps XSD-valideerimine (vajab libxml2/cgo),
PDF HTML-ist, AS4/ebMS, XML-DSig täiskomplekt.

### JVM-reeglid (kui JVM on vältimatu)

- Java 21+ (või praegune LTS), `-XX:MaxRAMPercentage=70`, `-XX:+UseSerialGC`, virtual threads, `-Xss` väike
- Ära kasuta Spring Boot'i, kui lihtne raamistik (nt klite, Javalin, Helidon SE) piisab
- Limit ≤ 512 MB; ületamiseks vaja ADR-i
- AppCDS või GraalVM native-image, kui käivitusaeg või mälu on probleem

### Üldine "odavaim" reegel

1. Otsi **valmis teek või tootekomponent** enne koodi kirjutamist.
2. Kui koodi on üle ~300 rea, kontrolli, kas osa kuulub Ruuterisse/SQL-i.
3. Ära lisa raamistikku, mida stdlib asendab.

## 3. Sidecar'i nõuded (Definition of Done)

**Liides**
- Selge leping (OpenAPI või JSON Schema) repos; kliendid ja mock genereeritakse sellest
- `GET /health` (liveness) ja `GET /ready`; `GET /metrics` (Prometheus)
- Sisendi range valideerimine; maksimaalne keha suurus; ajalõpud kõikidel väljuvatel kutsetel

**Turvalisus** (täielikult: [04](04-turvalisus.md))
- Ei avalda porti väljapoole; ligipääs ainult siseteenuste tokeniga (tühi token = keeldumine)
- Oma mandaat: `<NIMI>_INTERNAL_TOKEN` päises `X-Internal-Service-Token`; token genereeritakse paigalduse käigus; käivitusvalvur keeldub tühja, lühikese, nõrga tokeniga ja mocki hostiga ranges (tootmislähedases) režiimis; keskkond määramata = range ([04 §3a-3b](04-turvalisus.md))
- Mitte-root kasutaja (UID 65532), read-only juurfailisüsteem, `drop ALL` capabilities
- Põhipilt kinnitatud **digestiga**; SBOM + trivy CI-s
- Saladused ainult env-ist/Secret'ist; ei logi isikuandmeid

**Ressursid (arm64 klaster)**
- `requests`/`limits` kirjas compose'is ja Helm'is; algsed väärtused: Go/Rust 32 MB / 128 MB, Python 128 / 256 MB, JVM 256 / 512 MB
- CPU request ≤ 0,1 vaikimisi; limit põhjendatud
- Pilt ehitatakse arm64-l (natiivselt). Kontrolli, et iga baaspilt omab arm64 varianti

**Töökindlus**
- Graceful shutdown SIGTERM-il (pooleli päringud lõpetatakse)
- Idempotentne; ei hoia olekut mälus (olek läheb PostgreSQL-i append-only tabelisse)
- Struktureeritud JSON-logi (ECS-kujuline), `trace.id` kaasa

**Testid**
- Ühiktestid + lepingutest + vähemalt üks integratsioonitest Ruuteri kaudu
- Mock sama lepingu alusel (CI kontroll `--check`)

**Dokumentatsioon**
- Oma SemVer-versioon ([11](11-versioonimine.md)); rida `docs/architecture/technology_overview.md` tabelis; ADR; README ("mida see teeb ja miks on eraldi")
