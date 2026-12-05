PYTHON ?= python3
VENV_PYTHON := .venv/bin/python

.PHONY: setup test-setup browser-setup run run-codespace test smoke verify

setup:
	$(PYTHON) -m venv .venv
	$(VENV_PYTHON) -m pip install -r requirements.txt

test-setup: setup
	$(VENV_PYTHON) -m pip install -r requirements-test.txt

browser-setup: test-setup
	$(VENV_PYTHON) -m playwright install chromium --only-shell

run:
	$(VENV_PYTHON) -m gallery

run-codespace:
	$(VENV_PYTHON) -m gallery --host 0.0.0.0

test:
	$(VENV_PYTHON) -m unittest discover -s tests -v

smoke:
	$(VENV_PYTHON) -m tests.live

verify: test smoke
