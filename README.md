# changelog-radar

Keep a Changelog and GitHub Releases JSON parser, deterministic breaking-change classifier, SemVer violation auditor, and multi-repo release digest CLI.

Pure Python 3.10+ using only the standard library (zero runtime dependencies).

## Overview

Upgrading dependencies across multiple services typically means reading inconsistent `CHANGELOG.md` files and GitHub Release notes by hand to spot breaking changes, security advisories, and silent SemVer violations.

`changelog-radar` automates that triage pipeline deterministically:

```text
+-----------------------+    +---------------------+    +---------------------------+
| CHANGELOG.md          |    | Keep-a-Changelog &  |    | Deterministic Classifier  |
| GitHub Releases JSON  |--->| GitHub JSON Parsers |--->| breaking / security /     |
| Multi-repo manifest   |    | + SemVer 2.0.0 norm |    | deprecation / feat / fix  |
+-----------------------+    +---------------------+    +-------------+-------------+
                                                                      |
                                                                      v
+-----------------------+    +---------------------+    +---------------------------+
| Markdown Upgrade Brief|<---| Range Filter &      |<---| Full-Timeline SemVer      |
| Structured JSON       |    | Risk Scoring Engine |    | Violation Detector        |
| CI Exit Codes (0/2/3) |    | (--from / --to)     |    | (breaking in minor/patch) |
+-----------------------+    +---------------------+    +---------------------------+
```

### Key Capabilities

- **Dual-format ingestion:** Parses standard Keep a Changelog Markdown (ATX and Setext headings, reference links, `[YANKED]` markers, `[Unreleased]`, wrapped bullets, fenced code blocks) and GitHub Releases API JSON arrays or objects (filtering drafts, `New Contributors`, and `Full Changelog` boilerplate).
- **SemVer 2.0.0 normalization:** Parses prefixed tags (`v1.2.3`, `pkg@1.2.3`, `release-2.0.0`, 2-part `1.2`), enforces SemVer 2.0.0 prerelease precedence, and computes exact bump types (`major`, `minor`, `patch`, `prerelease`).
- **Deterministic rule-based classification:** Classifies every entry into `breaking`, `security`, `deprecation`, `feature`, `bugfix`, or `other` with matched rule provenance, CVE/GHSA/PR reference extraction, and non-breaking guard phrases to prevent false positives.
- **SemVer violation detection:** Audits full release timelines to catch breaking changes shipped in minor or patch releases (`error` for `>= 1.0.0`, `warning` for `0.x` unless `--strict-zero-major` is set).
- **Consolidated upgrade briefs:** Produces multi-project Markdown or JSON upgrade briefs across version ranges (`--from 1.2.0 --to 2.0.0`) with CI gating exit codes.

## Installation

Install directly from GitHub with `pip`:

```bash
pip install git+https://github.com/amanhammadK/changelog-radar.git
```

Or run locally from a cloned checkout:

```bash
git clone https://github.com/amanhammadK/changelog-radar.git
cd changelog-radar
pip install -e .
```

## Usage

### 1. Generate a Version-Range Upgrade Brief

```bash
changelog-radar brief api=services/api/CHANGELOG.md --from 1.2.0 --to 2.0.0
```

Sample output:

```markdown
# Upgrade Brief

- **Projects analyzed:** 1
- **Releases in range:** 3
- **Classified entries:** 5
- **SemVer violations:** 1 error(s), 0 warning(s)
- **Overall upgrade risk:** `CRITICAL`

## Summary

| Project | Range | Releases | Breaking | Security | Deprecations | Features | Fixes | Violations | Risk |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| api | 1.2.0 -> 2.0.0 | 3 | 2 | 1 | 0 | 1 | 1 | 1 | `CRITICAL` |

## SemVer Violations

- **[ERROR] `api` 1.3.0** (from `1.2.1`, minor bump): SemVer violation: breaking change shipped in minor release 1.3.0 (previous: 1.2.1); expected a major version bump.
  - BREAKING: Changed default timeout from 30s to 5s

## Breaking Changes

- **`api` 2.0.0**: Removed the deprecated `/v1/tokens` endpoint (#210)
- **`api` 1.3.0**: BREAKING: Changed default timeout from 30s to 5s

## Security Fixes

- **`api` 2.0.0**: Sanitize redirect URLs to prevent open redirect (CVE-2026-4410)
```

### 2. Multi-Repo Digest via Manifest

Create a JSON manifest (`repos.json`) with per-project paths and optional version ranges:

```json
{
  "projects": [
    {
      "name": "core-api",
      "path": "core/CHANGELOG.md",
      "from": "1.2.0",
      "to": "2.0.0"
    },
    {
      "name": "worker-sdk",
      "path": "worker/releases.json",
      "from": "1.4.0",
      "to": "1.4.1"
    }
  ]
}
```

Generate a consolidated JSON or Markdown report:

```bash
changelog-radar brief --manifest repos.json --format markdown --output upgrade-brief.md
changelog-radar brief --manifest repos.json --format json --fail-on-violation
```

### 3. Audit Changelogs for SemVer Violations in CI

```bash
changelog-radar check CHANGELOG.md releases.json
```

Sample output:

```text
OK    api: 3 release(s) checked, 0 SemVer violations
ERROR worker 1.4.1 (patch after 1.4.0): 1 breaking change(s)
      - BREAKING: Removed `--legacy-queue` CLI flag

Summary: 2 project(s), 5 release(s), 1 error(s), 0 warning(s).
```

### 4. Parse and Normalize a Single File

```bash
changelog-radar parse releases.json --format json
```

## Subcommand and Flag Reference

| Command | Flag / Argument | Description |
| --- | --- | --- |
| `brief` | `targets...` | One or more changelog/releases paths, optionally prefixed as `name=path`. |
| `brief` | `-m, --manifest PATH` | Load multiple projects and per-project version ranges from a JSON manifest. |
| `brief` | `--from VERSION` | Lower bound SemVer version (exclusive by default: `from < v <= to`). |
| `brief` | `--to VERSION` | Upper bound SemVer version (inclusive). |
| `brief` | `--include-from` | Make `--from` inclusive (`from <= v <= to`). |
| `brief` | `--include-prereleases` | Include prerelease versions in the selected range. |
| `brief` | `--include-unreleased` | Include `[Unreleased]` when no version bounds are specified. |
| `brief` | `--input-format {auto,markdown,json}` | Override format auto-detection. |
| `brief` | `-f, --format {markdown,json}` | Output format (default: `markdown`). |
| `brief` | `-o, --output PATH` | Write report to file instead of stdout. |
| `brief` | `--strict-zero-major` | Escalate breaking changes in `0.x` minor/patch releases from warning to error. |
| `brief` | `--fail-on-violation` | Exit with code `2` if any error-level SemVer violation is found. |
| `brief` | `--fail-on-breaking` | Exit with code `3` if any breaking change is present in the range. |
| `check` | `targets...` / `--manifest PATH` | Audit one or more projects for SemVer violations. |
| `check` | `--from` / `--to` | Scope reported violations to a version window (history is still analyzed in full). |
| `check` | `-f, --format {text,markdown,json}` | Output format (default: `text`). |
| `check` | `--strict-zero-major` | Treat `0.x` minor/patch breaking changes as errors. |
| `check` | `--fail-on-warning` | Exit with code `2` on warning-level violations as well as errors. |
| `parse` | `target` | Parse and normalize a single `CHANGELOG.md` or GitHub Releases JSON file. |
| `parse` | `-f, --format {json,markdown}` | Output format (default: `json`). |
| `parse` | `--include-drafts` | Include GitHub draft releases when parsing JSON. |

### Exit Codes

| Code | Meaning |
| ---: | --- |
| `0` | Success (no blocking violations or gated conditions triggered). |
| `1` | Input, file, JSON, or argument validation error. |
| `2` | SemVer violation detected (`check`, or `brief --fail-on-violation`). |
| `3` | Breaking change detected in range (`brief --fail-on-breaking`). |

## Development and Testing

```bash
pip install -e . pytest ruff
ruff format --check src tests
ruff check src tests
pytest -q
```

## License

MIT License. Copyright (c) 2026 Aman Hammad.
