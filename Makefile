.PHONY: all app pdf starter test clean

all: app

starter:
	python3 build_starter.py

test: starter
	python3 -m unittest test_railmap.py
	node test_web.js

app:
	chmod +x scripts/build_macos.sh
	./scripts/build_macos.sh

pdf: starter
	python3 railmap.py render web/strathclyde.json reference/strathclyde.pdf

clean:
	rm -rf build dist
