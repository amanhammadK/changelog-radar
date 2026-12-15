"""Command-line interface for changelog-radar."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from changelog_radar import __version__
from changelog_radar.analyzer import analyze_project, build_upgrade_brief
from changelog_radar.manifest import ProjectSpec, load_manifest, parse_target_arg
from changelog_radar.models import ProjectReport
from changelog_radar.parsers import infer_project_name, load_releases
from changelog_radar.reporters import (
    render_check_text,
    render_json,
    render_markdown,
    render_parsed_markdown,
)

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_VIOLATION = 2
EXIT_BREAKING = 3


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="changelog-radar",
        description=(
            "Parse Keep a Changelog and GitHub Releases JSON, classify changes, "
            "detect SemVer violations, and build consolidated upgrade briefs."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: brief
    brief_p = subparsers.add_parser(
        "brief",
        help="Generate a consolidated Markdown or JSON upgrade brief across one or more projects.",
    )
    brief_p.add_argument(
        "targets",
        nargs="*",
        help="Input CHANGELOG.md or GitHub Releases JSON path(s), optionally as 'name=path'.",
    )
    brief_p.add_argument(
        "-m",
        "--manifest",
        type=Path,
        default=None,
        help="Path to a multi-project JSON manifest file.",
    )
    brief_p.add_argument(
        "--from",
        dest="from_version",
        default=None,
        help="Lower bound SemVer version (exclusive unless --include-from is set).",
    )
    brief_p.add_argument(
        "--to",
        dest="to_version",
        default=None,
        help="Upper bound SemVer version (inclusive).",
    )
    brief_p.add_argument(
        "--include-from",
        action="store_true",
        help="Include the --from version itself in the output range.",
    )
    brief_p.add_argument(
        "--include-prereleases",
        action="store_true",
        help="Include prerelease versions in the selected range.",
    )
    brief_p.add_argument(
        "--include-unreleased",
        action="store_true",
        help="Include the [Unreleased] section when no version range is given.",
    )
    brief_p.add_argument(
        "--input-format",
        choices=["auto", "markdown", "json"],
        default="auto",
        help="Force input parser format instead of auto-detection (default: auto).",
    )
    brief_p.add_argument(
        "-f",
        "--format",
        dest="output_format",
        choices=["markdown", "json"],
        default="markdown",
        help="Output format (default: markdown).",
    )
    brief_p.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Write output to a file instead of stdout.",
    )
    brief_p.add_argument(
        "--strict-zero-major",
        action="store_true",
        help="Treat breaking changes in 0.x minor/patch releases as errors instead of warnings.",
    )
    brief_p.add_argument(
        "--fail-on-violation",
        action="store_true",
        help="Exit with code 2 if any error-level SemVer violation is detected.",
    )
    brief_p.add_argument(
        "--fail-on-breaking",
        action="store_true",
        help="Exit with code 3 if any breaking change is detected in the selected range.",
    )

    # Subcommand: check
    check_p = subparsers.add_parser(
        "check",
        help="Audit one or more changelogs/releases files for SemVer violations.",
    )
    check_p.add_argument(
        "targets",
        nargs="*",
        help="Input CHANGELOG.md or GitHub Releases JSON path(s), optionally as 'name=path'.",
    )
    check_p.add_argument(
        "-m",
        "--manifest",
        type=Path,
        default=None,
        help="Path to a multi-project JSON manifest file.",
    )
    check_p.add_argument(
        "--from",
        dest="from_version",
        default=None,
        help="Only report violations strictly above this SemVer version.",
    )
    check_p.add_argument(
        "--to",
        dest="to_version",
        default=None,
        help="Only report violations up to and including this SemVer version.",
    )
    check_p.add_argument(
        "--input-format",
        choices=["auto", "markdown", "json"],
        default="auto",
        help="Force input parser format (default: auto).",
    )
    check_p.add_argument(
        "-f",
        "--format",
        dest="output_format",
        choices=["text", "markdown", "json"],
        default="text",
        help="Output format (default: text).",
    )
    check_p.add_argument(
        "--strict-zero-major",
        action="store_true",
        help="Treat breaking changes in 0.x minor/patch releases as errors.",
    )
    check_p.add_argument(
        "--fail-on-warning",
        action="store_true",
        help="Exit with code 2 on warning-level violations as well as errors.",
    )

    # Subcommand: parse
    parse_p = subparsers.add_parser(
        "parse",
        help="Parse and normalize a single CHANGELOG.md or GitHub Releases JSON file.",
    )
    parse_p.add_argument(
        "target",
        help="Path to CHANGELOG.md or GitHub Releases JSON file (or 'name=path').",
    )
    parse_p.add_argument(
        "--input-format",
        choices=["auto", "markdown", "json"],
        default="auto",
        help="Force input parser format (default: auto).",
    )
    parse_p.add_argument(
        "-f",
        "--format",
        dest="output_format",
        choices=["json", "markdown"],
        default="json",
        help="Output format (default: json).",
    )
    parse_p.add_argument(
        "--include-drafts",
        action="store_true",
        help="Include draft releases when parsing GitHub Releases JSON.",
    )

    return parser


def _collect_specs(
    targets: list[str],
    manifest_path: Path | None,
    *,
    default_format: str,
    cli_from: str | None,
    cli_to: str | None,
) -> list[ProjectSpec]:
    specs: list[ProjectSpec] = []
    if manifest_path is not None:
        manifest_specs = load_manifest(manifest_path)
        for spec in manifest_specs:
            specs.append(
                ProjectSpec(
                    name=spec.name,
                    path=spec.path,
                    source_format=spec.source_format
                    if default_format == "auto"
                    else default_format,
                    from_version=cli_from if cli_from is not None else spec.from_version,
                    to_version=cli_to if cli_to is not None else spec.to_version,
                )
            )

    for raw_target in targets:
        explicit_name, path = parse_target_arg(raw_target)
        project_name = explicit_name or infer_project_name(path)
        specs.append(
            ProjectSpec(
                name=project_name,
                path=path,
                source_format=default_format,
                from_version=cli_from,
                to_version=cli_to,
            )
        )

    if not specs:
        raise ValueError("Provide at least one input file path or --manifest.")

    return specs


def _run_analysis(
    specs: list[ProjectSpec],
    *,
    include_from: bool = False,
    include_prereleases: bool = False,
    include_unreleased: bool = False,
    strict_zero_major: bool = False,
) -> list[ProjectReport]:
    reports: list[ProjectReport] = []
    for spec in specs:
        releases = load_releases(
            spec.path,
            project=spec.name,
            source_format=spec.source_format,
        )
        report = analyze_project(
            releases,
            project=spec.name,
            source=str(spec.path),
            from_version=spec.from_version,
            to_version=spec.to_version,
            include_from=include_from,
            include_prereleases=include_prereleases,
            include_unreleased=include_unreleased,
            strict_zero_major=strict_zero_major,
        )
        reports.append(report)
    return reports


def _write_output(text: str, output_path: Path | None) -> None:
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning a standard process exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "parse":
            explicit_name, path = parse_target_arg(args.target)
            project_name = explicit_name or infer_project_name(path)
            releases = load_releases(
                path,
                project=project_name,
                source_format=args.input_format,
                include_drafts=args.include_drafts,
            )
            if args.output_format == "json":
                payload = {
                    "project": project_name,
                    "source": str(path),
                    "release_count": len(releases),
                    "releases": [r.to_dict() for r in releases],
                }
                sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
            else:
                sys.stdout.write(render_parsed_markdown(releases))
            return EXIT_OK

        if args.command == "brief":
            specs = _collect_specs(
                args.targets,
                args.manifest,
                default_format=args.input_format,
                cli_from=args.from_version,
                cli_to=args.to_version,
            )
            reports = _run_analysis(
                specs,
                include_from=args.include_from,
                include_prereleases=args.include_prereleases,
                include_unreleased=args.include_unreleased,
                strict_zero_major=args.strict_zero_major,
            )
            brief = build_upgrade_brief(reports)
            rendered = (
                render_json(brief) if args.output_format == "json" else render_markdown(brief)
            )
            _write_output(rendered, args.output)

            if args.fail_on_violation and brief.error_violations > 0:
                return EXIT_VIOLATION
            if args.fail_on_breaking and brief.category_totals.get("breaking_total", 0) > 0:
                return EXIT_BREAKING
            return EXIT_OK

        if args.command == "check":
            specs = _collect_specs(
                args.targets,
                args.manifest,
                default_format=args.input_format,
                cli_from=args.from_version,
                cli_to=args.to_version,
            )
            reports = _run_analysis(
                specs,
                strict_zero_major=args.strict_zero_major,
            )
            brief = build_upgrade_brief(reports)
            if args.output_format == "json":
                sys.stdout.write(render_json(brief))
            elif args.output_format == "markdown":
                sys.stdout.write(render_markdown(brief))
            else:
                sys.stdout.write(render_check_text(brief))

            if brief.error_violations > 0:
                return EXIT_VIOLATION
            if args.fail_on_warning and brief.warning_violations > 0:
                return EXIT_VIOLATION
            return EXIT_OK

    except (FileNotFoundError, ValueError, OSError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return EXIT_ERROR

    return EXIT_ERROR
