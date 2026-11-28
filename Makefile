.PHONY: install up down test test-integration test-docker api cli

install:            ## dépendances locales (Python 3.11+), connecteur OpenAI/OpenRouter inclus
	uv sync --extra openai

up:                 ## démarre base + API dans Docker
	docker compose up -d --build

down:
	docker compose down

test:               ## tests unitaires : sans réseau, sans LLM, sans base
	uv run pytest -q

test-integration:   ## tests avec PostgreSQL (après make up)
	uv run pytest -q -m integration

test-docker:        ## tous les tests dans Docker (une commande)
	docker compose --profile test run --rm --build tests

api:
	uv run uvicorn apps.api.main:app --reload

cli:
	uv run afi --help
