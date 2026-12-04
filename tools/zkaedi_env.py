#!/usr/bin/env python3
"""Portable WSL / host environment path resolution for ZKAEDI Core workers."""

from __future__ import annotations

import os
import shlex
from typing import Sequence

WSL_PYTHON = os.environ.get("ZKAEDI_WSL_PYTHON", "$HOME/.venv/bin/python")
WSL_TRITON_INCLUDE = os.environ.get(
    "ZKAEDI_WSL_TRITON_INCLUDE",
    "$HOME/.local/py314-dev/usr/include:$HOME/.local/py314-dev/usr/include/python3.14",
)
WSL_NODE = os.environ.get("ZKAEDI_WSL_NODE", "$HOME/.local/bin/node")


def _double_quote_preserving_home(expr: str) -> str:
    escaped = expr.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def wsl_python_bash_cmd(
    script_wsl: str,
    extra_args: Sequence[str] | None = None,
    *,
    with_triton_include: bool = False,
) -> list[str]:
    """Build a WSL bash command invoking WSL_PYTHON with $HOME expansion intact."""
    parts: list[str] = []
    if with_triton_include:
        parts.append(f"C_INCLUDE_PATH={_double_quote_preserving_home(WSL_TRITON_INCLUDE)}")
    parts.append(_double_quote_preserving_home(WSL_PYTHON))
    parts.append(shlex.quote(script_wsl))
    for arg in extra_args or ():
        parts.append(shlex.quote(str(arg)))
    return ["wsl", "bash", "-c", " ".join(parts)]


def wsl_node_bash_cmd(
    script_wsl: str,
    extra_args: Sequence[str] | None = None,
) -> list[str]:
    """Build a WSL bash command invoking WSL_NODE with $HOME expansion intact."""
    parts: list[str] = [_double_quote_preserving_home(WSL_NODE), shlex.quote(script_wsl)]
    for arg in extra_args or ():
        parts.append(shlex.quote(str(arg)))
    return ["wsl", "bash", "-c", " ".join(parts)]
