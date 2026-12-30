RUN = uv run --locked
PYTHON = $(RUN) python

.PHONY: help setup guide site test-site test-walkthrough run run-no-mcp run-ai run-ollama compare fetch-data ingest test lint check debug \
        verify-sources test-retrieval test-live test-ollama verify-all mcp-start mcp-http mcp-test \
        docker-build docker-interactive docker-test clean

help:
	@echo 'make guide                Build the illustrated offline HTML guide'
	@echo 'make site                 Build and check the searchable website'
	@echo 'make test-site            Build the website and test search in Chrome'
	@echo 'make test-walkthrough     Rehearse every chapter in clean clones of the current commit'
	@echo 'make setup                Install the locked Python environment'
	@echo 'make run                  Explore reviewed notes locally'
	@echo 'make run-ai               Use AI_PROVIDER (OpenAI is billable)'
	@echo 'make run-ollama           Use a local Ollama model'
	@echo 'make compare              Compare Ollama and OpenAI (four billable OpenAI requests)'
	@echo 'make fetch-data ingest    Download NASA PDFs and build the local page index'
	@echo 'make check                Check formatting, dependencies and offline tests'
	@echo 'make verify-sources       Fetch, index and verify real PDF evidence'
	@echo 'make test-ollama          Check local Ollama with public notes'
	@echo 'make verify-all           Run all checks including live OpenAI (billable)'
	@echo 'make test-live            Check OpenAI with public notes (billable)'
	@echo 'make mcp-start            Serve the knowledge bundle over stdio'
	@echo 'make mcp-http             Serve it on loopback HTTP until Ctrl+C'
	@echo 'make mcp-test             Check both MCP transports locally'
	@echo 'make docker-test          Build and test the container'
	@echo 'make docker-interactive   Start the container in local mode'

setup:
	./setup.sh

guide:
	uv run --locked --script docs/reader/build.py

site:
	uv run --locked --script docs/reader/build.py --site
	$(PYTHON) docs/reader/check_site.py

test-site: site
	uv run --locked --script tests/verify_guide_search.py

test-walkthrough:
	$(PYTHON) -m pytest -v --tb=short tests/verify_walkthrough.py

run run-no-mcp:
	$(PYTHON) main.py

run-ollama:
	$(PYTHON) main.py --provider ollama

run-ai:
	$(PYTHON) main.py --ai

compare:
	$(PYTHON) compare.py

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
	DEMO_TEST_PROVIDER=openai $(PYTHON) -m pytest -q tests/verify_providers.py

test-ollama:
	DEMO_TEST_PROVIDER=ollama $(PYTHON) -m pytest -q tests/verify_providers.py

verify-all: check verify-sources docker-test test-ollama test-live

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
	@docker compose run --rm -T --entrypoint python demo -c \
		'from pathlib import Path; import os; assert os.getuid() != 0 and not os.getenv("OPENAI_API_KEY") and not list(Path("/app").glob(".env*"))'
	@answer=$$(docker compose run --rm -T demo --provider ollama "quasizygomatic") && \
		printf '%s\n' "$$answer" | grep -F 'enough evidence'
	sh tests/docker_permissions.sh

clean:
	rm -rf .pytest_cache .ruff_cache __pycache__ common/__pycache__ tests/__pycache__
