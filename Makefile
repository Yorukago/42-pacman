VENV = .venv
PYTHON = uv run python
CONFIG ?= data/config.json


install:
	uv sync

run:
	$(PYTHON) pac-man.py $(CONFIG)

# Same, but Pac-Man can turn back anywhere (easier to test)
run-free:
	$(PYTHON) pac-man.py --free-turns $(CONFIG)

# Same as run, printing the frame rate in the terminal once a second
run-fps:
	$(PYTHON) pac-man.py --fps $(CONFIG)

debug:
	$(PYTHON) -m pdb pac-man.py $(CONFIG)

clean:
	find . -name __pycache__ -not -path "./$(VENV)/*" -prune -exec rm -rf {} +
	rm -rf .mypy_cache

fclean: clean
	rm -rf $(VENV)

lint:
	uv run flake8 .
	uv run mypy . --warn-return-any --warn-unused-ignores \
		--ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	uv run flake8 .
	uv run mypy . --strict


cheats:
	@:

menu:
	$(PYTHON) -m src.renderer.menu

game-over:
	$(PYTHON) -m src.renderer.game_over

pause:
	$(PYTHON) -m src.renderer.menu pause

win:
	$(PYTHON) -m src.renderer.game_over win

demo:
	$(PYTHON) -m src.renderer.renderer

.PHONY: install run run-free run-fps debug clean fclean lint lint-strict menu game-over pause win demo cheats
