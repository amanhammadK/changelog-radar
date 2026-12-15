"""Core data structures for changelog parsing, classification, and reporting."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal

from changelog_radar.semver import SemVer

SourceFormat = Literal["keep-a-changelog", "github-releases"]
Severity = Literal["error", "warning"]
RiskLevel = Literal["none", "low", "medium", "high", "critical"]


class ChangeCategory(str, Enum):
    """Canonical classification buckets for changelog entries."""

    BREAKING = "breaking"
    SECURITY = "security"
    DEPRECATION = "deprecation"
    FEATURE = "feature"
    BUGFIX = "bugfix"
    OTHER = "other"


CATEGORY_ORDER: tuple[ChangeCategory, ...] = (
    ChangeCategory.BREAKING,
    ChangeCategory.SECURITY,
    ChangeCategory.DEPRECATION,
    ChangeCategory.FEATURE,
    ChangeCategory.BUGFIX,
    ChangeCategory.OTHER,
)


@dataclass(frozen=True)
class ChangeEntry:
    """A single normalized and classified release note entry."""

    text: str
    category: ChangeCategory
    section: str = ""
    is_breaking: bool = False
    is_security: bool = False
    confidence: float = 0.8
    matched_rules: tuple[str, ...] = ()
    references: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "category": self.category.value,
            "section": self.section,
            "is_breaking": self.is_breaking,
            "is_security": self.is_security,
            "confidence": round(self.confidence, 2),
            "matched_rules": list(self.matched_rules),
            "references": list(self.references),
        }


@dataclass
class Release:
    """A single versioned release parsed from a changelog or GitHub Releases payload."""

    project: str
    version_raw: str
    version: SemVer | None
    date: str | None = None
    source_format: SourceFormat = "keep-a-changelog"
    url: str | None = None
    prerelease: bool = False
    yanked: bool = False
    entries: list[ChangeEntry] = field(default_factory=list)
    raw_body: str = ""

    @property
    def version_label(self) -> str:
        return self.version.normalized if self.version is not None else self.version_raw

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.project,
            "version": self.version_label,
            "version_raw": self.version_raw,
            "date": self.date,
            "source_format": self.source_format,
            "url": self.url,
            "prerelease": self.prerelease,
            "yanked": self.yanked,
            "entries": [entry.to_dict() for entry in self.entries],
        }


@dataclass(frozen=True)
class SemVerViolation:
    """A detected Semantic Versioning violation where a breaking change shipped in minor/patch."""

    project: str
    version: str
    previous_version: str
    bump_type: str
    severity: Severity
    reason: str
    breaking_entries: tuple[ChangeEntry, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.project,
            "version": self.version,
            "previous_version": self.previous_version,
            "bump_type": self.bump_type,
            "severity": self.severity,
            "reason": self.reason,
            "breaking_entries": [entry.to_dict() for entry in self.breaking_entries],
        }


@dataclass
class ProjectReport:
    """Consolidated analysis for one project across a requested version range."""

    project: str
    source: str
    releases: list[Release]
    from_version: str | None
    to_version: str | None
    violations: list[SemVerViolation]
    counts: dict[str, int]
    risk_level: RiskLevel

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.project,
            "source": self.source,
            "from_version": self.from_version,
            "to_version": self.to_version,
            "release_count": len(self.releases),
            "counts": dict(self.counts),
            "risk_level": self.risk_level,
            "violations": [v.to_dict() for v in self.violations],
            "releases": [r.to_dict() for r in self.releases],
        }


@dataclass
class UpgradeBrief:
    """Multi-project consolidated upgrade brief."""

    projects: list[ProjectReport]
    total_releases: int
    total_entries: int
    total_violations: int
    error_violations: int
    warning_violations: int
    overall_risk: RiskLevel
    category_totals: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": {
                "project_count": len(self.projects),
                "total_releases": self.total_releases,
                "total_entries": self.total_entries,
                "total_violations": self.total_violations,
                "error_violations": self.error_violations,
                "warning_violations": self.warning_violations,
                "overall_risk": self.overall_risk,
                "category_totals": dict(self.category_totals),
            },
            "projects": [project.to_dict() for project in self.projects],
        }
