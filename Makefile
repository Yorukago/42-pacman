VENV = .venv
PYTHON = $(VENV)/bin/python
PIP = $(VENV)/bin/pip
CONFIG ?= config.json
WHEELS = vendor/mlx-2.2-py3-none-any.whl vendor/mazegenerator-2.1.0-py3-none-any.whl


install:
	python3 -m venv $(VENV)
	$(PIP) install --quiet $(WHEELS) flake8 mypy

run:
	$(PYTHON) pac-man.py $(CONFIG)

debug:
	$(PYTHON) -m pdb pac-man.py $(CONFIG)

clean:
	find . -name __pycache__ -not -path "./$(VENV)/*" -prune -exec rm -rf {} +
	rm -rf .mypy_cache

fclean: clean
	rm -rf $(VENV)

lint:
	$(VENV)/bin/flake8 .
	$(VENV)/bin/mypy . --warn-return-any --warn-unused-ignores \
		--ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	$(VENV)/bin/flake8 .
	$(VENV)/bin/mypy . --strict


cheats:
	@:

menu:
	$(PYTHON) src/menu.py

game-over:
	$(PYTHON) src/game_over.py

demo:
	$(PYTHON) src/renderer.py

.PHONY: install run debug clean fclean lint lint-strict menu game-over demo cheats
