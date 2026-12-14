.PHONY: build install clean

build:
	@python3.15 -m PyInstaller secularize/*.py --collect-submodules=pycparser --onefile --name HolyCpp --add-data "config:config"

install: build
	@install -m 755 HolyCpp /usr/local/bin/

clean:
	@rm -rf dist build HolyCpp.spec __pycache__