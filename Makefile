.PHONY: test test-fast ci pw-watch pw-ui stack-down

# Muudatusega seotud test: make test T=tests/foo.http
test:
	@./scripts/test-one.sh "$(T)"

# Kiire komplekt enne commiti
test-fast:
	@./scripts/test-fast.sh

# Täielik CI pinu ja kõik testid enne PR-i push'i
ci:
	@./scripts/test-ci.sh

# Playwright nahtava brauseriga ja viitega, et inimene naeb ekraanilt: make pw-watch T=<fail>  PW_SLOWMO=1200
pw-watch:
	@./scripts/jooksuta_nahtavalt_ui_testid.sh $(T)

# Playwright UI-režiim (samm-sammult, ajas tagasi)
pw-ui:
	@PW_UI=1 ./scripts/jooksuta_nahtavalt_ui_testid.sh $(T)

# Peata CI pinu (andmeid ei kustutata)
stack-down:
	@./scripts/stack-down.sh
