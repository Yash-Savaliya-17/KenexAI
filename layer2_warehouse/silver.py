"""Silver layer: resume parsing, cleaning, and entity extraction."""

import re


class TextCleaner:
    """Normalize and clean raw resume text."""

    @staticmethod
    def clean(text: str) -> str:
        # Fix encoding artifacts
        text = text.encode("utf-8", errors="ignore").decode("utf-8")
        # Normalize whitespace (but keep newlines for section parsing)
        text = re.sub(r"[ \t]+", " ", text)
        # Remove excessive blank lines
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


class ResumeParser:
    """Extract structured entities from semi-structured resume text using regex."""

    # Section header patterns (case-insensitive, multiline)
    _NAME_RE = re.compile(r"(?im)^name\s*[:\-]\s*([^\n\r]+)")
    _EMAIL_RE = re.compile(r"[\w.\-+]+@[\w.\-]+\.\w+")
    _PHONE_RE = re.compile(
        r"(?:phone|tel|mobile|contact)?\s*[:\-]?\s*"
        r"(\+?\d{1,3}[\s\-.]?)?\(?\d{2,4}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{3,4}"
    )
    _LOCATION_RE = re.compile(r"(?im)^(?:location|address|city)\s*[:\-]\s*([^\n\r]+)")

    _SECTION_RE = re.compile(
        r"(?im)^(summary|objective|skills|technical skills|education|"
        r"academic|experience|work experience|employment|professional experience|"
        r"projects|certifications|awards|languages)\s*[:\-]?\s*$"
    )

    def extract(self, raw_text: str) -> dict:
        """Extract structured data from resume text."""
        cleaned = TextCleaner.clean(raw_text)
        sections = self._split_sections(cleaned)

        return {
            "full_name": self._extract_name(cleaned),
            "email": self._extract_email(cleaned),
            "phone": self._extract_phone(cleaned),
            "location": self._extract_location(cleaned),
            "summary": self._extract_summary(sections),
            "skills": self._extract_skills(sections),
            "education": self._extract_education(sections),
            "experience": self._extract_experience(sections),
            "cleaned_text": cleaned,
        }

    def _extract_name(self, text: str) -> str:
        match = self._NAME_RE.search(text)
        if match:
            return match.group(1).strip()
        # Heuristic: first non-empty short line is likely the name
        for line in text.splitlines()[:5]:
            clean = line.strip()
            if not clean or clean.startswith((":", "-", "#")):
                continue
            # Skip lines that look like section headers or long text
            if len(clean) <= 60 and re.search(r"[A-Za-z]", clean) and ":" not in clean:
                return clean
        return "Unknown"

    def _extract_email(self, text: str) -> str | None:
        match = self._EMAIL_RE.search(text)
        return match.group(0) if match else None

    def _extract_phone(self, text: str) -> str | None:
        match = self._PHONE_RE.search(text)
        return match.group(0).strip() if match else None

    def _extract_location(self, text: str) -> str | None:
        match = self._LOCATION_RE.search(text)
        return match.group(1).strip() if match else None

    def _split_sections(self, text: str) -> dict[str, str]:
        """Split resume text into labeled sections."""
        sections = {}
        current_section = "header"
        current_lines = []

        for line in text.splitlines():
            stripped = line.strip().rstrip(":")
            # Check if this line is a section header
            if self._SECTION_RE.match(line.strip()):
                if current_lines:
                    sections[current_section] = "\n".join(current_lines).strip()
                current_section = stripped.lower()
                current_lines = []
            else:
                current_lines.append(line)

        if current_lines:
            sections[current_section] = "\n".join(current_lines).strip()

        return sections

    def _extract_summary(self, sections: dict) -> str:
        for key in ("summary", "objective", "header"):
            if key in sections and sections[key].strip():
                return sections[key].strip()
        return ""

    def _extract_skills(self, sections: dict) -> list[str]:
        """Parse skills section into individual skill strings."""
        skills_text = ""
        for key in ("skills", "technical skills"):
            if key in sections:
                skills_text = sections[key]
                break

        if not skills_text:
            return []

        skills = []
        for line in skills_text.splitlines():
            line = line.strip().lstrip("-•*·")
            if not line:
                continue
            # Split by commas, pipes, or semicolons
            for part in re.split(r"[,;|]", line):
                skill = part.strip().strip("-•*·").strip()
                if skill and len(skill) < 80:
                    skills.append(skill)

        return skills

    def _extract_education(self, sections: dict) -> list[dict]:
        edu_text = ""
        for key in ("education", "academic"):
            if key in sections:
                edu_text = sections[key]
                break

        if not edu_text:
            return []

        entries = []
        degree_re = re.compile(
            r"(?i)(bachelor|master|phd|b\.?s\.?c?|m\.?s\.?c?|b\.?tech|m\.?tech|"
            r"b\.?e\.?|m\.?e\.?|mba|associate|diploma|certificate)"
        )

        current_entry = {}
        for line in edu_text.splitlines():
            line = line.strip()
            if not line:
                if current_entry:
                    entries.append(current_entry)
                    current_entry = {}
                continue

            degree_match = degree_re.search(line)
            if degree_match:
                if current_entry:
                    entries.append(current_entry)
                current_entry = {"degree": line, "field_of_study": "", "institution": ""}
            elif current_entry and not current_entry.get("institution"):
                current_entry["institution"] = line

        if current_entry:
            entries.append(current_entry)

        return entries

    def _extract_experience(self, sections: dict) -> list[dict]:
        exp_text = ""
        for key in ("experience", "work experience", "employment", "professional experience"):
            if key in sections:
                exp_text = sections[key]
                break

        if not exp_text:
            return []

        entries = []
        current_entry = {}
        for line in exp_text.splitlines():
            line = line.strip()
            if not line:
                if current_entry:
                    entries.append(current_entry)
                    current_entry = {}
                continue

            # Heuristic: lines with job-title-like patterns start new entries
            if re.search(r"(?i)(developer|engineer|manager|analyst|designer|lead|intern|consultant|architect|specialist)", line):
                if not current_entry.get("job_title"):
                    if current_entry:
                        entries.append(current_entry)
                    current_entry = {"job_title": line, "company": "", "description": ""}
                    continue

            if current_entry:
                if not current_entry.get("company") and not line.startswith("-"):
                    current_entry["company"] = line
                else:
                    desc = current_entry.get("description", "")
                    current_entry["description"] = (desc + "\n" + line).strip()

        if current_entry:
            entries.append(current_entry)

        return entries


class SilverETL:
    """Processes Bronze records into structured Silver data."""

    def __init__(self, bronze_store):
        self.bronze = bronze_store
        self.parser = ResumeParser()

    def process_resume(self, bronze_key: str) -> dict:
        """Load a Bronze record and parse it into structured data."""
        raw = self.bronze.load(bronze_key)
        parsed = self.parser.extract(raw["raw_text"])
        parsed["bronze_key"] = bronze_key
        parsed["resume_id"] = raw["resume_id"]
        parsed["source"] = raw.get("source", "unknown")
        parsed["is_anonymized"] = raw.get("is_anonymized", False)
        return parsed

    def process_all(self) -> list[dict]:
        """Process all Bronze records into Silver."""
        results = []
        for key in self.bronze.list_all():
            results.append(self.process_resume(key))
        return results
