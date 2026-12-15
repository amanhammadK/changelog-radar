"""Parsers for Keep a Changelog Markdown files and GitHub Releases JSON payloads."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from changelog_radar.classifier import classify_entry
from changelog_radar.models import ChangeEntry, Release
from changelog_radar.semver import SemVer

# Markdown heading patterns
_ATX_H2_RE = re.compile(r"^\s*##(?!#)\s+(.+?)\s*#*\s*$")
_ATX_H3_PLUS_RE = re.compile(r"^\s*#{3,6}\s+(.+?)\s*#*\s*$")
_SETEXT_UNDERLINE_RE = re.compile(r"^\s*[-=]{3,}\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")

# Reference-style link definition: [1.2.3]: https://github.com/org/repo/compare/...
_REF_LINK_DEF_RE = re.compile(r"^\s*\[([^\]]+)\]:\s*(\S+)\s*$")

# Inline link inside release heading: [1.2.3](https://...)
_INLINE_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
# Bracketed version: [1.2.3] or [Unreleased]
_BRACKET_VER_RE = re.compile(r"\[([^\]]+)\]")
# ISO date anywhere in heading or ISO-8601 timestamp: 2025-04-12 or 2025-04-12T10:00:00Z
_ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
_YANKED_RE = re.compile(r"\[YANKED\]|\bYANKED\b", re.IGNORECASE)

# Bullet list line: captures leading indentation, bullet marker, and text
_BULLET_RE = re.compile(r"^(\s*)(?:[-*+]|\d+\.)\s+(.*)$")

# GitHub Release auto-generated boilerplate to ignore
_GH_NOISE_SECTION_RE = re.compile(r"^\s*(?:new\s+contributors?|contributors?)\s*$", re.IGNORECASE)
_GH_FULL_CHANGELOG_RE = re.compile(
    r"^\s*\*{0,2}full\s+changelog\*{0,2}\s*:\s*https?://", re.IGNORECASE
)
_GH_MADE_FIRST_CONTRIB_RE = re.compile(
    r"\bmade\s+their\s+first\s+contribution\s+in\b", re.IGNORECASE
)

# Cleanup trailing GitHub PR author attribution like "by @alice in https://github.com/o/r/pull/42"
_GH_PR_URL_RE = re.compile(r"\s+in\s+https?://github\.com/[^/\s]+/[^/\s]+/pull/(\d+)\s*$")


def _extract_heading_metadata(
    heading: str, ref_links: dict[str, str]
) -> tuple[str, SemVer | None, str | None, str | None, bool]:
    """Extract (version_raw, semver, date, url, yanked) from a release heading line."""
    text = heading.strip()
    yanked = bool(_YANKED_RE.search(text))
    text_no_yanked = _YANKED_RE.sub("", text).strip()

    date_match = _ISO_DATE_RE.search(text_no_yanked)
    release_date = date_match.group(1) if date_match else None

    url: str | None = None
    version_raw = ""

    inline_match = _INLINE_LINK_RE.search(text_no_yanked)
    if inline_match:
        version_raw = inline_match.group(1).strip()
        url = inline_match.group(2).strip()
    else:
        bracket_match = _BRACKET_VER_RE.search(text_no_yanked)
        if bracket_match:
            version_raw = bracket_match.group(1).strip()
            url = ref_links.get(version_raw.lower())
        else:
            # Strip date and separators to isolate version token
            candidate = _ISO_DATE_RE.sub("", text_no_yanked)
            candidate = re.sub(r"[\s\-–—/|()]+$", "", candidate)
            candidate = re.sub(r"^[\s\-–—/|()]+", "", candidate)
            version_raw = candidate.strip()
            url = ref_links.get(version_raw.lower())

    semver = SemVer.parse(version_raw, allow_embedded=True)
    if url is None and semver is not None:
        url = ref_links.get(semver.normalized.lower()) or ref_links.get(f"v{semver.normalized}")

    return version_raw, semver, release_date, url, yanked


def _normalize_github_bullet(text: str) -> str:
    """Convert trailing GitHub PR URL into concise '#123' reference while preserving meaning."""
    return _GH_PR_URL_RE.sub(r" (#\1)", text).strip()


def _parse_markdown_body(body: str, *, github_mode: bool = False) -> list[ChangeEntry]:
    """Parse sections and bullet entries from a release body into classified ChangeEntry items."""
    entries: list[ChangeEntry] = []
    current_section = ""
    skip_section = False
    in_fence = False

    # Each pending item is (indent, text, section)
    raw_items: list[tuple[int, str, str]] = []
    paragraph_lines: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph_lines
        if not paragraph_lines:
            return
        joined = " ".join(line.strip() for line in paragraph_lines if line.strip())
        paragraph_lines = []
        if not joined or _GH_FULL_CHANGELOG_RE.match(joined):
            return
        if github_mode:
            joined = _normalize_github_bullet(joined)
            if _GH_MADE_FIRST_CONTRIB_RE.search(joined):
                return
        raw_items.append((-1, joined, current_section))

    for raw_line in body.splitlines():
        if _FENCE_RE.match(raw_line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        stripped = raw_line.strip()
        if not stripped:
            flush_paragraph()
            continue

        if _REF_LINK_DEF_RE.match(raw_line):
            continue

        if github_mode and _GH_FULL_CHANGELOG_RE.match(stripped):
            continue

        # In GitHub release bodies, both ## and ### act as subsections inside a single release
        heading_match = _ATX_H3_PLUS_RE.match(raw_line)
        if heading_match is None and github_mode:
            heading_match = _ATX_H2_RE.match(raw_line)
        if heading_match:
            flush_paragraph()
            section_title = heading_match.group(1).strip()
            # Remove leading markdown formatting or emojis/symbols around heading text
            section_title = section_title.strip("*_ ")
            current_section = section_title
            skip_section = bool(github_mode and _GH_NOISE_SECTION_RE.match(section_title))
            continue

        if skip_section:
            continue

        bullet_match = _BULLET_RE.match(raw_line)
        if bullet_match:
            flush_paragraph()
            indent = len(bullet_match.group(1).replace("\t", "    "))
            text = bullet_match.group(2).strip()
            if github_mode:
                text = _normalize_github_bullet(text)
                if _GH_MADE_FIRST_CONTRIB_RE.search(text):
                    continue
            if text:
                raw_items.append((indent, text, current_section))
            continue

        # Continuation line for the previous bullet (indented non-bullet line)
        if raw_items and raw_items[-1][0] >= 0 and raw_line.startswith((" ", "\t")):
            prev_indent, prev_text, prev_section = raw_items[-1]
            raw_items[-1] = (prev_indent, f"{prev_text} {stripped}", prev_section)
            continue

        # Otherwise collect as prose paragraph (only used if release has prose without bullets)
        paragraph_lines.append(stripped)

    flush_paragraph()

    # Resolve parent-header bullets ending with ':' followed by indented sub-bullets
    resolved: list[tuple[str, str]] = []
    idx = 0
    while idx < len(raw_items):
        indent, text, section = raw_items[idx]
        if (
            indent >= 0
            and text.endswith(":")
            and idx + 1 < len(raw_items)
            and raw_items[idx + 1][0] > indent
            and raw_items[idx + 1][2] == section
        ):
            parent_prefix = text[:-1].strip()
            idx += 1
            while idx < len(raw_items) and raw_items[idx][0] > indent:
                sub_text = raw_items[idx][1]
                sub_section = raw_items[idx][2]
                combined = f"{parent_prefix}: {sub_text}" if parent_prefix else sub_text
                resolved.append((combined, sub_section))
                idx += 1
            continue

        resolved.append((text, section))
        idx += 1

    # Prefer bullet items if mixed with introductory prose sentences
    has_bullets = any(item[0] >= 0 for item in raw_items)
    if has_bullets:
        bullet_texts = {item[1] for item in raw_items if item[0] >= 0}
        filtered_resolved = [
            (text, sec) for text, sec in resolved if text in bullet_texts or ": " in text
        ]
        resolved = filtered_resolved

    for text, section in resolved:
        entries.append(classify_entry(text, section=section))

    return entries


def parse_keep_a_changelog(text: str, project: str = "project") -> list[Release]:
    """Parse a Keep a Changelog formatted Markdown document into Release objects."""
    lines = text.splitlines()

    # First pass: collect reference-style links at the bottom of the file
    ref_links: dict[str, str] = {}
    for line in lines:
        ref_match = _REF_LINK_DEF_RE.match(line)
        if ref_match:
            ref_links[ref_match.group(1).strip().lower()] = ref_match.group(2).strip()

    # Second pass: locate release headings (ATX ## or Setext underlined version headings)
    release_starts: list[tuple[int, int, str]] = []  # (heading_line, body_start_line, heading_text)
    in_fence = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue

        h2_match = _ATX_H2_RE.match(line)
        if h2_match:
            heading_text = h2_match.group(1).strip()
            ver_raw, semver, _, _, _ = _extract_heading_metadata(heading_text, ref_links)
            if semver is not None or ver_raw.lower() == "unreleased":
                release_starts.append((i, i + 1, heading_text))
            i += 1
            continue

        # Check Setext-style heading (line followed by ---- or ====)
        if (
            i + 1 < len(lines)
            and line.strip()
            and not line.lstrip().startswith(("#", "-", "*", "+"))
            and _SETEXT_UNDERLINE_RE.match(lines[i + 1])
        ):
            heading_text = line.strip()
            ver_raw, semver, _, _, _ = _extract_heading_metadata(heading_text, ref_links)
            if semver is not None or ver_raw.lower() == "unreleased":
                release_starts.append((i, i + 2, heading_text))
                i += 2
                continue

        i += 1

    releases: list[Release] = []
    for idx, (_, body_start, heading_text) in enumerate(release_starts):
        body_end = release_starts[idx + 1][0] if idx + 1 < len(release_starts) else len(lines)
        body_lines = lines[body_start:body_end]
        body_text = "\n".join(body_lines).strip()

        version_raw, semver, release_date, url, yanked = _extract_heading_metadata(
            heading_text, ref_links
        )
        entries = _parse_markdown_body(body_text, github_mode=False)
        releases.append(
            Release(
                project=project,
                version_raw=version_raw,
                version=semver,
                date=release_date,
                source_format="keep-a-changelog",
                url=url,
                prerelease=bool(semver and semver.is_prerelease),
                yanked=yanked,
                entries=entries,
                raw_body=body_text,
            )
        )

    return releases


def _normalize_iso_date(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    match = _ISO_DATE_RE.search(value)
    return match.group(1) if match else None


def parse_github_releases(
    payload: str | list[dict[str, Any]] | dict[str, Any],
    project: str = "project",
    *,
    include_drafts: bool = False,
) -> list[Release]:
    """Parse GitHub Releases API JSON (array, single object, or wrapper dict)."""
    data: Any
    if isinstance(payload, str):
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid GitHub Releases JSON: {exc}") from exc
    else:
        data = payload

    resolved_project = project
    items: list[Any]
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        if "releases" in data and isinstance(data["releases"], list):
            items = data["releases"]
            if isinstance(data.get("project"), str) and project == "project":
                resolved_project = data["project"]
        elif "tag_name" in data or "name" in data:
            items = [data]
        else:
            raise ValueError(
                "GitHub Releases JSON object must contain 'releases' list or 'tag_name' field."
            )
    else:
        raise ValueError("GitHub Releases JSON must be a list of release objects or an object.")

    releases: list[Release] = []
    for raw_item in items:
        if not isinstance(raw_item, dict):
            raise ValueError("Each entry in GitHub Releases JSON must be an object.")

        if raw_item.get("draft") and not include_drafts:
            continue

        tag_name = str(raw_item.get("tag_name") or "").strip()
        release_name = str(raw_item.get("name") or "").strip()
        version_raw = tag_name or release_name
        if not version_raw:
            continue

        semver = SemVer.parse(tag_name) if tag_name else None
        if semver is None and release_name:
            semver = SemVer.parse(release_name, allow_embedded=True)
        if semver is None and tag_name:
            semver = SemVer.parse(tag_name, allow_embedded=True)

        body = str(raw_item.get("body") or "")
        date = _normalize_iso_date(raw_item.get("published_at")) or _normalize_iso_date(
            raw_item.get("created_at")
        )
        url = raw_item.get("html_url") or raw_item.get("url")
        url_str = str(url) if isinstance(url, str) and url.strip() else None
        prerelease = bool(raw_item.get("prerelease")) or bool(semver and semver.is_prerelease)

        entries = _parse_markdown_body(body, github_mode=True)
        releases.append(
            Release(
                project=resolved_project,
                version_raw=version_raw,
                version=semver,
                date=date,
                source_format="github-releases",
                url=url_str,
                prerelease=prerelease,
                yanked=False,
                entries=entries,
                raw_body=body,
            )
        )

    return releases


def infer_project_name(path: Path) -> str:
    """Derive a readable project name from a changelog or releases file path."""
    generic_stems = {
        "changelog",
        "changes",
        "history",
        "releases",
        "release_notes",
        "release-notes",
        "github_releases",
        "github-releases",
    }
    stem = path.stem
    if stem.lower() in generic_stems and path.parent.name:
        return path.parent.name
    return stem or "project"


def detect_source_format(path: Path, content: str) -> str:
    """Detect whether input is 'github-releases' JSON or 'keep-a-changelog' Markdown."""
    suffix = path.suffix.lower()
    if suffix == ".json":
        return "github-releases"
    if suffix in {".md", ".markdown", ".rst", ".txt"}:
        return "keep-a-changelog"
    stripped = content.lstrip()
    if stripped.startswith(("{", "[")):
        return "github-releases"
    return "keep-a-changelog"


def load_releases(
    path: str | Path,
    *,
    project: str | None = None,
    source_format: str = "auto",
    include_drafts: bool = False,
) -> list[Release]:
    """Load and parse releases from a CHANGELOG.md or GitHub Releases JSON file."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Input file not found: {file_path}")

    content = file_path.read_text(encoding="utf-8")
    resolved_project = project or infer_project_name(file_path)

    fmt = source_format.lower().strip()
    if fmt == "auto":
        fmt = detect_source_format(file_path, content)

    if fmt in {"github", "github-releases", "json"}:
        return parse_github_releases(
            content, project=resolved_project, include_drafts=include_drafts
        )
    if fmt in {"changelog", "keep-a-changelog", "markdown", "md"}:
        return parse_keep_a_changelog(content, project=resolved_project)

    raise ValueError(f"Unsupported input format '{source_format}'. Use auto, markdown, or json.")
