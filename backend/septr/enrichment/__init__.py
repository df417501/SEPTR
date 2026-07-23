"""Shared enrichment module contracts and helpers."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from septr.profile.models import EnrichmentResult, HospitalProfile

logger = logging.getLogger(__name__)


class Eligibility(str, Enum):
    """Whether a module should run for a given profile."""

    ELIGIBLE = "eligible"
    SKIP = "skip"
    BLOCKED = "blocked"


@dataclass
class ModuleContext:
    """Runtime context passed into enrichment modules."""

    config: dict[str, Any] = field(default_factory=dict)
    dry_run: bool = False
    extras: dict[str, Any] = field(default_factory=dict)


class EnrichmentModule(ABC):
    """Base contract for Architecture Version 1.0 enrichment modules."""

    name: str
    version: str = "1.0.0"

    @abstractmethod
    def input_requirements(self) -> dict[str, list[str]]:
        """Return required and optional HospitalProfile paths."""

    @abstractmethod
    def eligibility(self, profile: HospitalProfile) -> Eligibility:
        """Determine whether the module should run."""

    @abstractmethod
    def run(self, profile: HospitalProfile, context: ModuleContext) -> EnrichmentResult:
        """Execute enrichment and return an EnrichmentResult."""

    def safe_run(self, profile: HospitalProfile, context: ModuleContext) -> EnrichmentResult:
        """Run with eligibility gating and failure wrapping.

        Args:
            profile: Current HospitalProfile.
            context: Module runtime context.

        Returns:
            EnrichmentResult for the store to apply.
        """

        state = self.eligibility(profile)
        if state == Eligibility.SKIP:
            logger.info("Module %s skip profile_id=%s", self.name, profile.profile_id)
            return EnrichmentResult(
                module=self.name,
                profile_id=profile.profile_id,
                status=profile.enrichment_block(self.name).status,
                confidence=profile.enrichment_block(self.name).confidence,
                reason="skipped: already satisfied or nothing to do",
                decision_log={"eligibility": state.value},
                data=dict(profile.enrichment_block(self.name).data),
            )
        if state == Eligibility.BLOCKED:
            from septr.profile.enums import EnrichmentStatus

            logger.info("Module %s blocked profile_id=%s", self.name, profile.profile_id)
            return EnrichmentResult(
                module=self.name,
                profile_id=profile.profile_id,
                status=EnrichmentStatus.FAILED,
                confidence=0,
                reason="blocked: unmet upstream dependencies",
                decision_log={"eligibility": state.value},
                data=dict(profile.enrichment_block(self.name).data),
            )
        try:
            return self.run(profile, context)
        except Exception as exc:  # noqa: BLE001 - convert to failed enrichment result
            from septr.profile.enums import EnrichmentStatus

            logger.exception("Module %s failed profile_id=%s", self.name, profile.profile_id)
            return EnrichmentResult(
                module=self.name,
                profile_id=profile.profile_id,
                status=EnrichmentStatus.FAILED,
                confidence=0,
                reason=f"module error: {exc}",
                decision_log={"error": str(exc)},
                data=dict(profile.enrichment_block(self.name).data),
                errors=[str(exc)],
            )
