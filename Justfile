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

# Run deterministic tests that do not initialize Genesis.
test-general:
    uv run --locked pytest tests/general

# Run the sequential headless Genesis integration group.
test-genesis:
    PYOPENGL_PLATFORM=egl uv run --locked pytest tests/genesis

# Run every currently implemented test tier locally.
test: test-general test-genesis

# Run the complete local quality gate.
check: lint typecheck file-size test

# Synchronize dependencies and run the same required gate used by CI.
ci: setup check

# Run the always-on CI gate without initializing Genesis.
ci-general: setup lint typecheck file-size test-general

# Run the conditionally triggered Genesis CI gate.
ci-genesis: setup test-genesis
