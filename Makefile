UV_EXISTS := $(shell command -v uv 2> /dev/null)

install:
	@echo "-> Configuring uv package manager"
ifndef UV_EXISTS
	curl -LsSf https://astral.sh/uv/install.sh | sh
endif
	@echo "-> Installing Dependencies"
	uv sync

setup: install
	@echo "-> Preparing the database"
	uv run python manage.py migrate
	uv run python manage.py loadcities
	uv run python manage.py loadfuelprices

run:
	uv run python manage.py runserver

test:
	uv run pytest

format:
	@echo "Formatting code..."
	uv run ruff check --fix . || true
	uv run ruff format .

clean: format
	@echo "Clearing python cache"
	find . -type f -name '*.pyc' -not -path './.venv/*' -delete
	find . -type d -name '__pycache__' -not -path './.venv/*' -delete
	rm -rf .*_cache
