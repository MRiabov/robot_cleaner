#!/usr/bin/env bash

set -euo pipefail

usage() {
    echo "Usage: $0 <branch> [base]" >&2
    echo "Example: $0 feature/p0-robot-runtime origin/main" >&2
}

if [[ $# -lt 1 || $# -gt 2 ]]; then
    usage
    exit 2
fi

branch=$1
base=${2:-origin/main}

if [[ ! $branch =~ ^[a-z0-9][a-z0-9._/-]*$ ]]; then
    echo "Invalid branch name: $branch" >&2
    exit 2
fi

repository_root=$(git rev-parse --show-toplevel)
primary_root=$(git worktree list --porcelain | sed -n '1s/^worktree //p')

if [[ -z $primary_root ]]; then
    echo "Unable to locate the primary Git worktree." >&2
    exit 1
fi

directory_slug=${branch//\//-}
target=$primary_root/.worktrees/$directory_slug

if [[ -e $target ]]; then
    echo "Worktree path already exists: $target" >&2
    exit 1
fi

if git show-ref --verify --quiet "refs/heads/$branch"; then
    echo "Local branch already exists: $branch" >&2
    exit 1
fi

echo "Fetching origin..."
git -C "$repository_root" fetch origin

if ! git -C "$repository_root" rev-parse --verify --quiet "$base^{commit}" >/dev/null; then
    echo "Base does not resolve to a commit: $base" >&2
    exit 1
fi

echo "Creating $branch from $base..."
git -C "$repository_root" worktree add -b "$branch" "$target" "$base"

if [[ -d $primary_root/.venv && ! -e $target/.venv ]]; then
    ln -s "$primary_root/.venv" "$target/.venv"
    echo "Linked shared environment: $target/.venv -> $primary_root/.venv"
fi

echo "Worktree ready: $target"
