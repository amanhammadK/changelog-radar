"""Tests for SemVer parsing, normalization, precedence, and bump classification."""

from __future__ import annotations

import pytest

from changelog_radar.semver import SemVer, parse_semver


def test_semver_parse_variants() -> None:
    assert str(parse_semver("1.2.3")) == "1.2.3"
    assert str(parse_semver("v1.2.3")) == "1.2.3"
    assert str(parse_semver("release-2.4.0")) == "2.4.0"
    assert str(parse_semver("pkg@3.1.0-beta.2+sha.abc")) == "3.1.0-beta.2+sha.abc"
    assert str(parse_semver("v1.4")) == "1.4.0"
    assert parse_semver("[Unreleased]") is None
    assert parse_semver("not-a-version") is None


def test_semver_embedded_parse() -> None:
    v = SemVer.parse("Release v2.10.4 (Stable)", allow_embedded=True)
    assert v is not None
    assert v.normalized == "2.10.4"
    assert SemVer.parse("Release v2.10.4 (Stable)", allow_embedded=False) is None


def test_semver_precedence_and_build_metadata() -> None:
    ordered = [
        SemVer.parse("1.0.0-alpha"),
        SemVer.parse("1.0.0-alpha.1"),
        SemVer.parse("1.0.0-alpha.beta"),
        SemVer.parse("1.0.0-beta"),
        SemVer.parse("1.0.0-beta.2"),
        SemVer.parse("1.0.0-beta.11"),
        SemVer.parse("1.0.0-rc.1"),
        SemVer.parse("1.0.0"),
        SemVer.parse("1.0.1"),
        SemVer.parse("1.1.0"),
        SemVer.parse("2.0.0"),
    ]
    assert all(v is not None for v in ordered)
    for left, right in zip(ordered, ordered[1:], strict=False):
        assert left is not None and right is not None
        assert left < right

    # Build metadata does not affect precedence or equality
    a = SemVer.parse("1.2.3+build.1")
    b = SemVer.parse("1.2.3+build.999")
    assert a == b
    assert hash(a) == hash(b)


@pytest.mark.parametrize(
    ("prev", "curr", "expected"),
    [
        ("1.2.0", "2.0.0", "major"),
        ("1.2.0", "1.3.0", "minor"),
        ("1.2.0", "1.2.1", "patch"),
        ("1.2.0-alpha.1", "1.2.0-alpha.2", "prerelease"),
        ("1.2.0-rc.1", "1.2.0", "prerelease"),
        ("1.2.0", "1.2.0", "same"),
        ("2.0.0", "1.9.9", "downgrade"),
    ],
)
def test_bump_type_from(prev: str, curr: str, expected: str) -> None:
    p = SemVer.parse(prev)
    c = SemVer.parse(curr)
    assert p is not None and c is not None
    assert c.bump_type_from(p) == expected
