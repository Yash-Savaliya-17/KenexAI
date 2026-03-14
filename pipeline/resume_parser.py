import re
import json


class ResumeParser:
    """Parse unstructured resume text into structured sections."""

    # Common section headers
    _SECTION_PATTERNS = [
        (r"(?i)\b(?:professional\s+)?summary\b|\bprofile\b|\bobjective\b", "summary"),
        (r"(?i)\beducation(?:al)?\s*(?:background|details|qualifications?)?\b", "education"),
        (r"(?i)\b(?:work\s+|professional\s+)?experience\b|\bemployment\s*history\b", "experience"),
        (r"(?i)\bskills?\b|\btechnical\s+skills?\b|\bcore\s+competenc", "skills"),
        (r"(?i)\bcertification|\blicenses?\b", "certifications"),
        (r"(?i)\bprojects?\b", "projects"),
    ]

    _EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
    _PHONE_RE = re.compile(r"(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}")
    _NAME_RE = re.compile(r"(?im)^name\s*[:\-]\s*([^\n\r]+)")

    _PAGE_ARTIFACT_RE = re.compile(
        r"(?i)(?:"
        r"^page\s+\d+"
        r"|\d+\s*\|\s*p\s*a\s*g\s*e"
        r"|p\s*a\s*g\s*e\s*\|\s*\d+"
        r")"
    )
    _HEADER_KEYWORD_RE = re.compile(
        r"(?i)^(?:education|experience|skills|summary|objective|"
        r"resume|curriculum\s+vitae|references|profile|qualifications)\s*\.?\s*$"
    )
    _MIN_NAME_WORDS_RE = re.compile(r"[A-Za-z]{2,}")

    def parse(self, text: str) -> dict:
        """Parse resume text into structured sections.

        Returns dict with keys: name, email, phone, summary, education,
        experience, skills_raw, certifications, projects, sections
        """
        result = {
            "name": self._extract_name(text),
            "email": self._extract_email(text),
            "phone": self._extract_phone(text),
            "summary": "",
            "education": [],
            "experience": [],
            "skills_raw": "",
            "certifications": "",
            "projects": "",
        }

        sections = self._split_sections(text)
        result["summary"] = sections.get("summary", "")
        result["skills_raw"] = sections.get("skills", "")
        result["certifications"] = sections.get("certifications", "")
        result["projects"] = sections.get("projects", "")

        education_text = sections.get("education", "")
        if education_text:
            result["education"] = self._parse_list_section(education_text)

        experience_text = sections.get("experience", "")
        if experience_text:
            result["experience"] = self._parse_list_section(experience_text)

        return result

    def _extract_name(self, text: str) -> str:
        match = self._NAME_RE.search(text)
        if match:
            return match.group(1).strip()
        for line in text.splitlines()[:5]:
            clean = line.strip()
            if not clean:
                continue
            if self._EMAIL_RE.search(clean) or self._PHONE_RE.search(clean):
                continue
            if len(clean) > 60 or len(clean) <= 2:
                continue
            if re.match(r"^\d+\.?\s*$", clean):
                continue
            if self._PAGE_ARTIFACT_RE.search(clean):
                continue
            if self._HEADER_KEYWORD_RE.match(clean):
                continue
            if len(self._MIN_NAME_WORDS_RE.findall(clean)) < 2:
                continue
            return clean
        return ""

    def _extract_email(self, text: str) -> str:
        match = self._EMAIL_RE.search(text)
        return match.group(0) if match else ""

    def _extract_phone(self, text: str) -> str:
        match = self._PHONE_RE.search(text)
        return match.group(0) if match else ""

    def _split_sections(self, text: str) -> dict:
        """Split resume text into named sections based on header detection."""
        lines = text.split("\n")
        sections = {}
        current_section = "header"
        current_lines = []

        for line in lines:
            matched = False
            for pattern, section_name in self._SECTION_PATTERNS:
                if re.search(pattern, line) and len(line.strip()) < 80:
                    if current_lines:
                        sections[current_section] = "\n".join(current_lines).strip()
                    current_section = section_name
                    current_lines = []
                    matched = True
                    break
            if not matched:
                current_lines.append(line)

        if current_lines:
            sections[current_section] = "\n".join(current_lines).strip()

        return sections

    def _parse_list_section(self, text: str) -> list:
        """Parse a section into a list of entries (education items, job entries, etc.)."""
        entries = []
        current = []

        for line in text.split("\n"):
            stripped = line.strip()
            if not stripped:
                if current:
                    entries.append("\n".join(current).strip())
                    current = []
                continue
            current.append(stripped)

        if current:
            entries.append("\n".join(current).strip())

        return entries
