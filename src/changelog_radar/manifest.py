"""Multi-project manifest loader for consolidated release digests."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProjectSpec:
    """Input target specification for a single project."""

    name: str
    path: Path
    source_format: str = "auto"
    from_version: str | None = None
    to_version: str | None = None


def parse_target_arg(raw: str) -> tuple[str | None, Path]:
    """Parse a CLI target argument of the form 'name=path' or 'path'.

    Handles Windows drive letters like 'C:\\path\\CHANGELOG.md' safely by only
    splitting on '=' when present.
    """
    if "=" in raw:
        name, raw_path = raw.split("=", 1)
        name = name.strip()
        raw_path = raw_path.strip()
        if not name or not raw_path:
            raise ValueError(f"Invalid target specification '{raw}'. Expected 'name=path'.")
        return name, Path(raw_path)
    return None, Path(raw.strip())


def load_manifest(manifest_path: str | Path) -> list[ProjectSpec]:
    """Load a multi-project JSON manifest file.

    Supported formats:
      - ``{"projects": [{"name": "...", "path": "...", "from": "...", "to": "..."}]}``
      - A top-level JSON list of project objects with the same keys (optional ``format``).
    Relative paths are resolved relative to the manifest file's directory.
    """
    path = Path(manifest_path)
    if not path.is_file():
        raise FileNotFoundError(f"Manifest file not found: {path}")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid manifest JSON in {path}: {exc}") from exc

    if isinstance(data, dict) and isinstance(data.get("projects"), list):
        items = data["projects"]
    elif isinstance(data, list):
        items = data
    else:
        raise ValueError("Manifest JSON must be a list or an object with a 'projects' list.")

    base_dir = path.parent
    specs: list[ProjectSpec] = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"Manifest entry #{idx + 1} must be a JSON object.")

        raw_item_path = item.get("path")
        if not isinstance(raw_item_path, str) or not raw_item_path.strip():
            raise ValueError(f"Manifest entry #{idx + 1} is missing a valid 'path' string.")

        resolved_path = Path(raw_item_path)
        if not resolved_path.is_absolute():
            resolved_path = (base_dir / resolved_path).resolve()

        name = str(item.get("name") or "").strip()
        if not name:
            name = (
                resolved_path.parent.name
                if resolved_path.stem.lower() in {"changelog", "releases"}
                else resolved_path.stem
            )

        fmt = str(item.get("format") or "auto").strip()
        from_ver = str(item["from"]).strip() if item.get("from") is not None else None
        to_ver = str(item["to"]).strip() if item.get("to") is not None else None

        specs.append(
            ProjectSpec(
                name=name,
                path=resolved_path,
                source_format=fmt,
                from_version=from_ver or None,
                to_version=to_ver or None,
            )
        )

    if not specs:
        raise ValueError(f"Manifest {path} contains no project entries.")

    return specs
