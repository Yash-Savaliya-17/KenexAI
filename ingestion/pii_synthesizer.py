import re
from faker import Faker


class PIISynthesizer:
    """Fill missing contact fields in resume text with synthetic data."""

    _EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
    _PHONE_RE = re.compile(
        r"(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}"
    )
    _URL_RE = re.compile(
        r"https?://[^\s,)]+|(?:www\.)[^\s,)]+|linkedin\.com/in/[^\s,)]+|github\.com/[^\s,)]+"
    )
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

    def __init__(self, seed: int = 42):
        self.fake = Faker()
        Faker.seed(seed)

    def detect_pii(self, text: str) -> dict:
        """Detect PII elements in text.

        Returns dict with keys: emails, phones, urls, name
        """
        emails = self._EMAIL_RE.findall(text)
        phones = self._PHONE_RE.findall(text)
        urls = self._URL_RE.findall(text)
        name = self._extract_name(text)

        return {
            "emails": list(set(emails)),
            "phones": list(set(phones)),
            "urls": list(set(urls)),
            "name": name,
        }

    def fill_missing(self, text: str, parsed: dict) -> tuple:
        """Fill in synthetic data ONLY for missing contact fields.

        Never replaces existing real data. Only generates fake data when
        a field (name, email, phone) could not be parsed from the resume.

        Args:
            text: resume text
            parsed: dict from ResumeParser with keys: name, email, phone

        Returns (updated_text, filled_fields_dict)
        """
        filled = {}

        if not parsed.get("name"):
            fake_name = self.fake.name()
            filled["name"] = fake_name
            text = f"Name: {fake_name}\n{text}"

        if not parsed.get("email"):
            fake_email = self.fake.email()
            filled["email"] = fake_email
            text = f"{text}\nEmail: {fake_email}"

        if not parsed.get("phone"):
            fake_phone = self.fake.phone_number()
            filled["phone"] = fake_phone
            text = f"{text}\nPhone: {fake_phone}"

        return text, filled

    def generate_synthetic_profile(self) -> dict:
        """Generate a complete synthetic candidate profile."""
        return {
            "name": self.fake.name(),
            "email": self.fake.email(),
            "phone": self.fake.phone_number(),
            "address": self.fake.address(),
            "city": self.fake.city(),
            "state": self.fake.state(),
            "company": self.fake.company(),
            "job_title": self.fake.job(),
            "university": f"{self.fake.city()} University",
        }

    def _extract_name(self, text: str) -> str:
        name_match = re.search(r"(?im)^name\s*[:\-]\s*([^\n\r]+)", text)
        if name_match:
            return name_match.group(1).strip()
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
