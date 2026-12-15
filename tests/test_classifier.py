"""Tests for deterministic entry classification and reference extraction."""

from __future__ import annotations

from changelog_radar.classifier import classify_entry, extract_references
from changelog_radar.models import ChangeCategory


def test_classify_breaking_rules() -> None:
    e1 = classify_entry("feat(api)!: change pagination response envelope", section="What's Changed")
    assert e1.category == ChangeCategory.BREAKING
    assert e1.is_breaking is True
    assert "breaking:conventional-bang" in e1.matched_rules

    e2 = classify_entry("Dropped support for Python 3.8 (#412)", section="Changed")
    assert e2.category == ChangeCategory.BREAKING
    assert e2.is_breaking is True
    assert "#412" in e2.references

    e3 = classify_entry("Legacy XML exporter endpoint", section="Removed")
    assert e3.category == ChangeCategory.BREAKING
    assert e3.is_breaking is True
    assert "breaking:removed-section" in e3.matched_rules


def test_non_breaking_guard_prevents_false_positives() -> None:
    entry = classify_entry(
        "Refactored internal parser without breaking existing callers", section="Changed"
    )
    assert entry.is_breaking is False
    assert entry.category != ChangeCategory.BREAKING

    entry2 = classify_entry("Backwards-compatible change to default log header", section="Changed")
    assert entry2.is_breaking is False


def test_classify_security_and_advisories() -> None:
    entry = classify_entry(
        "Patch SSRF vulnerability in webhook fetcher (CVE-2026-1042, GHSA-ab12-cd34-ef56)",
        section="Fixed",
    )
    assert entry.category == ChangeCategory.SECURITY
    assert entry.is_security is True
    assert entry.is_breaking is False
    assert entry.references == ("CVE-2026-1042", "GHSA-ab12-cd34-ef56")


def test_breaking_security_fix_preserves_both_flags() -> None:
    entry = classify_entry(
        "BREAKING: reject unsigned JWT tokens by default to mitigate auth bypass (CVE-2026-9911)",
        section="Security",
    )
    assert entry.category == ChangeCategory.BREAKING
    assert entry.is_breaking is True
    assert entry.is_security is True
    assert "CVE-2026-9911" in entry.references


def test_classify_deprecation_feature_bugfix_and_other() -> None:
    dep = classify_entry("Client.connect() is deprecated and will be removed in v3.0", section="")
    assert dep.category == ChangeCategory.DEPRECATION

    feat = classify_entry("Add streaming JSON parser for large payloads (#88)", section="Added")
    assert feat.category == ChangeCategory.FEATURE

    fix = classify_entry("fix(cache): prevent race condition on concurrent evictions", section="")
    assert fix.category == ChangeCategory.BUGFIX

    other = classify_entry("Updated contributor guidelines and README examples", section="Chore")
    assert other.category == ChangeCategory.OTHER


def test_extract_references_deduplicates() -> None:
    refs = extract_references("Fixes #12, #12, CVE-2025-12345 and ghsa-1a2b-3c4d-5e6f (#99)")
    assert refs == ("CVE-2025-12345", "GHSA-1a2b-3c4d-5e6f", "#12", "#99")
