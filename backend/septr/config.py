"""Configuration loading for SEPTR enrichment and services."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


def load_yaml(path: str | Path) -> dict[str, Any]:
    """Load a YAML configuration file.

    Args:
        path: Filesystem path to a YAML file.

    Returns:
        Parsed dictionary (empty if file missing).
    """

    file_path = Path(path)
    if not file_path.is_file():
        logger.warning("Config file not found: %s", file_path)
        return {}
    with file_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config root must be a mapping: {file_path}")
    return data


def load_config(*names: str, config_dir: str | Path | None = None) -> dict[str, Any]:
    """Load and shallow-merge named YAML configs from the config directory.

    Args:
        *names: Config file stems (e.g. ``identity``, ``site``).
        config_dir: Optional override directory.

    Returns:
        Merged configuration dictionary keyed by config name.
    """

    root = Path(config_dir) if config_dir else DEFAULT_CONFIG_DIR
    merged: dict[str, Any] = {}
    for name in names:
        path = root / f"{name}.yaml"
        merged[name] = load_yaml(path)
        logger.debug("Loaded config %s from %s", name, path)
    return merged
