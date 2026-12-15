"""Version range filtering, SemVer violation detection, and multi-project analysis."""

from __future__ import annotations

from changelog_radar.models import (
    CATEGORY_ORDER,
    ChangeCategory,
    ProjectReport,
    Release,
    RiskLevel,
    SemVerViolation,
    UpgradeBrief,
)
from changelog_radar.semver import SemVer

_RISK_RANK: dict[RiskLevel, int] = {
    "none": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def detect_semver_violations(
    releases: list[Release],
    *,
    strict_zero_major: bool = False,
) -> list[SemVerViolation]:
    """Detect breaking changes introduced in minor or patch releases.

    Evaluates non-yanked stable SemVer releases in ascending version order.
    For versions >= 1.0.0, a breaking change in a minor or patch release is
    recorded as an ``error``. For 0.x.y releases (initial development per
    SemVer 2.0.0 clause 4), it is recorded as a ``warning`` unless
    ``strict_zero_major=True``.
    """
    stable = [
        rel for rel in releases if rel.version is not None and not rel.prerelease and not rel.yanked
    ]
    # Deduplicate by normalized SemVer (keep first occurrence) and sort ascending
    deduped: dict[SemVer, Release] = {}
    for rel in stable:
        assert rel.version is not None
        if rel.version not in deduped:
            deduped[rel.version] = rel

    ordered = [deduped[ver] for ver in sorted(deduped)]
    violations: list[SemVerViolation] = []

    for prev_rel, curr_rel in zip(ordered, ordered[1:], strict=False):
        assert prev_rel.version is not None
        assert curr_rel.version is not None
        bump = curr_rel.version.bump_type_from(prev_rel.version)
        if bump not in ("minor", "patch"):
            continue

        breaking_entries = tuple(entry for entry in curr_rel.entries if entry.is_breaking)
        if not breaking_entries:
            continue

        if curr_rel.version.major == 0 and not strict_zero_major:
            severity = "warning"
            reason = (
                f"Breaking change in 0.x {bump} release {curr_rel.version.normalized} "
                f"(after {prev_rel.version.normalized}); SemVer 0.x allows instability, "
                "but downstream users may break unexpectedly."
            )
        else:
            severity = "error"
            reason = (
                f"SemVer violation: breaking change shipped in {bump} release "
                f"{curr_rel.version.normalized} (previous: {prev_rel.version.normalized}); "
                "expected a major version bump."
            )

        violations.append(
            SemVerViolation(
                project=curr_rel.project,
                version=curr_rel.version.normalized,
                previous_version=prev_rel.version.normalized,
                bump_type=bump,
                severity=severity,
                reason=reason,
                breaking_entries=breaking_entries,
            )
        )

    return violations


def filter_releases_by_range(
    releases: list[Release],
    *,
    from_version: str | None = None,
    to_version: str | None = None,
    include_from: bool = False,
    include_prereleases: bool = False,
    include_unreleased: bool = False,
) -> list[Release]:
    """Filter releases to an upgrade window (default: ``from_version < v <= to_version``)."""
    from_sv: SemVer | None = None
    to_sv: SemVer | None = None

    if from_version is not None:
        from_sv = SemVer.parse(from_version)
        if from_sv is None:
            raise ValueError(f"Invalid --from SemVer version: '{from_version}'")

    if to_version is not None:
        to_sv = SemVer.parse(to_version)
        if to_sv is None:
            raise ValueError(f"Invalid --to SemVer version: '{to_version}'")

    if from_sv is not None and to_sv is not None and from_sv > to_sv:
        raise ValueError(
            f"Invalid version range: --from ({from_sv.normalized}) "
            f"is greater than --to ({to_sv.normalized})."
        )

    selected_versioned: list[Release] = []
    selected_unreleased: list[Release] = []

    for rel in releases:
        if rel.version is None:
            if include_unreleased and from_sv is None and to_sv is None:
                selected_unreleased.append(rel)
            continue

        if rel.prerelease and not include_prereleases:
            # Always allow a prerelease if explicitly targeted by --from or --to
            explicitly_targeted = (from_sv is not None and rel.version == from_sv) or (
                to_sv is not None and rel.version == to_sv
            )
            if not explicitly_targeted:
                continue

        if from_sv is not None:
            if include_from:
                if rel.version < from_sv:
                    continue
            else:
                if rel.version <= from_sv:
                    continue

        if to_sv is not None and rel.version > to_sv:
            continue

        selected_versioned.append(rel)

    # Sort newest first so upgrade briefs highlight the latest changes first
    selected_versioned.sort(key=lambda r: r.version, reverse=True)  # type: ignore[arg-type, return-value]
    return selected_unreleased + selected_versioned


def compute_counts(releases: list[Release]) -> dict[str, int]:
    """Compute per-category entry counts plus total breaking and security counts."""
    counts: dict[str, int] = {cat.value: 0 for cat in CATEGORY_ORDER}
    breaking_total = 0
    security_total = 0

    for rel in releases:
        for entry in rel.entries:
            counts[entry.category.value] += 1
            if entry.is_breaking:
                breaking_total += 1
            if entry.is_security:
                security_total += 1

    counts["breaking_total"] = breaking_total
    counts["security_total"] = security_total
    return counts


def compute_risk_level(counts: dict[str, int], violations: list[SemVerViolation]) -> RiskLevel:
    """Determine upgrade risk level from entry counts and SemVer violations."""
    error_violations = sum(1 for v in violations if v.severity == "error")
    breaking = counts.get("breaking_total", 0)
    security = counts.get("security_total", 0)
    deprecations = counts.get(ChangeCategory.DEPRECATION.value, 0)
    total_entries = sum(counts.get(cat.value, 0) for cat in CATEGORY_ORDER)

    if error_violations > 0 or (breaking > 0 and security > 0):
        return "critical"
    if breaking > 0 or security > 0:
        return "high"
    if deprecations > 0 or total_entries >= 10:
        return "medium"
    if total_entries > 0:
        return "low"
    return "none"


def analyze_project(
    releases: list[Release],
    *,
    project: str,
    source: str,
    from_version: str | None = None,
    to_version: str | None = None,
    include_from: bool = False,
    include_prereleases: bool = False,
    include_unreleased: bool = False,
    strict_zero_major: bool = False,
) -> ProjectReport:
    """Analyze a single project's releases across an optional version range."""
    # Detect violations on the full timeline first so previous versions outside
    # the selected range are still accurately resolved.
    all_violations = detect_semver_violations(releases, strict_zero_major=strict_zero_major)

    filtered = filter_releases_by_range(
        releases,
        from_version=from_version,
        to_version=to_version,
        include_from=include_from,
        include_prereleases=include_prereleases,
        include_unreleased=include_unreleased,
    )

    in_range_versions = {rel.version.normalized for rel in filtered if rel.version is not None}
    scoped_violations = [v for v in all_violations if v.version in in_range_versions]
    # Present newest violations first to match release ordering
    scoped_violations.sort(
        key=lambda v: SemVer.parse(v.version) or SemVer(0, 0, 0),
        reverse=True,
    )

    counts = compute_counts(filtered)
    risk_level = compute_risk_level(counts, scoped_violations)

    normalized_from = SemVer.parse(from_version).normalized if from_version else None  # type: ignore[union-attr]
    normalized_to = SemVer.parse(to_version).normalized if to_version else None  # type: ignore[union-attr]

    return ProjectReport(
        project=project,
        source=source,
        releases=filtered,
        from_version=normalized_from,
        to_version=normalized_to,
        violations=scoped_violations,
        counts=counts,
        risk_level=risk_level,
    )


def build_upgrade_brief(reports: list[ProjectReport]) -> UpgradeBrief:
    """Consolidate one or more ProjectReport objects into an UpgradeBrief."""
    category_totals: dict[str, int] = {cat.value: 0 for cat in CATEGORY_ORDER}
    category_totals["breaking_total"] = 0
    category_totals["security_total"] = 0

    total_releases = 0
    total_entries = 0
    error_violations = 0
    warning_violations = 0
    overall_risk: RiskLevel = "none"

    for report in reports:
        total_releases += len(report.releases)
        for cat in CATEGORY_ORDER:
            val = report.counts.get(cat.value, 0)
            category_totals[cat.value] += val
            total_entries += val
        category_totals["breaking_total"] += report.counts.get("breaking_total", 0)
        category_totals["security_total"] += report.counts.get("security_total", 0)

        for violation in report.violations:
            if violation.severity == "error":
                error_violations += 1
            else:
                warning_violations += 1

        if _RISK_RANK[report.risk_level] > _RISK_RANK[overall_risk]:
            overall_risk = report.risk_level

    return UpgradeBrief(
        projects=reports,
        total_releases=total_releases,
        total_entries=total_entries,
        total_violations=error_violations + warning_violations,
        error_violations=error_violations,
        warning_violations=warning_violations,
        overall_risk=overall_risk,
        category_totals=category_totals,
    )
