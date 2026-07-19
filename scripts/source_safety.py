"""Repository-wide source-transfer credential path policy."""

from pathlib import Path


def is_likely_credential_path(path: Path) -> bool:
    """Return whether a path uses a repository-forbidden credential shape."""
    return (
        path.name == ".env"
        or path.name.startswith(".env.")
        or path.name in {".git", ".venv"}
        or path.suffix.lower() in {".key", ".pem"}
    )
