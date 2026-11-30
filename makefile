# Makefile for FinConnect Application
APP_NAME := $(shell grep '^name' pyproject.toml | head -1 | cut -d '"' -f2)
APP_ALIAS := 应天
APP_VERS := $(shell grep '^version' pyproject.toml | head -1 | cut -d '"' -f2)
APP_PATH := $(abspath .)

export PATH := $(HOME)/.local/bin:$(PATH)

env:
	@echo "[$(APP_NAME)@$(APP_ALIAS)] syncing .venv (pyproject.toml + uv.lock) ..."
	@command -v uv >/dev/null 2>&1 || curl -LsSf https://astral.sh/uv/install.sh | sh
	@uv sync
	@echo "[$(APP_NAME)@$(APP_ALIAS)] env setup OK ✅ "
	@echo "[$(APP_NAME)@$(APP_ALIAS)] run with 'uv run <cmd>' or activate by 'source .venv/bin/activate'"

install:
	@echo "[$(APP_NAME)@$(APP_ALIAS)] installing (uv.lock) ..."
	@uv sync --frozen
	@echo "[$(APP_NAME)@$(APP_ALIAS)] 'dependencies' installed ✅ "

upgrade:
	@echo "[$(APP_NAME)@$(APP_ALIAS)] upgrading (pyproject.toml) ..."
	@uv lock --upgrade
	@uv sync
	@echo "[$(APP_NAME)@$(APP_ALIAS)] 'dependencies' upgraded ✅ "

clean:
	@rm -rf build dist *.egg-info
	@echo "[$(APP_NAME)@$(APP_ALIAS)] 'build artifacts' cleaned ✅ "

	@rm -rf .pytest_cache
	@echo "[$(APP_NAME)@$(APP_ALIAS)] 'pytest caches' cleaned ✅ "

	@rm -rf .ruff_cache
	@rm -rf .benchmarks
	@rm -rf .mypy_cache
	@echo "[$(APP_NAME)@$(APP_ALIAS)] 'ruff/benchmarks caches' cleaned ✅ "

	@find . -type d -name "__pycache__" -exec rm -rf {} +
	@find . -type d -name ".DS_Store" -exec rm -rf {} +
	@find . -type f -name "*.pyc" -delete
	@find . -type f -name "*.pyo" -delete
	@echo "[$(APP_NAME)@$(APP_ALIAS)] 'python caches' cleaned ✅ "

lint:
	@uv run ruff format .
	@uv run ruff check . --fix
	@uv run ruff check .
	@echo "[$(APP_NAME)@$(APP_ALIAS)] 'library' lint checked ✅"
