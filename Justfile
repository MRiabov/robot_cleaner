set shell := ["bash", "-uc"]

default: help

# List available repository tasks.
help:
    @just --list

# Synchronize all locked dependency groups.
setup:
    uv sync --locked --all-groups

# Apply Python formatting.
format:
    uv run --locked ruff format .

# Check formatting, lint rules, and import ordering.
lint:
    uv run --locked ruff format --check .
    uv run --locked ruff check .

# Run strict static type checking.
typecheck:
    uv run --locked basedpyright

# Enforce Python source-file size limits.
file-size:
    uv run --locked python scripts/check_python_file_size.py

# Run deterministic tests.
test:
    uv run --locked pytest

# Run the complete local quality gate.
check: lint typecheck file-size test

# Synchronize dependencies and run the same required gate used by CI.
ci: setup check
