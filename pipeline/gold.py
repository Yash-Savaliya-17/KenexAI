import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from warehouse.models import SilverResume, DimCandidate, DimSkill, CandidateSkill, FactApplication

logger = logging.getLogger(__name__)


class GoldLayer:
    """Gold layer: load processed data into star schema."""

    def __init__(self, session: Session):
        self.session = session

    def promote_to_warehouse(self, limit: int = 100) -> int:
        """Promote unpromoted silver records into the gold star schema.

        Returns count of records promoted.
        """
        unpromoted = (
            self.session.query(SilverResume)
            .filter(SilverResume.promoted == False)
            .limit(limit)
            .all()
        )

        count = 0
        for silver in unpromoted:
            try:
                # Dedup: check if candidate with same name+email already exists
                existing_candidate = None
                if silver.candidate_name or silver.candidate_email:
                    existing_candidate = (
                        self.session.query(DimCandidate)
                        .filter(
                            DimCandidate.name == (silver.candidate_name or ""),
                            DimCandidate.email == (silver.candidate_email or ""),
                        )
                        .first()
                    )

                if existing_candidate:
                    candidate = existing_candidate
                else:
                    candidate = self._create_candidate(silver)
                    self.session.add(candidate)
                    self.session.flush()

                # Link skills
                skills_data = json.loads(silver.skills_json) if silver.skills_json else []
                for skill_info in skills_data:
                    dim_skill = self._get_or_create_skill(
                        skill_info["skill"],
                        skill_info.get("category", ""),
                    )
                    link = CandidateSkill(
                        candidate_id=candidate.id,
                        skill_id=dim_skill.id,
                        confidence=skill_info.get("confidence", 1.0),
                    )
                    self.session.add(link)

                # Create fact record
                bronze = silver.bronze
                application = FactApplication(
                    candidate_id=candidate.id,
                    source_file=bronze.source_file if bronze else "",
                    file_type=bronze.file_type if bronze else "",
                    ingested_at=datetime.now(timezone.utc),
                    status="new",
                )
                self.session.add(application)

                silver.promoted = True
                count += 1
            except Exception as e:
                logger.error(f"Error promoting silver ID {silver.id}: {e}")
                continue

        self.session.flush()
        logger.info(f"Gold: promoted {count} records.")
        return count

    def _create_candidate(self, silver: SilverResume) -> DimCandidate:
        """Create a DimCandidate from a silver record."""
        return DimCandidate(
            silver_id=silver.id,
            original_id=str(silver.bronze_id) if silver.bronze_id else "",
            name=silver.candidate_name or "",
            email=silver.candidate_email or "",
            phone=silver.candidate_phone or "",
            category=silver.category or "",
            summary=silver.candidate_summary or "",
            education_json=silver.education_json or "[]",
            experience_json=silver.experience_json or "[]",
            resume_text=silver.cleaned_text or "",
            created_at=datetime.now(timezone.utc),
        )

    def _get_or_create_skill(self, skill_name: str, category: str = "") -> DimSkill:
        """Get existing skill or create a new one."""
        normalized = skill_name.lower().strip()
        existing = (
            self.session.query(DimSkill)
            .filter(DimSkill.normalized_name == normalized)
            .first()
        )
        if existing:
            return existing

        skill = DimSkill(
            name=skill_name,
            category=category,
            normalized_name=normalized,
        )
        self.session.add(skill)
        self.session.flush()
        return skill

    def candidate_count(self) -> int:
        return self.session.query(DimCandidate).count()

    def skill_count(self) -> int:
        return self.session.query(DimSkill).count()
