"""Tests for Keep a Changelog and GitHub Releases JSON parsers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from changelog_radar.models import ChangeCategory
from changelog_radar.parsers import (
    load_releases,
    parse_github_releases,
    parse_keep_a_changelog,
)

SAMPLE_CHANGELOG = """\
# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added
- Draft work in progress

## [2.0.0] - 2026-04-15

### Breaking Changes
- API updates:
  - Removed the deprecated `/v1/tokens` endpoint (#210)
  - Changed the default response format from XML to JSON

### Security
- Sanitize redirect URLs to prevent open redirect (CVE-2026-4410)

## [1.3.0] - 2026-02-01

### Added
- Add `--timeout` CLI flag with
  per-request override support (#180)

### Deprecated
- Deprecated `legacy_mode` option; scheduled for removal in 2.0.0

### Fixed
- Fix crash when configuration file is empty (#175)

## [1.2.1] - 2025-11-10 [YANKED]

### Fixed
- Hotfix for broken packaging

## [1.2.0] - 2025-10-01

### Added
- Initial stable webhook receiver

[2.0.0]: https://github.com/example/core/compare/v1.3.0...v2.0.0
[1.3.0]: https://github.com/example/core/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/example/core/releases/tag/v1.2.0
"""


def test_parse_keep_a_changelog_full_structure() -> None:
    releases = parse_keep_a_changelog(SAMPLE_CHANGELOG, project="core")
    assert len(releases) == 5

    unreleased = releases[0]
    assert unreleased.version is None
    assert unreleased.version_raw == "Unreleased"

    v2 = releases[1]
    assert v2.version_label == "2.0.0"
    assert v2.date == "2026-04-15"
    assert v2.url == "https://github.com/example/core/compare/v1.3.0...v2.0.0"
    assert len(v2.entries) == 3
    assert [e.category for e in v2.entries] == [
        ChangeCategory.BREAKING,
        ChangeCategory.BREAKING,
        ChangeCategory.SECURITY,
    ]
    assert "API updates: Removed the deprecated `/v1/tokens` endpoint (#210)" in v2.entries[0].text

    v13 = releases[2]
    assert v13.version_label == "1.3.0"
    assert "per-request override support (#180)" in v13.entries[0].text

    yanked = releases[3]
    assert yanked.version_label == "1.2.1"
    assert yanked.yanked is True


def test_parse_keep_a_changelog_ignores_fenced_headings() -> None:
    md = """\
## 1.0.0 - 2025-01-01

### Added
- Support markdown snippets

```markdown
## 9.9.9 - 2099-01-01
### Breaking Changes
- Fake heading inside code fence
```
"""
    releases = parse_keep_a_changelog(md, project="docs")
    assert len(releases) == 1
    assert releases[0].version_label == "1.0.0"
    assert len(releases[0].entries) == 1


def test_parse_keep_a_changelog_setext_headings() -> None:
    md = """\
1.1.0 (2025-06-20)
------------------
- Fix memory leak during shutdown

1.0.0 (2025-05-01)
------------------
- Add initial parser
"""
    releases = parse_keep_a_changelog(md, project="legacy")
    assert [r.version_label for r in releases] == ["1.1.0", "1.0.0"]
    assert releases[0].date == "2025-06-20"
    assert releases[0].entries[0].category == ChangeCategory.BUGFIX


def test_parse_github_releases_json_and_noise_filtering() -> None:
    payload = [
        {
            "tag_name": "v2.1.0",
            "name": "v2.1.0",
            "published_at": "2026-05-02T14:30:00Z",
            "html_url": "https://github.com/acme/sdk/releases/tag/v2.1.0",
            "prerelease": False,
            "draft": False,
            "body": (
                "## What's Changed\n"
                "* feat: add async retry helper by @dev1 in https://github.com/acme/sdk/pull/51\n"
                "* fix!: rename config field `host` to `base_url` by @dev2 in https://github.com/acme/sdk/pull/52\n\n"
                "## New Contributors\n"
                "* @newbie made their first contribution in https://github.com/acme/sdk/pull/53\n\n"
                "**Full Changelog**: https://github.com/acme/sdk/compare/v2.0.0...v2.1.0"
            ),
        },
        {
            "tag_name": "v2.2.0-draft",
            "draft": True,
            "body": "- Draft item",
        },
    ]

    releases = parse_github_releases(json.dumps(payload), project="sdk")
    assert len(releases) == 1
    rel = releases[0]
    assert rel.version_label == "2.1.0"
    assert rel.date == "2026-05-02"
    assert rel.source_format == "github-releases"
    assert len(rel.entries) == 2
    assert rel.entries[0].category == ChangeCategory.FEATURE
    assert "(#51)" in rel.entries[0].text
    assert rel.entries[1].category == ChangeCategory.BREAKING
    assert rel.entries[1].is_breaking is True

    with_drafts = parse_github_releases(payload, project="sdk", include_drafts=True)
    assert len(with_drafts) == 2


def test_parse_github_releases_malformed_inputs() -> None:
    with pytest.raises(ValueError, match="Invalid GitHub Releases JSON"):
        parse_github_releases("{broken json")

    with pytest.raises(ValueError, match="must contain 'releases' list"):
        parse_github_releases({"unexpected": 123})

    with pytest.raises(ValueError, match="must be a list"):
        parse_github_releases('"just a string"')


def test_load_releases_autodetects_format_and_project_name(tmp_path: Path) -> None:
    repo_dir = tmp_path / "billing-api"
    repo_dir.mkdir()
    changelog = repo_dir / "CHANGELOG.md"
    changelog.write_text(
        "## [1.0.0] - 2026-01-01\n### Added\n- Initial release\n", encoding="utf-8"
    )

    releases = load_releases(changelog)
    assert len(releases) == 1
    assert releases[0].project == "billing-api"
    assert releases[0].source_format == "keep-a-changelog"

    with pytest.raises(FileNotFoundError):
        load_releases(tmp_path / "missing.md")
