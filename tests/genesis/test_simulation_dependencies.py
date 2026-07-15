"""Dependency checks for the pinned CPU-only Genesis simulation baseline."""

from importlib import import_module
from importlib.metadata import version

import pytest
import torch

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
]


def test_pinned_torch_build_is_cpu_only() -> None:
    """The standard environment must not resolve a CUDA-enabled Torch wheel."""
    assert version("torch").split("+")[0] == "2.13.0"
    assert torch.version.cuda is None


def test_pinned_genesis_distribution_is_installed() -> None:
    """The selected Genesis revision imports with the CPU-only Torch baseline."""
    assert version("genesis-world") == "1.2.2"
    assert import_module("genesis").__name__ == "genesis"
