.PHONY: install up down test test-integration test-docker api cli demo-files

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
	uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --reload

cli:
	uv run afi --help

demo-files:         ## fichiers FICTIFS de démonstration dans la boîte de dépôt (var/inbox)
	uv run python scripts/generer_fichiers_demo.py
