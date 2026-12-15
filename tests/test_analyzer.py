"""Tests for SemVer violation detection, version range filtering, and multi-project analysis."""

from __future__ import annotations

import pytest

from changelog_radar.analyzer import (
    analyze_project,
    build_upgrade_brief,
    detect_semver_violations,
    filter_releases_by_range,
)
from changelog_radar.parsers import parse_keep_a_changelog

TIMELINE_MD = """\
## [2.0.0] - 2026-06-01
### Breaking Changes
- Removed deprecated v1 endpoints

## [1.3.0] - 2026-04-01
### Changed
- BREAKING: Changed default timeout from 30s to 5s

## [1.2.1] - 2026-02-15
### Fixed
- Fix null pointer crash in parser

## [1.2.0] - 2026-01-10
### Added
- Add batch ingestion API

## [1.2.0-rc.1] - 2026-01-03
### Added
- Release candidate for batch ingestion
"""


def test_detect_semver_violations_minor_breaking_vs_major_breaking() -> None:
    releases = parse_keep_a_changelog(TIMELINE_MD, project="svc")
    violations = detect_semver_violations(releases)

    # Only 1.3.0 (minor bump with breaking change) should be flagged; 2.0.0 is a legal major bump.
    assert len(violations) == 1
    v = violations[0]
    assert v.version == "1.3.0"
    assert v.previous_version == "1.2.1"
    assert v.bump_type == "minor"
    assert v.severity == "error"
    assert len(v.breaking_entries) == 1


def test_detect_semver_violations_zero_major_warning_vs_strict() -> None:
    md = """\
## [0.2.0] - 2026-02-01
### Breaking Changes
- Renamed `run()` to `execute()`

## [0.1.0] - 2026-01-01
### Added
- Initial prototype
"""
    releases = parse_keep_a_changelog(md, project="proto")

    default_violations = detect_semver_violations(releases, strict_zero_major=False)
    assert len(default_violations) == 1
    assert default_violations[0].severity == "warning"

    strict_violations = detect_semver_violations(releases, strict_zero_major=True)
    assert len(strict_violations) == 1
    assert strict_violations[0].severity == "error"


def test_filter_releases_by_range_semantics() -> None:
    releases = parse_keep_a_changelog(TIMELINE_MD, project="svc")

    # Default upgrade window: (1.2.0, 2.0.0] excludes 1.2.0 and prereleases
    window = filter_releases_by_range(releases, from_version="1.2.0", to_version="2.0.0")
    assert [r.version_label for r in window] == ["2.0.0", "1.3.0", "1.2.1"]

    # Inclusive lower bound
    inclusive = filter_releases_by_range(
        releases, from_version="1.2.0", to_version="1.3.0", include_from=True
    )
    assert [r.version_label for r in inclusive] == ["1.3.0", "1.2.1", "1.2.0"]

    # Prereleases included on demand
    with_pre = filter_releases_by_range(
        releases, from_version="1.0.0", to_version="1.2.0", include_prereleases=True
    )
    assert [r.version_label for r in with_pre] == ["1.2.0", "1.2.0-rc.1"]


def test_filter_releases_invalid_range_raises() -> None:
    releases = parse_keep_a_changelog(TIMELINE_MD, project="svc")
    with pytest.raises(ValueError, match="Invalid --from"):
        filter_releases_by_range(releases, from_version="bad")
    with pytest.raises(ValueError, match="greater than --to"):
        filter_releases_by_range(releases, from_version="2.0.0", to_version="1.2.0")


def test_analyze_project_scopes_violations_after_full_timeline_check() -> None:
    releases = parse_keep_a_changelog(TIMELINE_MD, project="svc")
    # Even though 1.2.1 is excluded by --from 1.2.1, analyzer knows 1.3.0 followed 1.2.1
    report = analyze_project(
        releases,
        project="svc",
        source="CHANGELOG.md",
        from_version="1.2.1",
        to_version="1.3.0",
    )
    assert [r.version_label for r in report.releases] == ["1.3.0"]
    assert len(report.violations) == 1
    assert report.violations[0].previous_version == "1.2.1"
    assert report.risk_level == "critical"


def test_build_upgrade_brief_aggregates_multiple_projects() -> None:
    r1 = parse_keep_a_changelog(TIMELINE_MD, project="core-api")
    r2 = parse_keep_a_changelog(
        "## [1.0.1] - 2026-05-01\n### Security\n- Fix XSS in template rendering (CVE-2026-7777)\n",
        project="web-ui",
    )
    p1 = analyze_project(
        r1, project="core-api", source="core/CHANGELOG.md", from_version="1.2.0", to_version="2.0.0"
    )
    p2 = analyze_project(r2, project="web-ui", source="ui/CHANGELOG.md")
    brief = build_upgrade_brief([p1, p2])

    assert brief.total_releases == 4
    assert brief.error_violations == 1
    assert brief.category_totals["breaking_total"] == 2
    assert brief.category_totals["security_total"] == 1
    assert brief.overall_risk == "critical"
