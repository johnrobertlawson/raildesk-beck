.PHONY: all app pdf starter test clean

all: app

starter:
	python3 build_starter.py
	python3 build_tyne_wear_tees.py
	python3 build_tyne_wear_tees_2050.py
	python3 build_greater_manchester.py
	python3 build_okc_norman_past.py
	python3 build_okc_norman.py
	python3 build_okc_norman_2060.py

test: starter
	python3 -m unittest test_railmap.py
	node test_web.js

app:
	chmod +x scripts/build_macos.sh
	./scripts/build_macos.sh

pdf: starter
	python3 railmap.py render web/strathclyde.json reference/strathclyde.pdf
	python3 railmap.py render web/tyne-wear-tees.json reference/tyne-wear-tees.pdf
	python3 railmap.py render web/tyne-wear-tees-2050.json reference/tyne-wear-tees-2050.pdf
	python3 railmap.py render web/greater-manchester.json reference/greater-manchester.pdf
	python3 railmap.py render web/okc-norman-past.json reference/okc-norman-past.pdf
	python3 railmap.py render web/okc-norman.json reference/okc-norman.pdf
	python3 railmap.py render web/okc-norman-2060.json reference/okc-norman-2060.pdf

clean:
	rm -rf build dist
