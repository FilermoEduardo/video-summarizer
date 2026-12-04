.PHONY: build test lint run

PORT ?= 8000   # ex.: make run PORT=8077

# Usa o venv local se existir (.venv); senão, o python do PATH (CI).
ifeq ($(OS),Windows_NT)
VENV_PY := .venv/Scripts/python
else
VENV_PY := .venv/bin/python
endif
PY := $(if $(or $(wildcard $(VENV_PY)),$(wildcard $(VENV_PY).exe)),$(VENV_PY),python)

build:
	$(PY) -m pip install -q -e ".[dev]"
	$(PY) -m compileall -q app

test:
	$(PY) -m pytest -m "not slow"

lint:
	$(PY) -m ruff check .

run:
	$(PY) -m uvicorn app.main:app --host 127.0.0.1 --port $(PORT)
