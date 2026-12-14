.PHONY: build install clean

build:
	@python3.15 -m PyInstaller secularize/*.py --collect-submodules=pycparser --onefile --name hcpp --add-data "config/*.json:config"

install:
	@install -m 755 dist/hcpp /usr/local/bin/

clean:
	@rm -rf dist build HolyCpp.spec __pycache__