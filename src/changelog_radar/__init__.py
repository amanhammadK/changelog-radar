"""changelog-radar: Keep a Changelog & GitHub Releases parser, classifier, and digest CLI."""

from changelog_radar.analyzer import (
    analyze_project,
    build_upgrade_brief,
    detect_semver_violations,
    filter_releases_by_range,
)
from changelog_radar.classifier import classify_entry, extract_references
from changelog_radar.manifest import ProjectSpec, load_manifest
from changelog_radar.models import (
    ChangeCategory,
    ChangeEntry,
    ProjectReport,
    Release,
    SemVerViolation,
    UpgradeBrief,
)
from changelog_radar.parsers import (
    load_releases,
    parse_github_releases,
    parse_keep_a_changelog,
)
from changelog_radar.reporters import (
    render_check_text,
    render_json,
    render_markdown,
)
from changelog_radar.semver import SemVer, parse_semver

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ChangeCategory",
    "ChangeEntry",
    "ProjectReport",
    "ProjectSpec",
    "Release",
    "SemVer",
    "SemVerViolation",
    "UpgradeBrief",
    "analyze_project",
    "build_upgrade_brief",
    "classify_entry",
    "detect_semver_violations",
    "extract_references",
    "filter_releases_by_range",
    "load_manifest",
    "load_releases",
    "parse_github_releases",
    "parse_keep_a_changelog",
    "parse_semver",
    "render_check_text",
    "render_json",
    "render_markdown",
]
