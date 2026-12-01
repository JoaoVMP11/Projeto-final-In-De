COMPOSE ?= docker compose

.PHONY: build up down logs demo test lint k8s-build k8s-apply k8s-delete

build:
	$(COMPOSE) build

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f web worker beat

demo:
	$(COMPOSE) exec web python manage.py popular_demo

test:
	pytest

lint:
	ruff check .

k8s-build:
	docker build -t portal-onboarding:latest .

k8s-apply:
	kubectl apply -k k8s

k8s-delete:
	kubectl delete -k k8s
