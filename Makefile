RUN = uv run --locked
PYTHON = $(RUN) python

.PHONY: help setup run run-no-mcp run-ai fetch-data ingest test lint check debug \
        verify-sources test-retrieval test-live mcp-start mcp-http mcp-test \
        docker-build docker-interactive docker-test clean

help:
	@echo 'make setup                Install the locked Python environment'
	@echo 'make run                  Explore reviewed notes locally'
	@echo 'make run-ai               Ask OpenAI using selected evidence (billable)'
	@echo 'make fetch-data ingest    Download NASA PDFs and build the local page index'
	@echo 'make check                Check formatting, dependencies and offline tests'
	@echo 'make verify-sources       Fetch, index and verify real PDF evidence'
	@echo 'make test-live            Check OpenAI with public notes (billable)'
	@echo 'make mcp-start            Serve the knowledge bundle over stdio'
	@echo 'make mcp-http             Serve it on loopback HTTP until Ctrl+C'
	@echo 'make mcp-test             Check both MCP transports locally'
	@echo 'make docker-test          Build and test the container'
	@echo 'make docker-interactive   Start the container in local mode'

setup:
	./setup.sh

run run-no-mcp:
	$(PYTHON) main.py

run-ai:
	$(PYTHON) main.py --ai

fetch-data:
	$(PYTHON) fetch_nasa_data.py

ingest:
	$(PYTHON) ingest.py

test:
	$(PYTHON) -m pytest -q

lint:
	uv lock --check
	$(RUN) ruff check .
	$(RUN) ruff format --check .
	uv pip check

check debug: lint test

verify-sources: fetch-data
	$(PYTHON) ingest.py
	$(PYTHON) -m pytest -q tests/verify_sources.py

test-retrieval:
	$(PYTHON) -m pytest -q tests/test_search.py

test-live:
	$(PYTHON) -m pytest -q tests/verify_openai.py

mcp-start:
	$(PYTHON) mcp_filesystem.py --transport stdio

mcp-http:
	$(PYTHON) mcp_filesystem.py --transport http

mcp-test:
	$(PYTHON) -m pytest -q tests/test_mcp.py

docker-build:
	docker compose build demo

docker-interactive:
	docker compose run --rm demo

docker-test: docker-build
	@answer=$$(docker compose run --rm -T demo "Artemis I objectives") && \
		printf '%s\n' "$$answer" | grep -F 'artemis_i_press_kit.pdf'

clean:
	rm -rf .pytest_cache .ruff_cache __pycache__ common/__pycache__ tests/__pycache__
