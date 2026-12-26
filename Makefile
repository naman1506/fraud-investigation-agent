PYTHON ?= python
export PYTHONPATH := backend:.
.PHONY: install setup migrate generate train seed index demo evaluate api web test lint build docker
install:
	$(PYTHON) -m pip install -r backend/requirements.txt
	npm ci --prefix frontend
setup:
	$(PYTHON) -m scripts.bootstrap
migrate:
	$(PYTHON) -m alembic upgrade head
generate:
	$(PYTHON) -m data.generator
train:
	$(PYTHON) -m scripts.train
seed:
	$(PYTHON) -m scripts.seed
index:
	$(PYTHON) -m scripts.build_index
demo:
	$(PYTHON) -m scripts.demo
evaluate:
	$(PYTHON) -m scripts.evaluate --size 500 --seed 42
api:
	$(PYTHON) -m uvicorn app.main:app --no-access-log
web:
	npm run dev --prefix frontend
test:
	$(PYTHON) -m pytest
	npm test --prefix frontend
lint:
	$(PYTHON) -m ruff check backend scripts data
	$(PYTHON) -m ruff format --check backend scripts data
	npm run typecheck --prefix frontend
build:
	npm run build --prefix frontend
docker:
	docker compose up --build
