"""Synthetic data filler using Faker — fills missing contact fields only."""

import re
from faker import Faker


class PIISynthesizer:
    """Fill missing contact fields in resume text with synthetic data."""

    def __init__(self, locale: str = "en_US", seed: int = 42):
        self.fake = Faker(locale)
        Faker.seed(seed)

        self._email_re = re.compile(r"[\w.\-+]+@[\w.\-]+\.\w+")
        self._phone_re = re.compile(
            r"(\+?\d{1,3}[\s\-.]?)?\(?\d{2,4}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{3,4}"
        )
        self._name_re = re.compile(r"(?im)^name\s*[:\-]\s*([^\n\r]+)")

    def _detect_name(self, text: str) -> str | None:
        match = self._name_re.search(text)
        if match:
            return match.group(1).strip()
        for line in text.splitlines()[:5]:
            clean = line.strip()
            if not clean:
                continue
            if len(clean) <= 60 and re.search(r"[A-Za-z]", clean):
                return clean
        return None

    def fill_missing(self, text: str, parsed: dict) -> tuple:
        """Fill in synthetic data ONLY for missing contact fields.

        Never replaces existing real data. Only generates fake data when
        a field (name, email, phone) could not be parsed from the resume.

        Args:
            text: resume text
            parsed: dict with keys: name, email, phone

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
            "job_title": self.fake.job(),
            "company": self.fake.company(),
            "summary": self.fake.paragraph(nb_sentences=3),
        }
