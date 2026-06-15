PYTHON := .venv/bin/python
PIP := .venv/bin/pip

.PHONY: venv install test validate-example run-example

venv:
	python3 -m venv .venv

install:
	$(PIP) install -e '.[dev]'

test:
	$(PYTHON) -m pytest -q

validate-example:
	$(PYTHON) -m agentic_video_generator validate --input input.example.json

run-example:
	$(PYTHON) -m agentic_video_generator run --input input.example.json --output-dir outputs/example-run
