.PHONY: all app pdf starter test clean

all: app

starter:
	python3 build_starter.py
	python3 build_tyne_wear_tees.py
	python3 build_greater_manchester.py

test: starter
	python3 -m unittest test_railmap.py
	node test_web.js

app:
	chmod +x scripts/build_macos.sh
	./scripts/build_macos.sh

pdf: starter
	python3 railmap.py render web/strathclyde.json reference/strathclyde.pdf
	python3 railmap.py render web/tyne-wear-tees.json reference/tyne-wear-tees.pdf
	python3 railmap.py render web/greater-manchester.json reference/greater-manchester.pdf

clean:
	rm -rf build dist
