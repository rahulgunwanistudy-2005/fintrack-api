.PHONY: run dev test seed install lint help

# ──────────────────────────────────────────────
# FinTrack — developer workflow shortcuts
# ──────────────────────────────────────────────

help:           ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*##"}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:        ## Install all dependencies
	pip install -r requirements.txt

run:            ## Start the API server (production mode)
	uvicorn app.main:app --host 0.0.0.0 --port 8000

dev:            ## Start the API server with hot-reload (development)
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

seed:           ## Populate the database with demo users and records
	python scripts/seed.py

test:           ## Run the full test suite
	python -m pytest tests/ -v

test-strict:    ## Run tests with deprecation warnings as errors
	python -m pytest tests/ -v -W error::DeprecationWarning

lint:           ## Run linter (ruff) over the app source
	ruff check app/

clean:          ## Remove compiled Python files and test cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	rm -rf .pytest_cache htmlcov .coverage
