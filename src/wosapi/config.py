from __future__ import annotations

import configparser
from pathlib import Path


def resolve_config_path(config_path: str | None = None) -> Path:
    if config_path:
        path = Path(config_path).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")
        return path

    candidate_paths = [
        Path.cwd() / "configs" / "config.ini",
        Path.cwd() / "config.ini",
        Path(__file__).resolve().parents[2] / "configs" / "config.ini",
    ]
    for path in candidate_paths:
        if path.exists():
            return path

    raise FileNotFoundError(
        "No config.ini found. Checked: " + ", ".join(str(p) for p in candidate_paths)
    )


def load_config(config_path: str | None = None) -> configparser.ConfigParser:
    path = resolve_config_path(config_path)
    config = configparser.ConfigParser()
    if not config.read(path, encoding="utf-8"):
        raise RuntimeError(f"Failed to read config file: {path}")
    return config
