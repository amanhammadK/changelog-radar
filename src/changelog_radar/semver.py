"""SemVer 2.0.0 parsing, normalization, comparison, and bump classification."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

BumpType = Literal["major", "minor", "patch", "prerelease", "same", "downgrade"]

# Matches strict or loosely-prefixed SemVer strings such as:
# "1.2.3", "v1.2.3", "V1.2.3-rc.1+build.42", "pkg@1.2.3", "release-2.0.0", "1.2"
_SEMVER_RE = re.compile(
    r"""
    ^\s*
    (?:
        (?:[A-Za-z0-9_.-]+[@/])?       # optional package@ or scope/ prefix
        (?:release[-_]?|ver(?:sion)?[-_]?|v)?  # optional release-/v prefix
    )
    (?P<major>0|[1-9]\d*)
    \.
    (?P<minor>0|[1-9]\d*)
    (?:\.(?P<patch>0|[1-9]\d*))?       # allow 2-part versions like 1.2 -> 1.2.0
    (?:-(?P<prerelease>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?
    (?:\+(?P<build>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?
    \s*$
    """,
    re.VERBOSE | re.IGNORECASE,
)

# Fallback for finding an embedded version token inside a heading like "Release v1.4.0"
_EMBEDDED_SEMVER_RE = re.compile(
    r"""
    (?<![0-9A-Za-z])
    v?
    (?P<major>0|[1-9]\d*)
    \.
    (?P<minor>0|[1-9]\d*)
    (?:\.(?P<patch>0|[1-9]\d*))?
    (?:-(?P<prerelease>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?
    (?:\+(?P<build>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?
    (?![0-9A-Za-z])
    """,
    re.VERBOSE,
)


def _parse_prerelease_identifiers(raw: str | None) -> tuple[int | str, ...]:
    if not raw:
        return ()
    parts: list[int | str] = []
    for token in raw.split("."):
        if token.isdigit():
            parts.append(int(token))
        else:
            parts.append(token)
    return tuple(parts)


@dataclass(frozen=True)
class SemVer:
    """Normalized Semantic Versioning 2.0.0 representation."""

    major: int
    minor: int
    patch: int
    prerelease: tuple[int | str, ...] = ()
    build: str | None = None
    raw: str = ""

    @property
    def is_prerelease(self) -> bool:
        return len(self.prerelease) > 0

    @property
    def core(self) -> tuple[int, int, int]:
        return (self.major, self.minor, self.patch)

    @property
    def normalized(self) -> str:
        base = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            pre = ".".join(str(p) for p in self.prerelease)
            base = f"{base}-{pre}"
        if self.build:
            base = f"{base}+{self.build}"
        return base

    def __str__(self) -> str:
        return self.normalized

    def _compare(self, other: SemVer) -> int:
        """SemVer 2.0.0 precedence comparison (build metadata ignored)."""
        if self.core != other.core:
            return -1 if self.core < other.core else 1

        # A normal version has higher precedence than a pre-release version.
        if not self.prerelease and not other.prerelease:
            return 0
        if not self.prerelease:
            return 1
        if not other.prerelease:
            return -1

        for left, right in zip(self.prerelease, other.prerelease, strict=False):
            if left == right:
                continue
            left_is_int = isinstance(left, int)
            right_is_int = isinstance(right, int)
            if left_is_int and right_is_int:
                return -1 if left < right else 1
            if left_is_int != right_is_int:
                # Numeric identifiers always have lower precedence than non-numeric.
                return -1 if left_is_int else 1
            return -1 if str(left) < str(right) else 1

        if len(self.prerelease) == len(other.prerelease):
            return 0
        return -1 if len(self.prerelease) < len(other.prerelease) else 1

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare(other) == 0

    def __hash__(self) -> int:
        return hash((self.major, self.minor, self.patch, self.prerelease))

    def __lt__(self, other: SemVer) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare(other) < 0

    def __le__(self, other: SemVer) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare(other) <= 0

    def __gt__(self, other: SemVer) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare(other) > 0

    def __ge__(self, other: SemVer) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare(other) >= 0

    def bump_type_from(self, previous: SemVer) -> BumpType:
        """Classify the version transition from ``previous`` to ``self``."""
        cmp = self._compare(previous)
        if cmp == 0:
            return "same"
        if cmp < 0:
            return "downgrade"
        if self.major > previous.major:
            return "major"
        if self.minor > previous.minor:
            return "minor"
        if self.patch > previous.patch:
            return "patch"
        return "prerelease"

    @classmethod
    def parse(cls, raw: str, *, allow_embedded: bool = False) -> SemVer | None:
        """Parse and normalize a SemVer string. Returns ``None`` if invalid."""
        if not raw or not isinstance(raw, str):
            return None
        cleaned = raw.strip().strip("[]()")
        if not cleaned or cleaned.lower() in {"unreleased", "next", "head", "main", "master"}:
            return None

        match = _SEMVER_RE.match(cleaned)
        if match is None and allow_embedded:
            match = _EMBEDDED_SEMVER_RE.search(cleaned)
        if match is None:
            return None

        major = int(match.group("major"))
        minor = int(match.group("minor"))
        patch_group = match.group("patch")
        patch = int(patch_group) if patch_group is not None else 0
        prerelease = _parse_prerelease_identifiers(match.group("prerelease"))
        build = match.group("build")
        return cls(
            major=major,
            minor=minor,
            patch=patch,
            prerelease=prerelease,
            build=build,
            raw=raw.strip(),
        )


def parse_semver(raw: str, *, allow_embedded: bool = False) -> SemVer | None:
    """Convenience wrapper around :meth:`SemVer.parse`."""
    return SemVer.parse(raw, allow_embedded=allow_embedded)
