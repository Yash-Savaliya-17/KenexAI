"""Data preprocessing: normalization, validation, quality scoring, and profiling."""

import hashlib
import re
import statistics
import unicodedata
from dataclasses import dataclass, field


# ─── Quality flag penalties ─────────────────────────────────────────────────

FLAG_PENALTIES = {
    "empty_text": 1.0,       # fatal — score forced to 0
    "too_short": 0.30,
    "too_long": 0.10,
    "missing_name": 0.15,
    "missing_email": 0.10,
    "missing_phone": 0.05,
    "invalid_email": 0.10,
    "invalid_phone": 0.05,
    "no_skills": 0.20,
    "no_education": 0.10,
    "no_experience": 0.10,
    "duplicate": 0.50,
}

_EMAIL_RE = re.compile(
    r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
)
_PHONE_DIGITS_RE = re.compile(r"[^\d]")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# ─── PDF extraction artifact patterns ────────────────────────────────────────
_PAGE_NUMBER_LINE_RE = re.compile(
    r"(?i)^\s*page\s+\d+\s*(?:of\s*\d+)?\s*$"
)
_SPACED_PAGE_RE = re.compile(
    r"(?i)^\s*\d+\s*\|\s*p\s+a\s+g\s+e\s*$"
)
_REVERSED_PAGE_RE = re.compile(
    r"(?i)^\s*p\s+a\s+g\s+e\s*\|\s*\d+\s*$"
)
_PAGE_PREFIX_RE = re.compile(
    r"(?i)^\s*page\s+\d+\s*(?:of\s*\d+)\s+(.+)$"
)


@dataclass
class QualityResult:
    """Quality assessment for a single resume."""
    score: float = 1.0
    flags: list = field(default_factory=list)
    content_hash: str = ""
    email: str = ""
    phone: str = ""
    is_valid: bool = True
    text_length: int = 0
    skill_count: int = 0


class ResumePreprocessor:
    """Handles text normalization, field validation, quality scoring, and dedup hashing."""

    def __init__(self, min_length: int = None, max_length: int = None):
        from config.settings import get_settings
        settings = get_settings()
        self.min_length = min_length or settings.MIN_RESUME_LENGTH
        self.max_length = max_length or settings.MAX_RESUME_LENGTH

    # ── Step 1: Text normalization ───────────────────────────────────────────

    def normalize_text(self, text: str) -> tuple:
        """Normalize resume text. Returns (cleaned_text, early_flags).

        Uses NFKC unicode normalization to preserve accented characters
        instead of stripping all non-ASCII.
        """
        flags = []

        # Unicode normalization (preserves José, François, etc.)
        text = unicodedata.normalize("NFKC", text)

        # Strip control characters only (not all non-ASCII)
        text = _CONTROL_CHARS_RE.sub("", text)

        # Normalize whitespace (same as before)
        text = re.sub(r"\t", " ", text)
        text = re.sub(r" +", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)

        # Strip PDF extraction artifacts (page numbers, pagination)
        text = self._strip_pdf_artifacts(text)

        text = text.strip()

        # Length checks
        if not text:
            flags.append("empty_text")
        elif len(text) < self.min_length:
            flags.append("too_short")
        elif len(text) > self.max_length:
            flags.append("too_long")

        return text, flags

    # ── Step 2: Validation and quality scoring ───────────────────────────────

    def validate_and_score(
        self, text: str, parsed: dict, skills: list, early_flags: list = None
    ) -> QualityResult:
        """Validate fields, standardize formats, compute quality score.

        Args:
            text: normalized resume text
            parsed: dict from ResumeParser (name, email, phone, education, experience, summary)
            skills: list of skill dicts from SkillExtractor
            early_flags: flags already detected during normalization
        """
        flags = list(early_flags or [])

        # Email: lowercase + validate
        email = (parsed.get("email") or "").strip().lower()
        if not email:
            flags.append("missing_email")
        elif not _EMAIL_RE.match(email):
            flags.append("invalid_email")

        # Phone: standardize US format
        raw_phone = parsed.get("phone") or ""
        phone = self._standardize_phone(raw_phone)
        if not raw_phone.strip():
            flags.append("missing_phone")
        elif not phone:
            flags.append("invalid_phone")

        # Name
        if not (parsed.get("name") or "").strip():
            flags.append("missing_name")

        # Section completeness
        if not parsed.get("education"):
            flags.append("no_education")
        if not parsed.get("experience"):
            flags.append("no_experience")
        if not skills:
            flags.append("no_skills")

        # Content hash for dedup
        content_hash = self._compute_hash(text)

        # Quality score
        is_valid = "empty_text" not in flags
        if is_valid:
            score = 1.0
            for f in flags:
                score -= FLAG_PENALTIES.get(f, 0)
            score = max(0.0, min(1.0, score))
        else:
            score = 0.0

        return QualityResult(
            score=score,
            flags=flags,
            content_hash=content_hash,
            email=email,
            phone=phone or raw_phone.strip(),
            is_valid=is_valid,
            text_length=len(text),
            skill_count=len(skills),
        )

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _strip_pdf_artifacts(self, text: str) -> str:
        """Remove common PDF extraction artifacts (page numbers, pagination).

        Does NOT remove section headers — those are needed by the parser.
        """
        cleaned_lines = []
        for line in text.split("\n"):
            stripped = line.strip()

            if _PAGE_NUMBER_LINE_RE.match(stripped):
                continue
            if _SPACED_PAGE_RE.match(stripped):
                continue
            if _REVERSED_PAGE_RE.match(stripped):
                continue

            prefix_match = _PAGE_PREFIX_RE.match(stripped)
            if prefix_match:
                cleaned_lines.append(prefix_match.group(1))
                continue

            cleaned_lines.append(line)

        return "\n".join(cleaned_lines)

    def _standardize_phone(self, raw: str) -> str:
        """Standardize US phone numbers to (XXX) XXX-XXXX format."""
        digits = _PHONE_DIGITS_RE.sub("", raw)
        if len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]
        if len(digits) == 10:
            return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
        # Non-US or unparseable — return empty to signal invalid
        if digits:
            return raw.strip()  # keep as-is for international
        return ""

    def _compute_hash(self, text: str) -> str:
        """SHA-256 hash of lowercased, whitespace-collapsed text for dedup."""
        normalized = re.sub(r"\s+", " ", text.lower().strip())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


# ─── Batch profiling ────────────────────────────────────────────────────────

def compute_batch_profile(results: list) -> dict:
    """Compute aggregate data profile from a batch of QualityResult objects."""
    if not results:
        return {"total_processed": 0}

    total = len(results)
    valid = sum(1 for r in results if r.is_valid)
    scores = [r.score for r in results]
    lengths = [r.text_length for r in results if r.text_length > 0]
    skill_counts = [r.skill_count for r in results]

    # Flag counts
    flag_counts = {}
    for r in results:
        for f in r.flags:
            flag_counts[f] = flag_counts.get(f, 0) + 1

    # Field completeness (fraction WITHOUT the missing flag)
    def completeness(flag_name):
        return round(1.0 - flag_counts.get(flag_name, 0) / total, 2) if total else 0

    profile = {
        "total_processed": total,
        "valid_count": valid,
        "invalid_count": total - valid,
        "quality_score_stats": _stats(scores),
        "field_completeness": {
            "name": completeness("missing_name"),
            "email": completeness("missing_email"),
            "phone": completeness("missing_phone"),
            "education": completeness("no_education"),
            "experience": completeness("no_experience"),
            "skills": completeness("no_skills"),
        },
        "flag_counts": flag_counts,
        "text_length_stats": _stats(lengths),
        "skill_count_stats": _stats(skill_counts),
    }
    return profile


def _stats(values: list) -> dict:
    """Compute basic statistics for a list of numbers."""
    if not values:
        return {"mean": 0, "median": 0, "min": 0, "max": 0, "std": 0}
    return {
        "mean": round(statistics.mean(values), 2),
        "median": round(statistics.median(values), 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "std": round(statistics.stdev(values), 2) if len(values) > 1 else 0,
    }
