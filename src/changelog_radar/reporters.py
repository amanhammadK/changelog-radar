"""Markdown, JSON, and plain-text report renderers for upgrade briefs and audits."""

from __future__ import annotations

import json

from changelog_radar.models import (
    ChangeCategory,
    ProjectReport,
    Release,
    SemVerViolation,
    UpgradeBrief,
)

_CATEGORY_LABELS: dict[ChangeCategory, str] = {
    ChangeCategory.BREAKING: "Breaking Changes",
    ChangeCategory.SECURITY: "Security Fixes",
    ChangeCategory.DEPRECATION: "Deprecations",
    ChangeCategory.FEATURE: "New Features",
    ChangeCategory.BUGFIX: "Bug Fixes",
    ChangeCategory.OTHER: "Other Changes",
}


def _format_range(report: ProjectReport) -> str:
    if report.from_version and report.to_version:
        return f"{report.from_version} -> {report.to_version}"
    if report.from_version:
        return f"> {report.from_version}"
    if report.to_version:
        return f"<= {report.to_version}"
    return "all"


def render_json(brief: UpgradeBrief, *, indent: int = 2) -> str:
    """Serialize an UpgradeBrief as formatted JSON."""
    return json.dumps(brief.to_dict(), indent=indent, ensure_ascii=False) + "\n"


def render_markdown(brief: UpgradeBrief) -> str:
    """Render a consolidated multi-project upgrade brief in Markdown."""
    lines: list[str] = []
    lines.append("# Upgrade Brief")
    lines.append("")
    lines.append(
        f"- **Projects analyzed:** {len(brief.projects)}\n"
        f"- **Releases in range:** {brief.total_releases}\n"
        f"- **Classified entries:** {brief.total_entries}\n"
        f"- **SemVer violations:** {brief.error_violations} error(s), "
        f"{brief.warning_violations} warning(s)\n"
        f"- **Overall upgrade risk:** `{brief.overall_risk.upper()}`"
    )
    lines.append("")

    # Overview table
    lines.append("## Summary")
    lines.append("")
    lines.append(
        "| Project | Range | Releases | Breaking | Security | Deprecations | "
        "Features | Fixes | Violations | Risk |"
    )
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for proj in brief.projects:
        c = proj.counts
        lines.append(
            f"| {proj.project} | {_format_range(proj)} | {len(proj.releases)} | "
            f"{c.get('breaking_total', 0)} | {c.get('security_total', 0)} | "
            f"{c.get('deprecation', 0)} | {c.get('feature', 0)} | "
            f"{c.get('bugfix', 0)} | {len(proj.violations)} | "
            f"`{proj.risk_level.upper()}` |"
        )
    lines.append("")

    # Consolidated SemVer violations section
    all_violations: list[SemVerViolation] = [
        violation for proj in brief.projects for violation in proj.violations
    ]
    if all_violations:
        lines.append("## SemVer Violations")
        lines.append("")
        for v in all_violations:
            lines.append(
                f"- **[{v.severity.upper()}] `{v.project}` {v.version}** "
                f"(from `{v.previous_version}`, {v.bump_type} bump): {v.reason}"
            )
            for entry in v.breaking_entries:
                lines.append(f"  - {entry.text}")
        lines.append("")

    # Consolidated breaking changes across all projects
    breaking_items: list[tuple[str, str, str]] = []
    security_items: list[tuple[str, str, str, tuple[str, ...]]] = []
    for proj in brief.projects:
        for rel in proj.releases:
            for entry in rel.entries:
                if entry.is_breaking:
                    breaking_items.append((proj.project, rel.version_label, entry.text))
                if entry.is_security:
                    security_items.append(
                        (proj.project, rel.version_label, entry.text, entry.references)
                    )

    if breaking_items:
        lines.append("## Breaking Changes")
        lines.append("")
        for project_name, version, text in breaking_items:
            lines.append(f"- **`{project_name}` {version}**: {text}")
        lines.append("")

    if security_items:
        lines.append("## Security Fixes")
        lines.append("")
        for project_name, version, text, refs in security_items:
            advisories = [r for r in refs if r.startswith(("CVE-", "GHSA-"))]
            advisory_suffix = f" ({', '.join(advisories)})" if advisories else ""
            lines.append(f"- **`{project_name}` {version}**: {text}{advisory_suffix}")
        lines.append("")

    # Detailed per-project breakdown
    lines.append("## Project Details")
    lines.append("")
    for proj in brief.projects:
        lines.append(f"### {proj.project} ({_format_range(proj)})")
        lines.append("")
        if not proj.releases:
            lines.append("No releases matched the specified version range.")
            lines.append("")
            continue

        for rel in proj.releases:
            date_part = f" - {rel.date}" if rel.date else ""
            flags: list[str] = []
            if rel.prerelease:
                flags.append("prerelease")
            if rel.yanked:
                flags.append("YANKED")
            flag_part = f" [{' '.join(flags)}]" if flags else ""
            heading_label = f"[{rel.version_label}]({rel.url})" if rel.url else rel.version_label
            lines.append(f"#### {heading_label}{date_part}{flag_part}")
            lines.append("")

            if not rel.entries:
                lines.append("_No classified changelog entries._")
                lines.append("")
                continue

            for category in (
                ChangeCategory.BREAKING,
                ChangeCategory.SECURITY,
                ChangeCategory.DEPRECATION,
                ChangeCategory.FEATURE,
                ChangeCategory.BUGFIX,
                ChangeCategory.OTHER,
            ):
                cat_entries = [e for e in rel.entries if e.category == category]
                if not cat_entries:
                    continue
                lines.append(f"**{_CATEGORY_LABELS[category]}**")
                for entry in cat_entries:
                    lines.append(f"- {entry.text}")
                lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_check_text(brief: UpgradeBrief) -> str:
    """Render concise CLI text output for the `check` subcommand."""
    lines: list[str] = []
    for proj in brief.projects:
        if not proj.violations:
            lines.append(
                f"OK    {proj.project}: {len(proj.releases)} release(s) checked, "
                "0 SemVer violations"
            )
            continue
        for v in proj.violations:
            tag = "ERROR" if v.severity == "error" else "WARN "
            lines.append(
                f"{tag} {v.project} {v.version} ({v.bump_type} after {v.previous_version}): "
                f"{len(v.breaking_entries)} breaking change(s)"
            )
            for entry in v.breaking_entries:
                lines.append(f"      - {entry.text}")

    lines.append("")
    lines.append(
        f"Summary: {len(brief.projects)} project(s), {brief.total_releases} release(s), "
        f"{brief.error_violations} error(s), {brief.warning_violations} warning(s)."
    )
    return "\n".join(lines) + "\n"


def render_parsed_markdown(releases: list[Release]) -> str:
    """Render normalized parsed releases as a concise Markdown inventory."""
    lines: list[str] = []
    project = releases[0].project if releases else "project"
    lines.append(f"# Parsed Releases: {project}")
    lines.append("")
    if not releases:
        lines.append("No releases found.")
        return "\n".join(lines) + "\n"

    for rel in releases:
        date_str = f" ({rel.date})" if rel.date else ""
        lines.append(f"## {rel.version_label}{date_str}")
        if not rel.entries:
            lines.append("- _(no entries)_")
        else:
            for entry in rel.entries:
                lines.append(f"- `[{entry.category.value}]` {entry.text}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
