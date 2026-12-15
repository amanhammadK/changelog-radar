"""Deterministic rule-based classifier for release note entries."""

from __future__ import annotations

import re

from changelog_radar.models import ChangeCategory, ChangeEntry

# Reference extractors (CVEs, GitHub Security Advisories, PR/issue references)
_CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE)
_GHSA_RE = re.compile(r"\bGHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}\b", re.IGNORECASE)
_PR_REF_RE = re.compile(r"(?<![A-Za-z0-9_])#\d+\b")

# Guard phrases that explicitly negate breakingness or describe fixing a broken artifact
_NON_BREAKING_GUARD_RE = re.compile(
    r"\b(?:non[- ]breaking|without\s+breaking|no\s+breaking\s+changes?|"
    r"backwards?[- ]compatible|backward[- ]compatible)\b",
    re.IGNORECASE,
)

# Section heading matchers (normalized lowercase)
_BREAKING_SECTION_RE = re.compile(
    r"\b(?:breaking(?:\s+changes?)?|incompatible(?:\s+changes?)?|migration)\b",
    re.IGNORECASE,
)
_REMOVED_SECTION_RE = re.compile(r"^\s*removed\s*$", re.IGNORECASE)
_SECURITY_SECTION_RE = re.compile(
    r"\b(?:security(?:\s+fixes?)?|vulnerabilit(?:y|ies)|advisories)\b",
    re.IGNORECASE,
)
_DEPRECATION_SECTION_RE = re.compile(r"\b(?:deprecated|deprecations?)\b", re.IGNORECASE)
_FEATURE_SECTION_RE = re.compile(
    r"\b(?:added|features?|new\s+features?|enhancements?|improvements?)\b",
    re.IGNORECASE,
)
_BUGFIX_SECTION_RE = re.compile(
    r"\b(?:fixed|bug\s*fixes?|fixes?|bugs?|patches?|resolved)\b",
    re.IGNORECASE,
)

# Conventional commit prefixes, e.g., "feat(api)!: ..." or "fix: ..."
_CONVENTIONAL_PREFIX_RE = re.compile(
    r"^\s*(?:\*{0,2})?(?P<type>feat|fix|refactor|perf|chore|docs|build|ci|revert|security|sec|deps)"
    r"(?:\([^)]+\))?(?P<bang>!)?:\s*",
    re.IGNORECASE,
)

# Breaking change text patterns
_BREAKING_EXPLICIT_RE = re.compile(
    r"(?:^\s*(?:\*{0,2}|\[)?breaking(?:\s+change)?(?:\*{0,2}|\])?\s*[:!-]|"
    r"\bbreaking\s+change\b|\bbreaking:\s*|\bbackwards?[- ]incompatible\b|"
    r"\bincompatible\s+change\b)",
    re.IGNORECASE,
)
_BREAKING_ACTION_RE = re.compile(
    r"\b(?:"
    r"drop(?:ped|s)?\s+(?:support\s+for|python|node|go|java|ruby|php|rust|api|v\d+|legacy|deprecated)|"
    r"remov(?:ed|es|ing)\s+(?:support\s+for|the\s+deprecated|deprecated|legacy|public|api|endpoint|"
    r"method|function|class|flag|option|parameter|argument|command|subcommand|field|column|hook|"
    r"header|config(?:uration)?|env(?:ironment)?\s+var|export|module|v\d+)|"
    r"minimum\s+(?:required\s+)?(?:python|node|go|rust|java|version)\s+(?:is\s+now|bumped|raised|increased)|"
    r"require[sd]?\s+(?:python|node|go|rust|java)\s*(?:>=|>|\d)|"
    r"renam(?:ed|es)\s+(?:the\s+)?(?:public|api|endpoint|method|function|class|flag|option|"
    r"parameter|cli|command|subcommand|field|config|env|module|package)|"
    r"chang(?:ed|es)\s+(?:the\s+)?(?:default\s+(?:behavior|value|port|format|encoding|output)|"
    r"return\s+type|signature|response\s+format|schema|exit\s+code)|"
    r"no\s+longer\s+(?:supports?|accepts?|returns?|allows?|exports?|includes?)"
    r")\b",
    re.IGNORECASE,
)

# Security text patterns
_SECURITY_KEYWORD_RE = re.compile(
    r"\b(?:"
    r"security(?:\s+(?:fix|patch|advisory|vulnerability|issue|hardening))?|"
    r"vulnerabilit(?:y|ies)|xss|csrf|ssrf|sqli|sql\s+injection|command\s+injection|"
    r"code\s+execution|rce|path\s+traversal|directory\s+traversal|prototype\s+pollution|"
    r"privilege\s+escalation|denial\s+of\s+service|\bdos\b|redos|open\s+redirect|"
    r"auth(?:entication|orization)?\s+bypass|timing\s+attack|buffer\s+overflow|"
    r"memory\s+corruption|arbitrary\s+file|sanitize[sd]?|cryptographic|tls|certificate\s+validation"
    r")\b",
    re.IGNORECASE,
)

# Deprecation text patterns
_DEPRECATION_KEYWORD_RE = re.compile(
    r"\b(?:"
    r"deprecat(?:ed|es|ing|ion)|will\s+be\s+removed\s+in|scheduled\s+for\s+removal|"
    r"sunset(?:ting|ted)?|mark(?:ed)?\s+as\s+obsolete"
    r")\b",
    re.IGNORECASE,
)

# Feature text patterns
_FEATURE_KEYWORD_RE = re.compile(
    r"^(?:add(?:ed|s|ing)?|introduc(?:ed|es|ing)|implement(?:ed|s|ing)|"
    r"support(?:ed|s|ing)?|enabl(?:ed|es|ing)|new\b|allow(?:ed|s|ing)?|expose[sd]?)\b",
    re.IGNORECASE,
)

# Bugfix text patterns
_BUGFIX_KEYWORD_RE = re.compile(
    r"^(?:fix(?:ed|es|ing)?|resolv(?:ed|es|ing)|correct(?:ed|s|ing)|"
    r"prevent(?:ed|s|ing)|avoid(?:ed|s|ing)|handle[sd]?|patch(?:ed|es)?|repair(?:ed|s)?)\b|"
    r"\b(?:bug\s*fix|regression|crash(?:es|ing)?|deadlock|race\s+condition|memory\s+leak|"
    r"null\s+pointer|segfault|off[- ]by[- ]one|panic)\b",
    re.IGNORECASE,
)


def extract_references(text: str) -> tuple[str, ...]:
    """Extract sorted unique CVE, GHSA, and PR/issue references from an entry."""
    refs: list[str] = []
    seen: set[str] = set()
    for pattern, transform in (
        (_CVE_RE, str.upper),
        (_GHSA_RE, str.lower),
        (_PR_REF_RE, lambda s: s),
    ):
        for match in pattern.findall(text):
            normalized = transform(match)
            if normalized.startswith("ghsa-"):
                normalized = "GHSA-" + normalized[5:]
            if normalized not in seen:
                seen.add(normalized)
                refs.append(normalized)
    return tuple(refs)


def classify_entry(text: str, section: str = "") -> ChangeEntry:
    """Classify a single changelog entry using deterministic section and lexical rules."""
    cleaned_text = " ".join(text.strip().split())
    cleaned_section = section.strip()
    refs = extract_references(cleaned_text)

    rules: list[str] = []
    is_non_breaking_guarded = bool(_NON_BREAKING_GUARD_RE.search(cleaned_text))

    conv_match = _CONVENTIONAL_PREFIX_RE.match(cleaned_text)
    conv_type = conv_match.group("type").lower() if conv_match else None
    conv_bang = bool(conv_match and conv_match.group("bang"))

    # Strip conventional prefix for leading-verb checks
    body_for_verbs = cleaned_text[conv_match.end() :] if conv_match else cleaned_text

    # 1. Breaking change detection
    is_breaking = False
    breaking_conf = 0.0
    if not is_non_breaking_guarded:
        if _BREAKING_SECTION_RE.search(cleaned_section):
            is_breaking = True
            breaking_conf = max(breaking_conf, 0.98)
            rules.append("breaking:section")
        if conv_bang:
            is_breaking = True
            breaking_conf = max(breaking_conf, 0.98)
            rules.append("breaking:conventional-bang")
        if _BREAKING_EXPLICIT_RE.search(cleaned_text):
            is_breaking = True
            breaking_conf = max(breaking_conf, 0.96)
            rules.append("breaking:explicit-marker")
        if _REMOVED_SECTION_RE.match(cleaned_section):
            is_breaking = True
            breaking_conf = max(breaking_conf, 0.90)
            rules.append("breaking:removed-section")
        if _BREAKING_ACTION_RE.search(cleaned_text):
            is_breaking = True
            breaking_conf = max(breaking_conf, 0.85)
            rules.append("breaking:api-removal-or-behavior")

    # 2. Security detection
    is_security = False
    security_conf = 0.0
    if _SECURITY_SECTION_RE.search(cleaned_section):
        is_security = True
        security_conf = max(security_conf, 0.98)
        rules.append("security:section")
    if any(r.startswith(("CVE-", "GHSA-")) for r in refs):
        is_security = True
        security_conf = max(security_conf, 0.98)
        rules.append("security:advisory-id")
    if conv_type in {"security", "sec"}:
        is_security = True
        security_conf = max(security_conf, 0.95)
        rules.append("security:conventional")
    if _SECURITY_KEYWORD_RE.search(cleaned_text):
        is_security = True
        security_conf = max(security_conf, 0.88)
        rules.append("security:keyword")

    # 3. Deprecation detection
    is_deprecation = False
    deprecation_conf = 0.0
    if _DEPRECATION_SECTION_RE.search(cleaned_section):
        is_deprecation = True
        deprecation_conf = max(deprecation_conf, 0.96)
        rules.append("deprecation:section")
    if _DEPRECATION_KEYWORD_RE.search(cleaned_text):
        is_deprecation = True
        deprecation_conf = max(deprecation_conf, 0.90)
        rules.append("deprecation:keyword")

    # 4. Feature detection
    is_feature = False
    feature_conf = 0.0
    if _FEATURE_SECTION_RE.search(cleaned_section):
        is_feature = True
        feature_conf = max(feature_conf, 0.92)
        rules.append("feature:section")
    if conv_type == "feat":
        is_feature = True
        feature_conf = max(feature_conf, 0.95)
        rules.append("feature:conventional")
    if _FEATURE_KEYWORD_RE.search(body_for_verbs):
        is_feature = True
        feature_conf = max(feature_conf, 0.80)
        rules.append("feature:verb")

    # 5. Bugfix detection
    is_bugfix = False
    bugfix_conf = 0.0
    if _BUGFIX_SECTION_RE.search(cleaned_section):
        is_bugfix = True
        bugfix_conf = max(bugfix_conf, 0.92)
        rules.append("bugfix:section")
    if conv_type == "fix":
        is_bugfix = True
        bugfix_conf = max(bugfix_conf, 0.95)
        rules.append("bugfix:conventional")
    if _BUGFIX_KEYWORD_RE.search(body_for_verbs):
        is_bugfix = True
        bugfix_conf = max(bugfix_conf, 0.82)
        rules.append("bugfix:keyword")

    # Determine primary category by priority:
    # BREAKING > SECURITY > DEPRECATION > BUGFIX/FEATURE (conventional or section wins tie) > OTHER
    if is_breaking:
        category = ChangeCategory.BREAKING
        confidence = breaking_conf
    elif is_security:
        category = ChangeCategory.SECURITY
        confidence = security_conf
    elif is_deprecation:
        category = ChangeCategory.DEPRECATION
        confidence = deprecation_conf
    elif is_bugfix and is_feature:
        # Prefer explicit conventional type or section heading over leading verb overlap
        if bugfix_conf > feature_conf:
            category = ChangeCategory.BUGFIX
            confidence = bugfix_conf
        else:
            category = ChangeCategory.FEATURE
            confidence = feature_conf
    elif is_feature:
        category = ChangeCategory.FEATURE
        confidence = feature_conf
    elif is_bugfix:
        category = ChangeCategory.BUGFIX
        confidence = bugfix_conf
    else:
        category = ChangeCategory.OTHER
        confidence = 0.50
        rules.append("other:fallback")

    return ChangeEntry(
        text=cleaned_text,
        category=category,
        section=cleaned_section,
        is_breaking=is_breaking,
        is_security=is_security,
        confidence=confidence,
        matched_rules=tuple(rules),
        references=refs,
    )
