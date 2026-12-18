# Ruuter baaspilt on kinnitatud versiooniga; seda ei muudeta (TK 3.2), lisame ainult konfiguratsiooni ja DSL-i.
FROM turnerrainer/ruuter:0.14.0-rc

COPY ruuter.yaml /app/ruuter.yaml
COPY DSL/epr /app/DSL/epr

# Baaspilt sisaldab demoprojekte; COPY liidab, mitte ei asenda, seega eemaldame need.
RUN rm -rf /app/DSL/samples /app/DSL/guarded-demo

EXPOSE 8088
