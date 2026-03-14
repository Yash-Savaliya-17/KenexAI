import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from warehouse.models import BronzeResume, SilverResume
from pipeline.resume_parser import ResumeParser
from pipeline.skill_extractor import SkillExtractor
from pipeline.preprocessor import ResumePreprocessor, QualityResult, compute_batch_profile
from ingestion.pii_synthesizer import PIISynthesizer
from config.settings import get_settings

logger = logging.getLogger(__name__)


class SilverLayer:
    """Silver layer: cleaned & processed resume data."""

    def __init__(self, session: Session, pii_enabled: bool = None):
        self.session = session
        self.parser = ResumeParser()
        self.skill_extractor = SkillExtractor()
        self.preprocessor = ResumePreprocessor()
        self.last_batch_profile = {}

        settings = get_settings()
        if pii_enabled is None:
            pii_enabled = settings.SYNTHETIC_FILL_ENABLED
        self.pii_enabled = pii_enabled
        if self.pii_enabled:
            self.pii_synthesizer = PIISynthesizer(seed=settings.PII_SEED)
        else:
            self.pii_synthesizer = None

    def process_resume(self, bronze: BronzeResume):
        """Process a single bronze record into a silver record.

        Returns SilverResume or None if the record is invalid (empty text).
        """
        text = bronze.raw_text

        # Step 1: Normalize text
        text, early_flags = self.preprocessor.normalize_text(text)

        # Step 2: Early rejection for empty text
        if "empty_text" in early_flags:
            logger.warning(f"Bronze ID {bronze.id}: empty text, skipping.")
            return None

        # Step 3: Parse resume into sections
        parsed = self.parser.parse(text)

        # Step 4: Extract skills
        skills = self.skill_extractor.extract_skills(text)

        # Step 5: Validate, convert, and score
        quality = self.preprocessor.validate_and_score(
            text, parsed, skills, early_flags=early_flags
        )

        # Step 6: Dedup check via content hash — skip duplicates entirely
        if quality.content_hash:
            existing = (
                self.session.query(SilverResume)
                .filter(SilverResume.content_hash == quality.content_hash)
                .first()
            )
            if existing:
                logger.info(f"Bronze ID {bronze.id}: duplicate of Silver ID {existing.id}, skipping.")
                return None

        # Step 7: Optionally fill missing contact fields with synthetic data
        if self.pii_enabled and self.pii_synthesizer:
            text, filled = self.pii_synthesizer.fill_missing(text, parsed)
            if not parsed.get("name"):
                parsed["name"] = filled.get("name", "")
            if not parsed.get("email"):
                parsed["email"] = filled.get("email", "")

        # Step 8: Build SilverResume with quality fields
        silver = SilverResume(
            bronze_id=bronze.id,
            cleaned_text=text,
            candidate_name=parsed.get("name", ""),
            candidate_email=quality.email or parsed.get("email", ""),
            candidate_phone=quality.phone or parsed.get("phone", ""),
            candidate_summary=parsed.get("summary", ""),
            skills_json=json.dumps(skills),
            education_json=json.dumps(parsed.get("education", [])),
            experience_json=json.dumps(parsed.get("experience", [])),
            category="",
            quality_score=quality.score,
            quality_flags_json=json.dumps(quality.flags),
            content_hash=quality.content_hash,
            processed_at=datetime.now(timezone.utc),
            promoted=False,
        )
        return silver

    def promote_batch(self, limit: int = 100) -> int:
        """Pull unprocessed bronze records, process, and write to silver.

        Returns count of records processed.
        """
        unprocessed = (
            self.session.query(BronzeResume)
            .filter(BronzeResume.processed == False)
            .limit(limit)
            .all()
        )

        count = 0
        errors = 0
        quality_results = []
        seen_hashes = set()

        for bronze in unprocessed:
            try:
                silver = self.process_resume(bronze)
                if silver is None:
                    bronze.processed = True
                    continue

                # In-memory dedup for same-batch duplicates
                if silver.content_hash and silver.content_hash in seen_hashes:
                    logger.info(f"Bronze ID {bronze.id}: same-batch duplicate, skipping.")
                    bronze.processed = True
                    continue

                self.session.add(silver)
                self.session.flush()  # make visible to subsequent dedup queries
                if silver.content_hash:
                    seen_hashes.add(silver.content_hash)
                bronze.processed = True
                count += 1
                quality_results.append(QualityResult(
                    score=silver.quality_score,
                    flags=json.loads(silver.quality_flags_json),
                    content_hash=silver.content_hash,
                    email=silver.candidate_email,
                    phone=silver.candidate_phone,
                    is_valid=True,
                    text_length=len(silver.cleaned_text or ""),
                    skill_count=len(json.loads(silver.skills_json)) if silver.skills_json else 0,
                ))
            except Exception as e:
                logger.error(f"Error processing bronze ID {bronze.id}: {e}")
                errors += 1
                continue

        self.last_batch_profile = compute_batch_profile(quality_results)
        self.last_batch_profile["errors"] = errors
        logger.info(f"Silver: processed {count} records, {errors} errors.")
        return count

    def count(self) -> int:
        return self.session.query(SilverResume).count()

    def count_unpromoted(self) -> int:
        return (
            self.session.query(SilverResume)
            .filter(SilverResume.promoted == False)
            .count()
        )
