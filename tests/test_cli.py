"""Tests for CLI subcommands, manifest loading, reporters, and exit codes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from changelog_radar.cli import EXIT_BREAKING, EXIT_ERROR, EXIT_OK, EXIT_VIOLATION, main

CHANGELOG_A = """\
# Changelog

## [2.0.0] - 2026-05-01
### Breaking Changes
- Drop support for Node 16

## [1.3.0] - 2026-03-10
### Added
- Add JSON export mode

## [1.2.0] - 2026-01-15
### Fixed
- Fix retry jitter calculation
"""

RELEASES_B = [
    {
        "tag_name": "v1.4.1",
        "published_at": "2026-05-12T08:00:00Z",
        "html_url": "https://github.com/acme/worker/releases/tag/v1.4.1",
        "prerelease": False,
        "draft": False,
        "body": (
            "### Security\n"
            "- Patch SQL injection in filter query builder (CVE-2026-8812)\n"
            "### Changed\n"
            "- BREAKING: Removed `--legacy-queue` CLI flag\n"
        ),
    },
    {
        "tag_name": "v1.4.0",
        "published_at": "2026-04-01T08:00:00Z",
        "prerelease": False,
        "draft": False,
        "body": "- Add worker metrics endpoint",
    },
]


def _setup_workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
    cl_a = tmp_path / "api" / "CHANGELOG.md"
    cl_a.parent.mkdir(parents=True)
    cl_a.write_text(CHANGELOG_A, encoding="utf-8")

    rel_b = tmp_path / "worker" / "releases.json"
    rel_b.parent.mkdir(parents=True)
    rel_b.write_text(json.dumps(RELEASES_B), encoding="utf-8")

    manifest = tmp_path / "repos.json"
    manifest.write_text(
        json.dumps(
            {
                "projects": [
                    {"name": "api", "path": "api/CHANGELOG.md", "from": "1.2.0", "to": "2.0.0"},
                    {
                        "name": "worker",
                        "path": "worker/releases.json",
                        "from": "1.4.0",
                        "to": "1.4.1",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    return cl_a, rel_b, manifest


def test_cli_brief_markdown_and_json_via_manifest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, _, manifest = _setup_workspace(tmp_path)

    code = main(["brief", "--manifest", str(manifest), "--format", "markdown"])
    assert code == EXIT_OK
    md = capsys.readouterr().out
    assert "# Upgrade Brief" in md
    assert "## SemVer Violations" in md
    assert "CVE-2026-8812" in md
    assert "| api | 1.2.0 -> 2.0.0 | 2 |" in md
    assert "| worker | 1.4.0 -> 1.4.1 | 1 |" in md

    out_file = tmp_path / "out" / "brief.json"
    code_json = main(
        ["brief", "--manifest", str(manifest), "--format", "json", "--output", str(out_file)]
    )
    assert code_json == EXIT_OK
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["summary"]["project_count"] == 2
    assert data["summary"]["error_violations"] == 1
    assert data["summary"]["overall_risk"] == "critical"


def test_cli_brief_gating_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cl_a, rel_b, _ = _setup_workspace(tmp_path)

    # Legal major bump triggers --fail-on-breaking (exit 3), not violation (exit 0)
    assert (
        main(["brief", str(cl_a), "--from", "1.2.0", "--to", "2.0.0", "--fail-on-violation"])
        == EXIT_OK
    )
    capsys.readouterr()

    assert (
        main(["brief", str(cl_a), "--from", "1.2.0", "--to", "2.0.0", "--fail-on-breaking"])
        == EXIT_BREAKING
    )
    capsys.readouterr()

    # Patch release with breaking change triggers --fail-on-violation (exit 2)
    assert main(["brief", f"worker={rel_b}", "--fail-on-violation"]) == EXIT_VIOLATION
    capsys.readouterr()


def test_cli_check_clean_vs_violation(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cl_a, rel_b, _ = _setup_workspace(tmp_path)

    assert main(["check", str(cl_a)]) == EXIT_OK
    ok_out = capsys.readouterr().out
    assert "0 SemVer violations" in ok_out

    assert main(["check", str(rel_b)]) == EXIT_VIOLATION
    err_out = capsys.readouterr().out
    assert "ERROR worker 1.4.1 (patch after 1.4.0)" in err_out

    assert main(["check", str(rel_b), "--format", "json"]) == EXIT_VIOLATION
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["summary"]["error_violations"] == 1


def test_cli_parse_subcommand_json_and_markdown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cl_a, _, _ = _setup_workspace(tmp_path)

    assert main(["parse", f"my-api={cl_a}", "--format", "json"]) == EXIT_OK
    data = json.loads(capsys.readouterr().out)
    assert data["project"] == "my-api"
    assert data["release_count"] == 3

    assert main(["parse", str(cl_a), "--format", "markdown"]) == EXIT_OK
    md = capsys.readouterr().out
    assert "# Parsed Releases: api" in md
    assert "`[breaking]`" in md


def test_cli_error_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Missing file
    assert main(["brief", str(tmp_path / "nope.md")]) == EXIT_ERROR
    assert "error:" in capsys.readouterr().err

    # No targets or manifest
    assert main(["brief"]) == EXIT_ERROR
    assert "error:" in capsys.readouterr().err

    # Malformed manifest
    bad_manifest = tmp_path / "bad.json"
    bad_manifest.write_text("{not valid json", encoding="utf-8")
    assert main(["brief", "--manifest", str(bad_manifest)]) == EXIT_ERROR
    assert "error:" in capsys.readouterr().err
